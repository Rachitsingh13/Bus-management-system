import mysql.connector
from mysql.connector import Error

class DatabaseManager:
    def __init__(self, host="localhost", user="root", password="mouse", database="bus_management"):
        self.host = host
        self.user = user
        self.password = password
        self.database = database
        self.init_database()

    def connect(self):
        """Create a new MySQL connection"""
        conn = mysql.connector.connect(
            host=self.host,
            user=self.user,
            password=self.password,
            database=self.database
        )
        return conn

    def init_database(self):
        """Initialize the database and create required tables if not exists"""
        try:
            conn = self.connect()
            cursor = conn.cursor()

            # PASSENGER
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS PASSENGER (
                    passenger_id VARCHAR(20) PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(100) UNIQUE NOT NULL,
                    phone_number VARCHAR(20),
                    password_hashed VARCHAR(255) NOT NULL,
                    date_of_birth DATE
                )
            ''')

            # BUS
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS BUS (
                    bus_id VARCHAR(20) PRIMARY KEY,
                    bus_number VARCHAR(50) UNIQUE NOT NULL,
                    license_plate VARCHAR(50) UNIQUE NOT NULL,
                    model VARCHAR(100),
                    total_seats INT,
                    amenities TEXT
                )
            ''')

            # TRIP
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS TRIP (
                    trip_id VARCHAR(20) PRIMARY KEY,
                    bus_id VARCHAR(20),
                    route_name VARCHAR(100) NOT NULL,
                    departure_time DATETIME,
                    arrival_time DATETIME,
                    available_seats INT,
                    trip_date DATE,
                    driver_name VARCHAR(100),
                    status VARCHAR(20) DEFAULT 'scheduled',
                    FOREIGN KEY (bus_id) REFERENCES BUS(bus_id) ON DELETE CASCADE
                )
            ''')

            # BOOKING
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS BOOKING (
                    booking_id VARCHAR(20) PRIMARY KEY,
                    passenger_id VARCHAR(20),
                    trip_id VARCHAR(20),
                    booking_date DATE,
                    number_of_seats INT,
                    total_fare DECIMAL(10,2),
                    status VARCHAR(20) DEFAULT 'confirmed',
                    seat_numbers TEXT,
                    FOREIGN KEY (passenger_id) REFERENCES PASSENGER(passenger_id) ON DELETE CASCADE,
                    FOREIGN KEY (trip_id) REFERENCES TRIP(trip_id) ON DELETE CASCADE
                )
            ''')

            # PAYMENT
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS PAYMENT (
                    payment_id VARCHAR(20) PRIMARY KEY,
                    booking_id VARCHAR(20),
                    amount DECIMAL(10,2),
                    payment_date DATE,
                    payment_method VARCHAR(50),
                    status VARCHAR(20),
                    FOREIGN KEY (booking_id) REFERENCES BOOKING(booking_id) ON DELETE CASCADE
                )
            ''')

            # DRIVER
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS DRIVER (
                    driver_id VARCHAR(20) PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(100) UNIQUE NOT NULL,
                    phone_number VARCHAR(20),
                    license_number VARCHAR(50) UNIQUE,
                    password_hashed VARCHAR(255),
                    status VARCHAR(20) DEFAULT 'active'
                )
            ''')

            # Add password_hashed column for existing installations (MySQL 8+ supports IF NOT EXISTS)
            try:
                cursor.execute("SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s AND TABLE_NAME='DRIVER' AND COLUMN_NAME='password_hashed'", (self.database,))
                r = cursor.fetchone()
                if not r or r[0] == 0:
                    cursor.execute("ALTER TABLE DRIVER ADD COLUMN password_hashed VARCHAR(255)")
            except Exception:
                pass

            # FEEDBACK (tokenized invitation and sentiment storage)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS FEEDBACK (
                    feedback_id VARCHAR(20) PRIMARY KEY,
                    booking_id VARCHAR(20) NOT NULL,
                    passenger_id VARCHAR(20) NOT NULL,
                    trip_id VARCHAR(20) NOT NULL,
                    token VARCHAR(64) UNIQUE NOT NULL,
                    comment TEXT,
                    sentiment VARCHAR(20),
                    score DECIMAL(5,4),
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (booking_id) REFERENCES BOOKING(booking_id) ON DELETE CASCADE,
                    FOREIGN KEY (passenger_id) REFERENCES PASSENGER(passenger_id) ON DELETE CASCADE,
                    FOREIGN KEY (trip_id) REFERENCES TRIP(trip_id) ON DELETE CASCADE
                )
            ''')

            # MAINTENANCE
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS MAINTENANCE (
                    maintenance_id VARCHAR(20) PRIMARY KEY,
                    bus_id VARCHAR(20),
                    maintenance_date DATE,
                    maintenance_type VARCHAR(100),
                    description TEXT,
                    cost DECIMAL(10,2),
                    status VARCHAR(20) DEFAULT 'scheduled',
                    FOREIGN KEY (bus_id) REFERENCES BUS(bus_id) ON DELETE CASCADE
                )
            ''')

            conn.commit()
            print("Database and tables initialized successfully!")

        except Error as e:
            print(f"Error while initializing database: {e}")
        finally:
            if conn.is_connected():
                cursor.close()
                conn.close()

    def execute_query(self, query, params=()):
        """Execute queries safely"""
        conn = None
        cursor = None
        result = None
        try:
            conn = self.connect()
            cursor = conn.cursor()
            cursor.execute(query, params)

            if query.strip().lower().startswith("select"):
                result = cursor.fetchall()
            else:
                conn.commit()
                result = cursor.rowcount

        except Error as e:
            print(f"MySQL Error: {e}")
            if conn:
                conn.rollback()
        finally:
            if cursor:
                cursor.close()
            if conn and conn.is_connected():
                conn.close()
        return result
