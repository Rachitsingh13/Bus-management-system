from datetime import datetime, timedelta
import mysql.connector

class AdminModule:
    def __init__(self, db_manager, auth_manager):
        self.db_manager = db_manager
        self.auth_manager = auth_manager
        self.admin_password = "admin123"

    def authenticate(self, password):
        return password == self.admin_password

    def add_bus(self, bus_number, license_plate, model, total_seats, amenities):
        try:
            bus_id = self.auth_manager.generate_id("BUS")
            query = '''
                INSERT INTO BUS (bus_id, bus_number, license_plate, model, total_seats, amenities)
                VALUES (%s, %s, %s, %s, %s, %s)
            '''
            self.db_manager.execute_query(query, (bus_id, bus_number, license_plate, model, total_seats, amenities))
            print("Bus added successfully! Bus ID:", bus_id)
            return bus_id
        except mysql.connector.IntegrityError:
            print("Error: Bus number or license plate already exists!")
            return None
        except Exception as e:
            print(f"Error adding bus: {e}")
            return None

    def schedule_trip(self, bus_id, route_name, departure_time, arrival_time, trip_date, driver_name):
        try:
            trip_id = self.auth_manager.generate_id("TRIP")
            bus_query = "SELECT total_seats FROM BUS WHERE bus_id = %s"
            bus_result = self.db_manager.execute_query(bus_query, (bus_id,))
            if not bus_result:
                print("Invalid Bus ID!")
                return None
            total_seats = bus_result[0][0]

            dep_datetime = datetime.strptime(f"{trip_date} {departure_time}", "%Y-%m-%d %H:%M")
            arr_datetime = datetime.strptime(f"{trip_date} {arrival_time}", "%Y-%m-%d %H:%M")
            if arr_datetime <= dep_datetime:
                arr_datetime += timedelta(days=1)

            query = '''
                INSERT INTO TRIP (
                    trip_id, bus_id, route_name, departure_time,
                    arrival_time, available_seats, trip_date, driver_name, status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'scheduled')
            '''
            self.db_manager.execute_query(query, (
                trip_id, bus_id, route_name,
                dep_datetime.strftime("%Y-%m-%d %H:%M:%S"),
                arr_datetime.strftime("%Y-%m-%d %H:%M:%S"),
                total_seats, trip_date, driver_name
            ))
            print(f"Trip scheduled successfully! Trip ID: {trip_id}")
            return trip_id
        except Exception as e:
            print(f"Error scheduling trip: {e}")
            return None

    def view_reports(self):
        today = datetime.now().date()
        bookings_query = 'SELECT COUNT(*), SUM(total_fare) FROM BOOKING WHERE booking_date = %s'
        bookings_result = self.db_manager.execute_query(bookings_query, (today,))
        print(f"Today's Bookings: {bookings_result[0][0]} | Revenue: ₹{bookings_result[0][1] or 0}")
