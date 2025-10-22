from flask import Flask, jsonify, request, session, render_template
import bcrypt
import mysql.connector
from dotenv import load_dotenv
import os
import random
import string
from functools import wraps

load_dotenv()


app = Flask(__name__, template_folder="app/templates")
app.secret_key = os.getenv('FLASK_SECRET', 'change_this_to_random')

def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv('DB_HOST', '127.0.0.1'),
        user=os.getenv('DB_USER'),
        password=os.getenv('DB_PASS'),
        database=os.getenv('DB_NAME')
    )

def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if session.get('role') != 'admin':
            return jsonify({'status':'error','message':'admin access required'}), 403
        return f(*args, **kwargs)
    return wrapper

def generate_ticket_token(user_id):
    letters = ''.join(random.choices(string.ascii_uppercase, k=2))
    return f"TKN-{user_id}-{letters}"

@app.route('/api/events', methods=['GET'])
def get_events():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM events ORDER BY start_datetime")
        events = cursor.fetchall()
    finally:
        cursor.close(); conn.close()
    return jsonify(events)

@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    user_id = data.get('user_id')
    event_id = data.get('event_id')

    if not user_id or not event_id:
        return jsonify({"status": "error", "message": "user_id and event_id required"}), 400

    token = generate_ticket_token(user_id)
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT registration_id FROM registrations WHERE user_id=%s AND event_id=%s", (user_id, event_id))
        if cursor.fetchone():
            return jsonify({"status": "error", "message": "already registered"}), 409
        cursor.execute(
            "INSERT INTO registrations (user_id, event_id, ticket_token) VALUES (%s, %s, %s)",
            (user_id, event_id, token)
        )
        conn.commit()
    except mysql.connector.Error as e:
        conn.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        cursor.close(); conn.close()

    return jsonify({"status": "success", "ticket_token": token})

@app.route('/api/checkin', methods=['POST'])
def checkin():
    data = request.get_json() or {}
    ticket_token = data.get('ticket_token')
    if not ticket_token:
        return jsonify({"status": "error", "message": "ticket_token required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE registrations SET status='checked_in' WHERE ticket_token=%s", (ticket_token,))
        conn.commit()
        if cursor.rowcount == 0:
            return jsonify({"status": "error", "message": "Invalid ticket_token"}), 404
    except mysql.connector.Error as e:
        conn.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        cursor.close(); conn.close()

    return jsonify({"status": "success", "message": f"{ticket_token} checked in"})

@app.route('/api/myregistrations', methods=['GET'])
def my_registrations():
    user_id = request.args.get('user_id')
    if not user_id:
        return jsonify({"status": "error", "message": "user_id required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT r.registration_id, r.ticket_token, r.status,
                   e.event_id, e.title, e.description, e.location,
                   e.start_datetime, e.end_datetime
            FROM registrations r
            JOIN events e ON r.event_id = e.event_id
            WHERE r.user_id = %s
            ORDER BY r.created_at DESC
        """, (user_id,))
        registrations = cursor.fetchall()
    except mysql.connector.Error as e:
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        cursor.close(); conn.close()
    return jsonify({"status": "success", "registrations": registrations})

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    email = data.get('email')
    password = data.get('password')
    if not email or not password:
        return jsonify({'status':'error','message':'email and password required'}), 400

    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT user_id, name, email, password, role FROM users WHERE email=%s", (email,))
        user = cur.fetchone()
    finally:
        cur.close(); conn.close()

    if not user:
        return jsonify({'status':'error','message':'invalid credentials'}), 401

    try:
        if bcrypt.checkpw(password.encode(), user['password'].encode()):
            session['user_id'] = user['user_id']
            session['name'] = user['name']
            session['role'] = user['role']
            return jsonify({'status':'success','user':{'user_id':user['user_id'],'name':user['name'],'role':user['role']}})
        else:
            return jsonify({'status':'error','message':'invalid credentials'}), 401
    except Exception:
        return jsonify({'status':'error','message':'password verification failed'}), 500

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'status':'success','message':'logged out'})

@app.route('/api/whoami', methods=['GET'])
def whoami():
    if 'user_id' not in session:
        return jsonify({'status':'error','message':'not logged in'}), 401
    return jsonify({'status':'success','user': {'user_id': session['user_id'], 'name': session.get('name'), 'role': session.get('role')}})

@app.route('/api/events', methods=['POST'])
@admin_required
def create_event():
    data = request.get_json() or {}
    required = ['title','start_datetime','end_datetime','location']
    if not all(k in data for k in required):
        return jsonify({'status':'error','message':'missing fields'}), 400

    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
           INSERT INTO events (title, description, start_datetime, end_datetime, location, created_by)
           VALUES (%s,%s,%s,%s,%s,%s)
        """, (data.get('title'), data.get('description'), data.get('start_datetime'),
              data.get('end_datetime'), data.get('location'), session.get('user_id')))
        conn.commit()
        return jsonify({'status':'success','event_id': cur.lastrowid})
    except Exception as e:
        conn.rollback()
        return jsonify({'status':'error','message':str(e)}), 500
    finally:
        cur.close(); conn.close()

@app.route('/api/admin/registrations', methods=['GET'])
@admin_required
def admin_registrations():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("""
          SELECT r.registration_id, r.ticket_token, r.status, r.created_at,
                 u.user_id, u.name AS user_name, u.email,
                 e.event_id, e.title AS event_title
          FROM registrations r
          JOIN users u ON r.user_id = u.user_id
          JOIN events e ON r.event_id = e.event_id
          ORDER BY r.created_at DESC
        """)
        rows = cur.fetchall()
    finally:
        cur.close(); conn.close()
    return jsonify({'status':'success','registrations': rows})

@app.route('/api/admin/checkin', methods=['POST'])
@admin_required
def admin_checkin():
    data = request.get_json() or {}
    token = data.get('ticket_token')
    reg_id = data.get('registration_id')
    if not token and not reg_id:
        return jsonify({'status':'error','message':'ticket_token or registration_id required'}), 400

    conn = get_db_connection()
    cur = conn.cursor()
    try:
        if token:
            cur.execute("UPDATE registrations SET status='checked_in' WHERE ticket_token=%s", (token,))
        else:
            cur.execute("UPDATE registrations SET status='checked_in' WHERE registration_id=%s", (reg_id,))
        if cur.rowcount == 0:
            conn.rollback()
            return jsonify({'status':'error','message':'no matching registration found'}), 404
        conn.commit()
        return jsonify({'status':'success','message':'checked in'})
    except Exception as e:
        conn.rollback()
        return jsonify({'status':'error','message':str(e)}), 500
    finally:
        cur.close(); conn.close()

@app.route('/')
def route_login():
    return render_template('login.html')

@app.route('/student')
def route_student():
    return render_template('student.html')

@app.route('/admin')
def route_admin():
    return render_template('admin.html')
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))  # Render sets $PORT
    app.run(host="0.0.0.0", port=port)
