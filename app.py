from flask import Flask, render_template, request
import sqlite3
import qrcode
import uuid
import os
import json
from flask_mail import Mail, Message
from flask import send_from_directory
from datetime import datetime


# -------------------
# APP + DATABASE SETUP
# -------------------
app = Flask(__name__)

# SQLite Database
DATABASE = "registrations.db"

def init_db():
    """Initialize SQLite database with registrations table"""
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS registrations (
            id TEXT PRIMARY KEY,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL,
            meals TEXT NOT NULL,
            meal_tickets INTEGER NOT NULL DEFAULT 1,
            activities TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Migration: Add meal_tickets column if it doesn't exist
    cursor.execute("PRAGMA table_info(registrations)")
    columns = [column[1] for column in cursor.fetchall()]
    
    if 'meal_tickets' not in columns:
        cursor.execute("""
            ALTER TABLE registrations ADD COLUMN meal_tickets INTEGER NOT NULL DEFAULT 1
        """)
    
    conn.commit()
    conn.close()

# Initialize database on startup
init_db()

# QR folder
QR_FOLDER = "qr_codes"
os.makedirs(QR_FOLDER, exist_ok=True)

# -------------------
# EMAIL CONFIG
# -------------------
app.config['MAIL_SERVER'] = 'smtp.gmail.com'        # example: Gmail SMTP
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'sirfmt@gmail.com'       # <-- replace
app.config['MAIL_PASSWORD'] = 'your_email_passwo'        # <-- replace
app.config['MAIL_DEFAULT_SENDER'] = 'sirfmt@gmail.com'

mail = Mail(app)

# -------------------
# ROUTE: FORM
# -------------------
@app.route("/", methods=["GET"])
def index():
    return render_template("form.html")
#---------------------
#ROUTE: SERVE QR_CODE
#---------------------
@app.route('/qr_codes/<filename>')
def qr_codes(filename):
    return send_from_directory(QR_FOLDER, filename)

# -------------------
# ROUTE: SUBMIT FORM
# -------------------
@app.route("/submit", methods=["POST"])
def submit():
    full_name = request.form.get("full_name")
    meals = request.form.get("meals")
    meal_tickets = request.form.get("meal_tickets")
    activities = request.form.getlist("activities")
    email = request.form.get("email")

    # Unique ID
    user_id = str(uuid.uuid4())

    # Convert activities list to comma-separated string
    activities_str = ",".join(activities) if activities else ""

    # Data structure for QR code
    data = {
        "id": user_id,
        "full_name": full_name,
        "meals": meals,
        "meal_tickets": meal_tickets,
        "activities": activities,
        "email": email
    }

    # Insert into SQLite
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO registrations (id, full_name, email, meals, meal_tickets, activities)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (user_id, full_name, email, meals, meal_tickets, activities_str))
    conn.commit()
    conn.close()

    # Create QR Code
    qr_data = json.dumps(data)
    qr = qrcode.make(qr_data)

    qr_filename = f"{user_id}.png"
    qr_path = f"{QR_FOLDER}/{qr_filename}"
    qr.save(qr_path)

    # -------------------
    # SEND EMAIL WITH QR
    # -------------------
    # msg = Message(
    #     subject="Your QR Code Confirmation",
    #     recipients=[email]
    # )
    # msg.body = f"Hello {full_name},\n\nYour registration is confirmed. Please find your QR code attached."

    # with app.open_resource(qr_path) as fp:
    #     msg.attach(qr_filename, "image/png", fp.read())

    # mail.send(msg)

    # -------------------
    # RETURN QR INLINE
    # -------------------
    return render_template("success.html", full_name=full_name, qr_image=qr_filename)

# -------------------
# ROUTE: QR SCANNER PAGE
# -------------------
@app.route("/scanner", methods=["GET"])
def scanner():
    return render_template("scanner.html")

# -------------------
# ROUTE: DECODE QR DATA
# -------------------
@app.route("/decode-qr", methods=["POST"])
def decode_qr():
    """Decode QR code data from frontend"""
    qr_data = request.json.get("qr_data")
    
    try:
        data = json.loads(qr_data)
        return {
            "success": True,
            "data": data
        }
    except json.JSONDecodeError:
        return {
            "success": False,
            "error": "Invalid QR code data"
        }, 400

# -------------------
# ROUTE: PROCESS MEAL SCAN
# -------------------
@app.route("/scan-meal", methods=["POST"])
def scan_meal():
    """Process meal ticket deduction and return updated count"""
    qr_data = request.json.get("qr_data")
    
    try:
        data = json.loads(qr_data)
        user_id = data.get("id")
        
        if not user_id:
            return {
                "success": False,
                "error": "Invalid QR code - no user ID found"
            }, 400
        
        # Get current meal tickets
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        cursor.execute("SELECT meal_tickets FROM registrations WHERE id = ?", (user_id,))
        result = cursor.fetchone()
        
        if not result:
            conn.close()
            return {
                "success": False,
                "error": "User not found in database"
            }, 404
        
        current_tickets = result[0]
        
        if current_tickets <= 0:
            conn.close()
            return {
                "success": False,
                "error": "No meal tickets remaining",
                "remaining": 0
            }, 400
        
        # Deduct one meal ticket
        new_tickets = current_tickets - 1
        cursor.execute(
            "UPDATE registrations SET meal_tickets = ? WHERE id = ?",
            (new_tickets, user_id)
        )
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "data": data,
            "previous_tickets": current_tickets,
            "remaining_tickets": new_tickets
        }
    except json.JSONDecodeError:
        return {
            "success": False,
            "error": "Invalid QR code data"
        }, 400
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }, 500

# -------------------
# RUN APP
# -------------------
if __name__ == "__main__":
    app.run(debug=True)
