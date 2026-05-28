import sqlite3

def get_db():
    conn = sqlite3.connect('campus_booking.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    # Create hostels table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS hostels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            gender TEXT NOT NULL
        )
    ''')

    # Create rooms table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hostel_id INTEGER NOT NULL,
            floor TEXT NOT NULL,
            room_number INTEGER NOT NULL,
            is_occupied INTEGER DEFAULT 0,
            FOREIGN KEY (hostel_id) REFERENCES hostels(id)
        )
    ''')

    # Create bookings table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            reg_number TEXT NOT NULL UNIQUE,
            programme TEXT NOT NULL,
            gender TEXT NOT NULL,
            room_id INTEGER NOT NULL,
            booking_ref TEXT NOT NULL UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (room_id) REFERENCES rooms(id)
        )
    ''')

    # Seed hostels if not already there
    cursor.execute("SELECT COUNT(*) FROM hostels")
    if cursor.fetchone()[0] == 0:
        hostels = [
            ('NC1', 'Female'),
            ('NC2', 'Male'),
            ('NC3', 'Male'),
            ('NC4', 'Female'),
            ('NC5', 'Female'),
            ('MANIFRED', 'Male'),
            ('SWINTON', 'Female'),
        ]
        cursor.executemany(
            "INSERT INTO hostels (name, gender) VALUES (?, ?)", hostels
        )

    # Seed rooms if not already there
    cursor.execute("SELECT COUNT(*) FROM rooms")
    if cursor.fetchone()[0] == 0:
        cursor.execute("SELECT id FROM hostels")
        hostel_ids = [row[0] for row in cursor.fetchall()]
        floors = ['G', 'F', 'S']
        rooms = []
        for hostel_id in hostel_ids:
            for floor in floors:
                for room_num in range(1, 101):
                    rooms.append((hostel_id, floor, room_num))
        cursor.executemany(
            "INSERT INTO rooms (hostel_id, floor, room_number) VALUES (?, ?, ?)",
            rooms
        )

    conn.commit()
    conn.close()
    print("Database initialised successfully.")

if __name__ == '__main__':
    init_db()