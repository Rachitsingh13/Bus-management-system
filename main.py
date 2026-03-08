# file: main.py

from datetime import datetime, timedelta
from database import DatabaseManager
from utils import AuthManager
from passenger import PassengerModule
from driver import DriverModule
from admin import AdminModule


class BusManagementSystem:
    def __init__(self):
        # Initialize database and modules
        self.db_manager = DatabaseManager()  # MySQL-compati                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        ble
        self.auth_manager = AuthManager()
        self.passenger_module = PassengerModule(self.db_manager, self.auth_manager)
        self.driver_module = DriverModule(self.db_manager, self.auth_manager)
        self.admin_module = AdminModule(self.db_manager, self.auth_manager)

        # Add sample data
        self.add_sample_data()

    # ------------------ SAMPLE DATA ------------------
    def add_sample_data(self):
        """Add sample data for demonstration"""
        try:
            check_query = "SELECT COUNT(*) FROM BUS"
            result = self.db_manager.execute_query(check_query)

            if result and result[0][0] == 0:
                # Sample buses
                buses = [
                    ("BUS_SAMPLE_1", "B1001", "ABC123", "Volvo Coach", 50, "AC, WiFi, Charging"),
                    ("BUS_SAMPLE_2", "B1002", "DEF456", "Mercedes Bus", 45, "AC, WiFi, TV"),
                ]
                for bus in buses:
                    self.db_manager.execute_query(
                        'INSERT INTO BUS (bus_id, bus_number, license_plate, model, total_seats, amenities) VALUES (%s, %s, %s, %s, %s, %s)',
                        bus
                    )

                # Sample trips
                today = datetime.now().date()
                tomorrow = today + timedelta(days=1)
                trips = [
                    ("TRIP_SAMPLE_1", "BUS_SAMPLE_1", "City A to City B", "08:00", "12:00", 50, today, "John Driver"),
                    ("TRIP_SAMPLE_2", "BUS_SAMPLE_2", "City A to City C", "10:00", "14:00", 45, today, "Jane Driver"),
                    ("TRIP_SAMPLE_3", "BUS_SAMPLE_1", "City B to City A", "09:00", "13:00", 50, tomorrow, "Mike Driver"),
                ]

                for trip in trips:
                    trip_id, bus_id, route_name, dep_time, arr_time, seats, trip_date, driver = trip
                    # Format departure and arrival as full datetime strings
                    dep_datetime = f"{trip_date} {dep_time}:00"  # YYYY-MM-DD HH:MM:SS
                    arr_datetime = f"{trip_date} {arr_time}:00"

                    self.db_manager.execute_query(
                        'INSERT INTO TRIP (trip_id, bus_id, route_name, departure_time, arrival_time, available_seats, trip_date, driver_name, status) '
                        'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, "scheduled")',
                        (trip_id, bus_id, route_name, dep_datetime, arr_datetime, seats, trip_date, driver)
                    )

                print("Sample data added successfully!")
        except Exception as e:
            print(f"Error adding sample data: {e}")

    # ------------------ MAIN LOOP ------------------
    def run(self):
        print("=== BUS MANAGEMENT SYSTEM ===")
        while True:
            print("\nMain Menu:")
            print("1. Passenger Module")
            print("2. Driver Module")
            print("3. Admin Module")
            print("4. Exit")

            choice = input("Enter your choice (1-4): ").strip()
            if choice == "1":
                self.passenger_menu()
            elif choice == "2":
                self.driver_menu()
            elif choice == "3":
                self.admin_menu()
            elif choice == "4":
                print("Thank you for using Bus Management System!")
                break
            else:
                print("Invalid choice! Please try again.")

    # ------------------ PASSENGER MODULE ------------------
    def passenger_menu(self):
        while True:
            print("\nPassenger Module:")
            print("1. Register")
            print("2. Login")
            print("3. View Bus Schedules")
            print("4. Book Seats")
            print("5. View My Bookings")
            print("6. Back to Main Menu")

            choice = input("Enter your choice (1-6): ").strip()
            if choice == "1":
                self.register_passenger()
            elif choice == "2":
                self.login_passenger()
            elif choice == "3":
                self.view_schedules()
            elif choice == "4":
                self.book_seats_menu()
            elif choice == "5":
                self.passenger_module.view_my_bookings()
            elif choice == "6":
                break
            else:
                print("Invalid choice!")

    def register_passenger(self):
        print("\nPassenger Registration:")
        name = input("Full Name: ").strip()
        email = input("Email: ").strip()
        phone = input("Phone Number: ").strip()
        password = input("Password: ").strip()
        dob = input("Date of Birth (YYYY-MM-DD): ").strip()
        self.passenger_module.register_passenger(name, email, phone, password, dob)

    def login_passenger(self):
        print("\nPassenger Login:")
        email = input("Email: ").strip()
        password = input("Password: ").strip()
        self.passenger_module.login(email, password)

    def view_schedules(self):
        route = input("Enter route to search (optional): ").strip()
        date_input = input("Enter date (YYYY-MM-DD, optional): ").strip()
        date = date_input if date_input else None
        self.passenger_module.view_bus_schedules(route, date)

    def book_seats_menu(self):
        if not self.passenger_module.current_passenger:
            print("Please login first!")
            return
        trip_id = input("Enter Trip ID: ").strip()
        try:
            num_seats = int(input("Number of seats: ").strip())
            self.passenger_module.book_seats(trip_id, num_seats)
        except ValueError:
            print("Invalid number of seats!")

    # ------------------ DRIVER MODULE ------------------
    def driver_menu(self):
        while True:
            print("\nDriver Module:")
            print("1. Register")
            print("2. Login")
            print("3. View Assigned Routes")
            print("4. Update Trip Status")
            print("5. Send Emergency Alert")
            print("6. Back to Main Menu")

            choice = input("Enter your choice (1-6): ").strip()
            if choice == "1":
                self.register_driver()
            elif choice == "2":
                self.login_driver()
            elif choice == "3":
                self.driver_module.view_assigned_routes()
            elif choice == "4":
                self.update_trip_status()
            elif choice == "5":
                self.send_emergency_alert()
            elif choice == "6":
                break
            else:
                print("Invalid choice!")

    def register_driver(self):
        print("\nDriver Registration:")
        name = input("Full Name: ").strip()
        email = input("Email: ").strip()
        phone = input("Phone Number: ").strip()
        license_number = input("License Number: ").strip()
        self.driver_module.register_driver(name, email, phone, license_number)

    def login_driver(self):
        print("\nDriver Login:")
        email = input("Email: ").strip()
        self.driver_module.login(email)

    def update_trip_status(self):
        if not self.driver_module.current_driver:
            print("Please login first!")
            return
        trip_id = input("Enter Trip ID: ").strip()
        print("Status options: scheduled, in-progress, delayed, completed, cancelled")
        status = input("Enter new status: ").strip()
        self.driver_module.update_trip_status(trip_id, status)

    def send_emergency_alert(self):
        if not self.driver_module.current_driver:
            print("Please login first!")
            return
        trip_id = input("Enter Trip ID: ").strip()
        message = input("Emergency message: ").strip()
        self.driver_module.send_emergency_alert(trip_id, message)

    # ------------------ ADMIN MODULE ------------------
    def admin_menu(self):
        print("\nAdmin Login:")
        password = input("Enter admin password: ").strip()
        if not self.admin_module.authenticate(password):
            print("Invalid admin password!")
            return

        while True:
            print("\nAdmin Dashboard:")
            print("1. Add New Bus")
            print("2. Schedule Trip")
            print("3. View Reports")
            print("4. Back to Main Menu")

            choice = input("Enter your choice (1-4): ").strip()
            if choice == "1":
                self.add_bus_menu()
            elif choice == "2":
                self.schedule_trip_menu()
            elif choice == "3":
                self.admin_module.view_reports()
            elif choice == "4":
                break
            else:
                print("Invalid choice!")

    def add_bus_menu(self):
        print("\nAdd New Bus:")
        bus_number = input("Bus Number: ").strip()
        license_plate = input("License Plate: ").strip()
        model = input("Bus Model: ").strip()
        try:
            total_seats = int(input("Total Seats: ").strip())
            amenities = input("Amenities: ").strip()
            self.admin_module.add_bus(bus_number, license_plate, model, total_seats, amenities)
        except ValueError:
            print("Invalid input for total seats.")

    def schedule_trip_menu(self):
        print("\nSchedule New Trip:")
        bus_id = input("Bus ID: ").strip()
        route_name = input("Route Name: ").strip()
        departure_time = input("Departure Time (HH:MM): ").strip()
        arrival_time = input("Arrival Time (HH:MM): ").strip()
        trip_date = input("Trip Date (YYYY-MM-DD): ").strip()
        driver_name = input("Driver Name: ").strip()
        self.admin_module.schedule_trip(bus_id, route_name, departure_time, arrival_time, trip_date, driver_name)


# ------------------ RUN SYSTEM ------------------
if __name__ == "__main__":
    system = BusManagementSystem()
    system.run()
