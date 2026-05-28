from flask import Flask, jsonify, request, session
from flask_cors import CORS
from flask_mail import Mail, Message
from database import get_db, init_db
import random
import string
from datetime import datetime
from functools import wraps

app = Flask(__name__)
app.secret_key = 'campus_booking_secret_2026'
CORS(app, supports_credentials=True)

ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = 'campus2026'

# Email configuration — replace with your Gmail address and app password
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'tinomuks1@gmail.com'
app.config['MAIL_PASSWORD'] = 'sbar xmey snbb dqxb'
app.config['MAIL_DEFAULT_SENDER'] = 'tinomuks1@gmail.com'

mail = Mail(app)
init_db()

# ─── HELPER FUNCTIONS ────────────────────────────────────────────────────────

def generate_booking_ref():
    return 'BK' + ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))

# ─── ROUTES ──────────────────────────────────────────────────────────────────

# Check if all rooms are booked
@app.route('/api/availability', methods=['GET'])
def check_availability():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM rooms WHERE is_occupied = 0")
    total_available = cursor.fetchone()[0]

    cursor.execute('''
        SELECT COUNT(*) FROM rooms r
        JOIN hostels h ON r.hostel_id = h.id
        WHERE r.is_occupied = 0 AND h.gender = 'Male'
    ''')
    male_available = cursor.fetchone()[0]

    cursor.execute('''
        SELECT COUNT(*) FROM rooms r
        JOIN hostels h ON r.hostel_id = h.id
        WHERE r.is_occupied = 0 AND h.gender = 'Female'
    ''')
    female_available = cursor.fetchone()[0]

    conn.close()

    return jsonify({
        'all_full': total_available == 0,
        'male_full': male_available == 0,
        'female_full': female_available == 0
    })


# Check if a reg number already has a booking
@app.route('/api/check-booking/<reg_number>', methods=['GET'])
def check_existing_booking(reg_number):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM bookings WHERE reg_number = ?", (reg_number,))
    booking = cursor.fetchone()
    conn.close()

    if booking:
        return jsonify({'has_booking': True})
    return jsonify({'has_booking': False})


# Get hostels by gender with availability info
@app.route('/api/hostels/<gender>', methods=['GET'])
def get_hostels(gender):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT h.id, h.name,
            COUNT(r.id) as total_rooms,
            SUM(CASE WHEN r.is_occupied = 0 THEN 1 ELSE 0 END) as available_rooms
        FROM hostels h
        JOIN rooms r ON r.hostel_id = h.id
        WHERE h.gender = ?
        GROUP BY h.id
    ''', (gender,))

    hostels = []
    for row in cursor.fetchall():
        hostels.append({
            'id': row['id'],
            'name': row['name'],
            'total_rooms': row['total_rooms'],
            'available_rooms': row['available_rooms'],
            'is_full': row['available_rooms'] == 0
        })

    conn.close()
    return jsonify(hostels)


# Allocate a random available room in a hostel
@app.route('/api/allocate-room/<int:hostel_id>', methods=['GET'])
def allocate_room(hostel_id):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT r.id, r.floor, r.room_number, h.name as hostel_name
        FROM rooms r
        JOIN hostels h ON r.hostel_id = h.id
        WHERE r.hostel_id = ? AND r.is_occupied = 0
    ''', (hostel_id,))

    available_rooms = cursor.fetchall()
    conn.close()

    if not available_rooms:
        return jsonify({'error': 'No available rooms in this hostel'}), 404

    selected = random.choice(available_rooms)

    return jsonify({
        'room_id': selected['id'],
        'floor': selected['floor'],
        'room_number': selected['room_number'],
        'hostel_name': selected['hostel_name'],
        'display': f"{selected['floor']}{selected['room_number']} {selected['hostel_name']} hostel"
    })


# Confirm booking
@app.route('/api/book', methods=['POST'])
def create_booking():
    data = request.get_json()
    full_name = data.get('full_name')
    reg_number = data.get('reg_number')
    programme = data.get('programme')
    gender = data.get('gender')
    room_id = data.get('room_id')
    student_email = data.get('email')

    if not all([full_name, reg_number, programme, gender, room_id]):
        return jsonify({'error': 'All fields are required'}), 400

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM bookings WHERE reg_number = ?", (reg_number,))
    if cursor.fetchone():
        conn.close()
        return jsonify({'error': 'This registration number already has a booking'}), 409

    cursor.execute("SELECT * FROM rooms WHERE id = ? AND is_occupied = 0", (room_id,))
    if not cursor.fetchone():
        conn.close()
        return jsonify({'error': 'Room is no longer available'}), 409

    booking_ref = generate_booking_ref()

    cursor.execute("UPDATE rooms SET is_occupied = 1 WHERE id = ?", (room_id,))

    cursor.execute('''
        INSERT INTO bookings (full_name, reg_number, programme, gender, room_id, booking_ref)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (full_name, reg_number, programme, gender, room_id, booking_ref))

    # Get room details for email
    cursor.execute('''
        SELECT r.floor, r.room_number, h.name as hostel_name
        FROM rooms r JOIN hostels h ON r.hostel_id = h.id
        WHERE r.id = ?
    ''', (room_id,))
    room = cursor.fetchone()

    conn.commit()
    conn.close()

    # Send confirmation email if address provided
    if student_email and room:
        try:
            room_display = f"{room['floor']}{room['room_number']} {room['hostel_name']} Hostel"
            msg = Message(
                subject='Campus Room Booking Confirmation',
                recipients=[student_email]
            )
            msg.html = f"""
            <div style="font-family: 'DM Sans', Arial, sans-serif; max-width: 560px; margin: 0 auto; background: #ffffff;">
                <div style="background: linear-gradient(135deg, #0a1628, #1a3a6b); padding: 40px 32px; text-align: center; border-radius: 16px 16px 0 0;">
                    <h1 style="color: #C9A84C; font-size: 28px; margin: 0 0 8px 0; font-family: Georgia, serif;">Booking Confirmed</h1>
                    <p style="color: rgba(255,255,255,0.6); font-size: 14px; margin: 0;">Campus Room Booking System</p>
                </div>
                <div style="padding: 32px; border: 1px solid #e2e8f0; border-top: none; border-radius: 0 0 16px 16px;">
                    <p style="color: #475569; font-size: 15px; margin: 0 0 24px 0;">Dear <strong style="color: #0a1628;">{full_name}</strong>,</p>
                    <p style="color: #475569; font-size: 14px; line-height: 1.6; margin: 0 0 24px 0;">Your room has been successfully booked. Here are your booking details:</p>
                    <div style="background: linear-gradient(135deg, #0a1628, #1a3a6b); border-radius: 12px; padding: 24px; text-align: center; margin: 0 0 24px 0;">
                        <p style="color: rgba(255,255,255,0.5); font-size: 11px; text-transform: uppercase; letter-spacing: 2px; margin: 0 0 8px 0;">Allocated Room</p>
                        <p style="color: #C9A84C; font-size: 28px; font-weight: 700; font-family: Georgia, serif; margin: 0 0 4px 0;">Room {room_display}</p>
                    </div>
                    <table style="width: 100%; border-collapse: collapse; margin: 0 0 24px 0;">
                        <tr style="border-bottom: 1px solid #f1f5f9;">
                            <td style="padding: 10px 0; font-size: 13px; color: #94a3b8; font-weight: 600;">Full Name</td>
                            <td style="padding: 10px 0; font-size: 13px; color: #0a1628; font-weight: 600; text-align: right;">{full_name}</td>
                        </tr>
                        <tr style="border-bottom: 1px solid #f1f5f9;">
                            <td style="padding: 10px 0; font-size: 13px; color: #94a3b8; font-weight: 600;">Reg Number</td>
                            <td style="padding: 10px 0; font-size: 13px; color: #0a1628; font-weight: 600; text-align: right;">{reg_number}</td>
                        </tr>
                        <tr style="border-bottom: 1px solid #f1f5f9;">
                            <td style="padding: 10px 0; font-size: 13px; color: #94a3b8; font-weight: 600;">Programme</td>
                            <td style="padding: 10px 0; font-size: 13px; color: #0a1628; font-weight: 600; text-align: right;">{programme}</td>
                        </tr>
                        <tr>
                            <td style="padding: 10px 0; font-size: 13px; color: #94a3b8; font-weight: 600;">Booking Reference</td>
                            <td style="padding: 10px 0; font-size: 14px; color: #C9A84C; font-weight: 800; text-align: right; font-family: monospace;">{booking_ref}</td>
                        </tr>
                    </table>
                    <p style="color: #94a3b8; font-size: 12px; text-align: center; margin: 0;">Please keep your booking reference safe. You will need it to manage your booking.</p>
                </div>
            </div>
            """
            mail.send(msg)
        except Exception as e:
            print(f"Email sending failed: {e}")

    return jsonify({
        'success': True,
        'booking_ref': booking_ref,
        'message': f'Booking successful! Your reference is {booking_ref}'
    })


# Get booking details by reg number
@app.route('/api/my-booking/<reg_number>', methods=['GET'])
def get_my_booking(reg_number):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT b.full_name, b.reg_number, b.programme, b.gender,
               b.booking_ref, b.created_at,
               r.floor, r.room_number, h.name as hostel_name
        FROM bookings b
        JOIN rooms r ON b.room_id = r.id
        JOIN hostels h ON r.hostel_id = h.id
        WHERE b.reg_number = ?
    ''', (reg_number,))

    booking = cursor.fetchone()
    conn.close()

    if not booking:
        return jsonify({'error': 'No booking found'}), 404

    return jsonify({
        'full_name': booking['full_name'],
        'reg_number': booking['reg_number'],
        'programme': booking['programme'],
        'gender': booking['gender'],
        'booking_ref': booking['booking_ref'],
        'created_at': booking['created_at'],
        'room': f"{booking['floor']}{booking['room_number']} {booking['hostel_name']} hostel"
    })


# Cancel a booking
@app.route('/api/cancel-booking', methods=['POST'])
def cancel_booking():
    data = request.get_json()
    reg_number = data.get('reg_number')

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT room_id FROM bookings WHERE reg_number = ?", (reg_number,))
    booking = cursor.fetchone()

    if not booking:
        conn.close()
        return jsonify({'error': 'No booking found'}), 404

    # Free the room
    cursor.execute("UPDATE rooms SET is_occupied = 0 WHERE id = ?", (booking['room_id'],))

    # Delete the booking
    cursor.execute("DELETE FROM bookings WHERE reg_number = ?", (reg_number,))

    conn.commit()
    conn.close()

    return jsonify({'success': True, 'message': 'Booking cancelled successfully'})


# Admin — get all bookings
@app.route('/api/admin/bookings', methods=['GET'])
def admin_get_bookings():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT b.full_name, b.reg_number, b.programme, b.gender,
               b.booking_ref, b.created_at,
               r.floor, r.room_number, h.name as hostel_name
        FROM bookings b
        JOIN rooms r ON b.room_id = r.id
        JOIN hostels h ON r.hostel_id = h.id
        ORDER BY b.created_at DESC
    ''')

    bookings = []
    for row in cursor.fetchall():
        bookings.append({
            'full_name': row['full_name'],
            'reg_number': row['reg_number'],
            'programme': row['programme'],
            'gender': row['gender'],
            'booking_ref': row['booking_ref'],
            'created_at': row['created_at'],
            'room': f"{row['floor']}{row['room_number']} {row['hostel_name']} hostel"
        })

    conn.close()
    return jsonify(bookings)


# Admin — get hostel summary
@app.route('/api/admin/summary', methods=['GET'])
def admin_summary():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT h.name, h.gender,
            COUNT(r.id) as total_rooms,
            SUM(CASE WHEN r.is_occupied = 1 THEN 1 ELSE 0 END) as occupied,
            SUM(CASE WHEN r.is_occupied = 0 THEN 1 ELSE 0 END) as available
        FROM hostels h
        JOIN rooms r ON r.hostel_id = h.id
        GROUP BY h.id
        ORDER BY h.gender, h.name
    ''')

    summary = []
    for row in cursor.fetchall():
        summary.append({
            'name': row['name'],
            'gender': row['gender'],
            'total_rooms': row['total_rooms'],
            'occupied': row['occupied'],
            'available': row['available']
        })

    conn.close()
    return jsonify(summary)

# Admin login
@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
        session['admin'] = True
        return jsonify({'success': True})
    return jsonify({'error': 'Invalid username or password'}), 401


# Admin logout
@app.route('/api/admin/logout', methods=['POST'])
def admin_logout():
    session.pop('admin', None)
    return jsonify({'success': True})


# Check admin session
@app.route('/api/admin/check-session', methods=['GET'])
def check_session():
    if session.get('admin'):
        return jsonify({'authenticated': True})
    return jsonify({'authenticated': False})


# Semester reset
@app.route('/api/admin/reset-semester', methods=['POST'])
def reset_semester():
    if not session.get('admin'):
        return jsonify({'error': 'Unauthorized'}), 401

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM bookings")
    cursor.execute("UPDATE rooms SET is_occupied = 0")
    conn.commit()
    conn.close()

    return jsonify({'success': True, 'message': 'Semester reset successful. All bookings cleared.'})
if __name__ == '__main__':
    app.run(debug=True, port=5000)