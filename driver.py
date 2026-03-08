from datetime import datetime
import mysql.connector

class DriverModule:
    def __init__(self, db_manager, auth_manager):
        self.db_manager = db_manager
        self.auth_manager = auth_manager
        self.current_driver = None

    def register_driver(self, name, email, phone, license_number, password):
        try:
            driver_id = self.auth_manager.generate_id("DRIV")
            password_hashed = self.auth_manager.hash_password(password)
            query = '''
                INSERT INTO DRIVER (driver_id, name, email, phone_number, license_number, password_hashed)
                VALUES (%s, %s, %s, %s, %s, %s)
            '''
            self.db_manager.execute_query(query, (driver_id, name, email, phone, license_number, password_hashed))
            print("Driver registration successful! Driver ID:", driver_id)
            return driver_id
        except mysql.connector.IntegrityError:
            print("Error: Email or License number already exists!")
            return None
        except Exception as e:
            print(f"Error during driver registration: {e}")
            return None

    def login(self, email, password):
        query = "SELECT driver_id, name, email, password_hashed FROM DRIVER WHERE email = %s"
        result = self.db_manager.execute_query(query, (email,))
        if not result:
            print("Driver not found!")
            return False
        did, name, email_db, pwd_hash = result[0]
        if not pwd_hash or not self.auth_manager.verify_password(password, pwd_hash):
            print("Invalid password!")
            return False
        self.current_driver = {
            'driver_id': did,
            'name': name,
            'email': email_db
        }
        print(f"Welcome, Driver {name}!")
        return True

    def view_assigned_routes(self):
        if not self.current_driver:
            print("Please login first!")
            return

        query = '''
            SELECT trip_id, route_name, departure_time, arrival_time,
                   available_seats, trip_date, status
            FROM TRIP
            WHERE driver_name = %s AND trip_date >= %s
            ORDER BY trip_date, departure_time
        '''
        trips = self.db_manager.execute_query(query, (
            self.current_driver['name'], datetime.now().date()
        ))

        if not trips:
            print("No assigned routes found!")
            return

        print("\n=== ASSIGNED ROUTES ===")
        for trip in trips:
            print(f"Trip ID: {trip[0]} | Route: {trip[1]} | Date: {trip[5]}")
            print(f"Time: {trip[2]} - {trip[3]} | Seats: {trip[4]} | Status: {trip[6]}")
            print("-"*40)

    def update_trip_status(self, trip_id, status):
        if not self.current_driver:
            print("Please login first!")
            return False

        verify_query = "SELECT driver_name FROM TRIP WHERE trip_id = %s"
        trip_result = self.db_manager.execute_query(verify_query, (trip_id,))
        if not trip_result or trip_result[0][0] != self.current_driver['name']:
            print("Trip not found or you are not assigned to this trip!")
            return False

        update_query = "UPDATE TRIP SET status = %s WHERE trip_id = %s"
        self.db_manager.execute_query(update_query, (status, trip_id))
        print(f"Trip status updated to: {status}")
        return True
