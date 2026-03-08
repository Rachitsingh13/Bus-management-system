from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from datetime import datetime
import math
import os
import secrets
import smtplib
from email.mime.text import MIMEText
from flask_mail import Mail, Message
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from database import DatabaseManager
from utils import AuthManager
from passenger import PassengerModule
from driver import DriverModule
from admin import AdminModule

app = Flask(__name__)
app.secret_key = "secret"
app.config["EXTERNAL_BASE_URL"] = os.getenv("APP_BASE_URL")  # e.g. http://<LAN-IP>:5000

# Mail config (via env). If not set, we fallback to console/smtplib.
app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USERNAME"] = "rachit13012005@gmail.com"
app.config["MAIL_PASSWORD"] = "nydx qhxn pdhx etai"
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USE_SSL"] = False
app.config["MAIL_DEFAULT_SENDER"] = "rachit13012005@gmail.com"
mail = Mail(app)

# Core modules
_db = DatabaseManager()
_auth = AuthManager()
_passenger = PassengerModule(_db, _auth)
_driver = DriverModule(_db, _auth)
_admin = AdminModule(_db, _auth)

# ------------- Helpers -------------
def current_passenger():
    return session.get("passenger")


def send_email(to_email: str, subject: str, body: str): #flask-mail
    try:
        if app.config.get("MAIL_SERVER") and app.config.get("MAIL_USERNAME") and app.config.get("MAIL_PASSWORD"):
            msg = Message(subject=subject, recipients=[to_email], body=body)
            mail.send(msg)
            return
    except Exception as e:
        print(f"Flask-Mail failed: {e}. Falling back to smtplib/console.")

    host = os.getenv("SMTP_HOST") #smtplib
    port = int(os.getenv("SMTP_PORT", "0") or 0)
    user = os.getenv("SMTP_USER")
    password = os.getenv("SMTP_PASS")
    from_email = os.getenv("SMTP_FROM", user or "rachit13012005@gmail.com")
    if host and port and user and password:
        try:
            msg = MIMEText(body, "plain", "utf-8")
            msg["Subject"] = subject
            msg["From"] = from_email
            msg["To"] = to_email
            with smtplib.SMTP(host, port) as server:
                if app.config.get("MAIL_USE_TLS"):
                    server.starttls()
                server.login(user, password)
                server.send_message(msg)
            return
        except Exception as e:
            print(f"SMTP send failed to {to_email}: {e}. Body: {body}")
    print(f"[EMAIL to={to_email}] {subject}\n{body}")


def generate_token() -> str:
    return secrets.token_hex(16)


_vader = SentimentIntensityAnalyzer()


def analyze_sentiment(text: str):
    t = (text or "").strip()
    if not t:
        return "neutral", 0.0
    scores = _vader.polarity_scores(t)
    compound = scores.get("compound", 0.0)
    # Standard VADER thresholds
    if compound >= 0.05:
        label = "positive"
    elif compound <= -0.05:
        label = "negative"
    else:
        label = "neutral"
    return label, round(compound, 4)


def invite_feedback_for_trip(trip_id: str):
    # Find bookings and passenger emails for this trip
    rows = _db.execute_query(
        "SELECT b.booking_id, b.passenger_id, p.email FROM BOOKING b JOIN PASSENGER p ON b.passenger_id=p.passenger_id WHERE b.trip_id=%s",
        (trip_id,)
    ) or []
    # Avoid sending more than one feedback link per booking for this trip
    existing = _db.execute_query(
        "SELECT DISTINCT booking_id FROM FEEDBACK WHERE trip_id=%s",
        (trip_id,)
    ) or []
    invited_bookings = {r[0] for r in existing}
    sent = 0
    for booking_id, passenger_id, email in rows:
        if booking_id in invited_bookings:
            continue
        token = generate_token() # used to unique identify feedback 
        fid = _auth.generate_id("FDBK")
        _db.execute_query(
            "INSERT INTO FEEDBACK (feedback_id, booking_id, passenger_id, trip_id, token) VALUES (%s,%s,%s,%s,%s)",
            (fid, booking_id, passenger_id, trip_id, token)
        )
        invited_bookings.add(booking_id)
        # Build a link that works outside the current browser/device
        # Prefer APP_BASE_URL if set (e.g., http://192.168.1.5:5000), otherwise fall back to request host
        path = url_for("feedback_form", token=token)
        base = app.config.get("EXTERNAL_BASE_URL")
        if base:
            link = base.rstrip("/") + path
        else:
            link = url_for("feedback_form", token=token, _external=True)
        send_email(
            to_email=email,
            subject="We value your feedback - Bus Trip",
            body=f"Thank you for traveling with us. Please share your feedback: {link}"
        )
        sent += 1
    return sent


# ------------- Routes -------------
@app.route("/")
def index():
    return render_template("index.html", user=current_passenger())


# -------- Passenger --------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "").strip()
        dob = request.form.get("dob", "").strip()
        if not (name and email and password):
            flash("Name, email and password are required", "error")
        else:
            pid = _passenger.register_passenger(name, email, phone, password, dob)
            if pid:
                flash("Registration successful. Please login.", "success")
                return redirect(url_for("login"))
            else:
                flash("Registration failed. Email may already exist.", "error")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()
        if _passenger.login(email, password):
            session["passenger"] = _passenger.current_passenger
            flash("Logged in successfully", "success")
            return redirect(url_for("search"))
        else:
            flash("Invalid email or password", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("passenger", None)
    _passenger.current_passenger = None
    flash("Logged out", "success")
    return redirect(url_for("index"))


@app.route("/my-bookings")
def my_bookings():
    user = current_passenger()
    if not user:
        flash("Please login to view bookings", "error")
        return redirect(url_for("login"))
    q = (
        "SELECT b.booking_id, b.booking_date, b.number_of_seats, b.total_fare, b.seat_numbers, b.status, "
        "t.trip_id, t.route_name, t.departure_time, t.arrival_time, t.trip_date, bs.bus_number, bs.model "
        "FROM BOOKING b JOIN TRIP t ON b.trip_id=t.trip_id JOIN BUS bs ON t.bus_id=bs.bus_id "
        "WHERE b.passenger_id=%s ORDER BY b.booking_date DESC"
    )
    rows = _db.execute_query(q, (user['passenger_id'],)) or []
    return render_template("my_bookings.html", bookings=rows, user=user)


@app.route("/search", methods=["GET", "POST"])
def search():
    user = current_passenger()
    if request.method == "POST":
        source = request.form.get("source", "").strip()
        destination = request.form.get("destination", "").strip()
        date_str = request.form.get("date", "").strip()
        date_val = date_str or datetime.now().date().isoformat()

        # Build LIKE pattern against route_name "Source to Destination"
        pattern = f"%{source}%to%{destination}%" if source or destination else "%"
        query = (
            "SELECT t.trip_id, t.route_name, t.departure_time, t.arrival_time, "
            "t.available_seats, t.driver_name, b.bus_number, b.model, b.amenities, b.total_seats "
            "FROM TRIP t JOIN BUS b ON t.bus_id=b.bus_id "
            "WHERE t.trip_date=%s AND t.status='scheduled' AND LOWER(t.route_name) LIKE LOWER(%s) "
            "ORDER BY t.departure_time"
        )
        trips = _db.execute_query(query, (date_val, pattern))
        return render_template("results.html", trips=trips, date=date_val, source=source, destination=destination, user=user)

    bookings = []
    if user:
        q = (
            "SELECT b.booking_id, b.booking_date, b.number_of_seats, b.total_fare, b.seat_numbers, b.status, "
            "t.trip_id, t.route_name, t.departure_time, t.arrival_time, t.trip_date, bs.bus_number, bs.model "
            "FROM BOOKING b JOIN TRIP t ON b.trip_id=t.trip_id JOIN BUS bs ON t.bus_id=bs.bus_id "
            "WHERE b.passenger_id=%s ORDER BY b.booking_date DESC"
        )
        bookings = _db.execute_query(q, (user['passenger_id'],)) or []

    return render_template("search.html", user=user, bookings=bookings)


@app.route("/trip/<trip_id>", methods=["GET"])
def trip_detail(trip_id):
    # Fetch trip and bus
    q = (
        "SELECT t.trip_id, t.route_name, t.departure_time, t.arrival_time, t.available_seats, t.trip_date, b.bus_id, b.bus_number, b.model, b.total_seats "
        "FROM TRIP t JOIN BUS b ON t.bus_id=b.bus_id WHERE t.trip_id=%s"
    )
    rows = _db.execute_query(q, (trip_id,))
    if not rows:
        flash("Trip not found", "error")
        return redirect(url_for("search"))
    trip = rows[0]
    # Collect already booked seats
    booked_rows = _db.execute_query("SELECT seat_numbers FROM BOOKING WHERE trip_id=%s", (trip_id,)) or []
    booked = set()
    for r in booked_rows:
        if r[0]:
            for s in str(r[0]).split(','):
                booked.add(s.strip())
    total = int(trip[9] or 50)
    per_row = 4
    rows_count = max(1, math.ceil(total / per_row))
    labels = ['A','B','C','D']
    seat_labels = []
    idx = 0
    for r in range(1, rows_count+1):
        row = []
        for c in range(per_row):
            idx += 1
            if idx > total:
                break
            row.append(f"{r}{labels[c]}")
        seat_labels.append(row)
    return render_template("trip_detail.html", trip=trip, seat_rows=seat_labels, booked=booked, user=current_passenger())


@app.route("/trip/<trip_id>/book", methods=["POST"])
def trip_book(trip_id):
    user = current_passenger()
    if not user:
        flash("Please login to book seats", "error")
        return redirect(url_for("login"))
    seats = request.form.getlist('seats')
    if not seats:
        flash("Select at least one seat", "error")
        return redirect(url_for("trip_detail", trip_id=trip_id))
    # Verify availability
    trip_row = _db.execute_query("SELECT available_seats FROM TRIP WHERE trip_id=%s", (trip_id,))
    if not trip_row:
        flash("Trip not found", "error")
        return redirect(url_for("search"))
    available = int(trip_row[0][0] or 0)
    if len(seats) > available:
        flash("Not enough seats available", "error")
        return redirect(url_for("trip_detail", trip_id=trip_id))
    # Ensure selected seats are not already booked
    existing = _db.execute_query("SELECT seat_numbers FROM BOOKING WHERE trip_id=%s", (trip_id,)) or []
    booked = set()
    for r in existing:
        if r[0]:
            for s in str(r[0]).split(','):
                booked.add(s.strip())
    for s in seats:
        if s in booked:
            flash(f"Seat {s} already booked", "error")
            return redirect(url_for("trip_detail", trip_id=trip_id))
    # Create booking and payment
    booking_id = _auth.generate_id("BOOK")
    seat_numbers_str = ",".join(seats)
    base_fare = 100
    total_fare = base_fare * len(seats)
    _db.execute_query(
        "INSERT INTO BOOKING (booking_id, passenger_id, trip_id, booking_date, number_of_seats, total_fare, seat_numbers) VALUES (%s,%s,%s,%s,%s,%s,%s)",
        (booking_id, user['passenger_id'], trip_id, datetime.now().date(), len(seats), total_fare, seat_numbers_str)
    )
    _db.execute_query("UPDATE TRIP SET available_seats = available_seats - %s WHERE trip_id=%s", (len(seats), trip_id))
    payment_id = _auth.generate_id("PAY")
    _db.execute_query(
        "INSERT INTO PAYMENT (payment_id, booking_id, amount, payment_date, payment_method, status) VALUES (%s,%s,%s,%s,'online','completed')",
        (payment_id, booking_id, total_fare, datetime.now().date())
    )
    flash(f"Booking successful. ID: {booking_id}", "success")
    return redirect(url_for("ticket_view", booking_id=booking_id))


@app.route("/ticket/<booking_id>")
def ticket_view(booking_id):
    q = (
        "SELECT b.booking_id, b.booking_date, b.number_of_seats, b.total_fare, b.seat_numbers, "
        "p.name, p.email, t.trip_id, t.route_name, t.departure_time, t.arrival_time, t.trip_date, bs.bus_number, bs.model "
        "FROM BOOKING b JOIN PASSENGER p ON b.passenger_id=p.passenger_id "
        "JOIN TRIP t ON b.trip_id=t.trip_id JOIN BUS bs ON t.bus_id=bs.bus_id WHERE b.booking_id=%s"
    )
    rows = _db.execute_query(q, (booking_id,))
    if not rows:
        flash("Ticket not found", "error")
        return redirect(url_for("index"))
    tk = rows[0]
    return render_template("ticket.html", tk=tk)


@app.route("/ticket/<booking_id>/pdf")
def ticket_pdf(booking_id):
    # Generate a simple PDF using reportlab
    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    q = (
        "SELECT b.booking_id, b.booking_date, b.number_of_seats, b.total_fare, b.seat_numbers, "
        "p.name, p.email, t.trip_id, t.route_name, t.departure_time, t.arrival_time, t.trip_date, bs.bus_number, bs.model "
        "FROM BOOKING b JOIN PASSENGER p ON b.passenger_id=p.passenger_id "
        "JOIN TRIP t ON b.trip_id=t.trip_id JOIN BUS bs ON t.bus_id=bs.bus_id WHERE b.booking_id=%s"
    )
    rows = _db.execute_query(q, (booking_id,))
    if not rows:
        return "Not found", 404
    tk = rows[0]

    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    w, h = A4
    y = h - 50
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, "Book My Bus - Ticket")
    c.setFont("Helvetica", 11)
    y -= 30
    lines = [
        f"Booking ID: {tk[0]}",
        f"Passenger: {tk[5]}  ({tk[6]})",
        f"Date: {tk[1]}",
        f"Trip: {tk[7]}  |  Route: {tk[8]}",
        f"Departure: {tk[9]}  Arrival: {tk[10]}  Travel Date: {tk[11]}",
        f"Bus: {tk[12]} ({tk[13]})",
        f"Seats: {tk[4]}  |  Count: {tk[2]}",
        f"Total Fare: ₹{tk[3]}",
    ]
    for line in lines:
        c.drawString(50, y, line)
        y -= 20
    c.showPage()
    c.save()
    pdf = buf.getvalue()
    buf.close()
    from flask import Response
    return Response(pdf, headers={
        'Content-Type': 'application/pdf',
        'Content-Disposition': f'attachment; filename=ticket_{booking_id}.pdf'
    })


# -------- Admin --------
@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        pwd = request.form.get("password", "")
        if _admin.authenticate(pwd):
            session["admin"] = True
            return redirect(url_for("admin_dashboard"))
        flash("Invalid admin password", "error")
    return render_template("admin_login.html")


def admin_required():
    return session.get("admin") is True


@app.route("/admin/dashboard")
def admin_dashboard():
    if not admin_required():
        return redirect(url_for("admin_login"))
    # feedback stats
    counts = _db.execute_query(
        "SELECT sentiment, COUNT(*) FROM FEEDBACK WHERE comment IS NOT NULL GROUP BY sentiment"
    ) or []
    stats = {"positive": 0, "negative": 0, "neutral": 0}
    for s, c in counts:
        stats[s or "neutral"] = c
    recent = _db.execute_query(
        "SELECT f.created_at, f.sentiment, f.score, f.comment, f.trip_id, b.booking_id FROM FEEDBACK f JOIN BOOKING b ON f.booking_id=b.booking_id WHERE f.comment IS NOT NULL ORDER BY f.created_at DESC LIMIT 20"
    ) or []
    return render_template("admin_dashboard.html", stats=stats, feedbacks=recent)


@app.route("/admin/api/buses")
def admin_api_buses():
    if not admin_required():
        return jsonify({"error": "unauthorized"}), 401
    rows = _db.execute_query("SELECT bus_id, bus_number, model, total_seats FROM BUS ORDER BY bus_number") or []
    data = [
        {"bus_id": r[0], "bus_number": r[1], "model": r[2], "total_seats": r[3]}
    for r in rows]
    return jsonify(data)


@app.route("/admin/add-bus", methods=["POST"]) 
def admin_add_bus():
    if not admin_required():
        return redirect(url_for("admin_login"))
    bus_number = request.form.get("bus_number", "")
    license_plate = request.form.get("license_plate", "")
    model = request.form.get("model", "")
    total_seats = int(request.form.get("total_seats", 0))
    amenities = request.form.get("amenities", "")
    _admin.add_bus(bus_number, license_plate, model, total_seats, amenities)
    flash("Bus added (check console for ID)", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/schedule-trip", methods=["POST"]) 
def admin_schedule_trip():
    if not admin_required():
        return redirect(url_for("admin_login"))
    bus_id = request.form.get("bus_id", "")
    route_name = request.form.get("route_name", "")
    departure_time = request.form.get("departure_time", "")
    arrival_time = request.form.get("arrival_time", "")
    trip_date = request.form.get("trip_date", "")
    driver_name = request.form.get("driver_name", "")
    _admin.schedule_trip(bus_id, route_name, departure_time, arrival_time, trip_date, driver_name)
    flash("Trip scheduled", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/register-driver", methods=["POST"]) 
def admin_register_driver():
    if not admin_required():
        return redirect(url_for("admin_login"))
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()
    license_number = request.form.get("license_number", "").strip()
    password = request.form.get("password", "").strip()
    if not (name and email and license_number and password):
        flash("Name, Email, License and Password are required", "error")
        return redirect(url_for("admin_dashboard"))
    did = _driver.register_driver(name, email, phone, license_number, password)
    if did:
        flash("Driver registered", "success")
    else:
        flash("Driver registration failed (email/license may exist)", "error")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("admin_login"))


# -------- Driver --------
@app.route("/driver", methods=["GET", "POST"])
def driver_login():
    if request.method == "POST":
        email = request.form.get("email", "")
        password = request.form.get("password", "")
        if _driver.login(email, password):
            session["driver"] = _driver.current_driver
            return redirect(url_for("driver_dashboard"))
        flash("Invalid email or password", "error")
    return render_template("driver_login.html")


def driver_required():
    return session.get("driver") is not None


@app.route("/driver/dashboard")
def driver_dashboard():
    if not driver_required():
        return redirect(url_for("driver_login"))
    # fetch trips for current driver
    drv = session.get("driver")
    query = (
        "SELECT t.trip_id, t.route_name, t.departure_time, t.arrival_time, t.available_seats, t.trip_date, t.status, b.bus_number, b.model "
        "FROM TRIP t JOIN BUS b ON t.bus_id=b.bus_id "
        "WHERE t.driver_name=%s AND t.trip_date >= %s ORDER BY t.trip_date, t.departure_time"
    )
    trips = _db.execute_query(query, (drv["name"], datetime.now().date()))
    return render_template("driver_dashboard.html", driver=drv, trips=trips)


@app.route("/driver/update-status", methods=["POST"])
def driver_update_status():
    if not driver_required():
        return redirect(url_for("driver_login"))
    trip_id = request.form.get("trip_id", "").strip()
    status = request.form.get("status", "").strip()
    if not trip_id or not status:
        flash("Trip and status are required", "error")
        return redirect(url_for("driver_dashboard"))
    # Update in DB, ensuring the driver owns the trip
    drv = session.get("driver")
    verify = _db.execute_query("SELECT driver_name FROM TRIP WHERE trip_id=%s", (trip_id,))
    if not verify or (verify[0][0] or '').strip().lower() != (drv["name"] or '').strip().lower():
        flash("Not authorized for this trip", "error")
        return redirect(url_for("driver_dashboard"))
    _db.execute_query("UPDATE TRIP SET status=%s WHERE trip_id=%s", (status, trip_id))
    flash(f"Trip status updated to {status}", "success")
    if status.lower() == "completed":
        count = invite_feedback_for_trip(trip_id)
        flash(f"Feedback invitations sent: {count}", "success")
        if count and not (app.config.get("MAIL_SERVER") and app.config.get("MAIL_USERNAME") and app.config.get("MAIL_PASSWORD")):
            flash("Email is not configured. Links were printed in the server console.", "warning")
    return redirect(url_for("driver_dashboard"))


@app.route("/driver/logout")
def driver_logout():
    session.pop("driver", None)
    _driver.current_driver = None
    return redirect(url_for("driver_login"))


# -------- Feedback --------
@app.route("/feedback/<token>", methods=["GET", "POST"])
def feedback_form(token):
    rows = _db.execute_query("SELECT feedback_id, booking_id, passenger_id, trip_id, comment, sentiment, score FROM FEEDBACK WHERE token=%s", (token,))
    if not rows:
        return render_template("feedback_form.html", invalid=True)
    fid, booking_id, passenger_id, trip_id, comment, sentiment, score = rows[0]
    if request.method == "POST":
        user_comment = request.form.get("comment", "").strip()
        sent_label, sent_score = analyze_sentiment(user_comment)
        _db.execute_query(
            "UPDATE FEEDBACK SET comment=%s, sentiment=%s, score=%s WHERE feedback_id=%s",
            (user_comment, sent_label, sent_score, fid)
        )
        return render_template("feedback_form.html", submitted=True)
    return render_template("feedback_form.html", invalid=False, submitted=False)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=True)
