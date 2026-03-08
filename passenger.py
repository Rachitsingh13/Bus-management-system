from datetime import datetime
import random
import mysql.connector
from mysql.connector import Error

class PassengerModule:
    def __init__(self, db_manager, auth_manager):
        self.db_manager = db_manager
        self.auth_manager = auth_manager
        self.current_passenger = None

    def register_passenger(self, name, email, phone, password, dob):
        try:
            passenger_id = self.auth_manager.generate_id("PASS")
            hashed_password = self.auth_manager.hash_password(password)
            query = '''
                INSERT INTO PASSENGER (passenger_id, name, email, phone_number, password_hashed, date_of_birth)
                VALUES (%s, %s, %s, %s, %s, %s)
            '''
            self.db_manager.execute_query(query, (passenger_id, name, email, phone, hashed_password, dob))
            print("Registration successful! Your Passenger ID is:", passenger_id)
            return passenger_id
        except Error as e:
            if "Duplicate entry" in str(e):
                print("Error: Email already exists!")
            else:
                print("Database Error:", e)
            return None

    def login(self, email, password):
        query = "SELECT * FROM PASSENGER WHERE email = %s"
        result = self.db_manager.execute_query(query, (email,))
        if result and self.auth_manager.verify_password(password, result[0][4]):
            self.current_passenger = {
                'passenger_id': result[0][0],
                'name': result[0][1],
                'email': result[0][2]
            }
            print(f"Welcome back, {result[0][1]}!")
            return True
        else:
            print("Invalid email or password!")
            return False

    def view_bus_schedules(self, route=None, date=None):
        if date is None:
            date = datetime.now().date()

        query = '''
            SELECT t.trip_id, t.route_name, t.departure_time, t.arrival_time,
                   t.available_seats, t.driver_name, b.bus_number, b.model, b.amenities
            FROM TRIP t
            JOIN BUS b ON t.bus_id = b.bus_id
            WHERE t.trip_date = %s AND t.status = 'scheduled'
        '''
        params = [date]
        if route:
            query += " AND t.route_name LIKE %s"
            params.append(f"%{route}%")
        query += " ORDER BY t.departure_time"

        trips = self.db_manager.execute_query(query, tuple(params))
        if not trips:
            print("No trips found for the specified criteria.")
            return

        print("\n=== AVAILABLE BUS SCHEDULES ===")
        for trip in trips:
            print(f"Trip ID: {trip[0]} | Route: {trip[1]} | Departure: {trip[2]} | Arrival: {trip[3]}")
            print(f"Seats: {trip[4]} | Driver: {trip[5]} | Bus: {trip[6]} ({trip[7]}) | Amenities: {trip[8]}")
            print("-"*50)

    def book_seats(self, trip_id, num_seats):
        if not self.current_passenger:
            print("Please login first!")
            return None

        trip_query = "SELECT available_seats FROM TRIP WHERE trip_id = %s"
        trip_result = self.db_manager.execute_query(trip_query, (trip_id,))
        if not trip_result:
            print("Invalid Trip ID!")
            return None

        available_seats = trip_result[0][0]
        if available_seats < num_seats:
            print(f"Only {available_seats} seats available!")
            return None

        seat_numbers = [f"{random.randint(1,50)}{random.choice(['A','B','C','D'])}" for _ in range(num_seats)]
        seat_numbers_str = ",".join(seat_numbers)
        base_fare = 100
        total_fare = base_fare * num_seats
        booking_id = self.auth_manager.generate_id("BOOK")

        query = '''
            INSERT INTO BOOKING (booking_id, passenger_id, trip_id, booking_date,
                                 number_of_seats, total_fare, seat_numbers)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        '''
        self.db_manager.execute_query(query, (
            booking_id, self.current_passenger['passenger_id'], trip_id,
            datetime.now().date(), num_seats, total_fare, seat_numbers_str
        ))

        update_query = "UPDATE TRIP SET available_seats = available_seats - %s WHERE trip_id = %s"
        self.db_manager.execute_query(update_query, (num_seats, trip_id))

        payment_id = self.auth_manager.generate_id("PAY")
        payment_query = '''
            INSERT INTO PAYMENT (payment_id, booking_id, amount, payment_date, payment_method, status)
            VALUES (%s, %s, %s, %s, 'online', 'completed')
        '''
        self.db_manager.execute_query(payment_query, (
            payment_id, booking_id, total_fare, datetime.now().date()
        ))

        print(f"Booking successful! Booking ID: {booking_id}")
        print(f"Seats: {seat_numbers_str} | Total Fare: ${total_fare}")
        return booking_id

    def view_my_bookings(self):
        if not self.current_passenger:
            print("Please login first!")
            return

        query = '''
            SELECT b.booking_id, b.booking_date, t.route_name, t.departure_time,
                   b.number_of_seats, b.total_fare, b.status, b.seat_numbers
            FROM BOOKING b
            JOIN TRIP t ON b.trip_id = t.trip_id
            WHERE b.passenger_id = %s
            ORDER BY b.booking_date DESC
        '''
        bookings = self.db_manager.execute_query(query, (self.current_passenger['passenger_id'],))
        if not bookings:
            print("No bookings found!")
            return

        print("\n=== MY BOOKINGS ===")
        for booking in bookings:
            print(f"Booking ID: {booking[0]} | Date: {booking[1]} | Route: {booking[2]}")
            print(f"Departure: {booking[3]} | Seats: {booking[4]} | Seat Numbers: {booking[7]} | Total Fare: ${booking[5]} | Status: {booking[6]}")
            print("-"*40)
