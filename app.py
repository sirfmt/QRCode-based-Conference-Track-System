from flask import Flask, render_template, request
from pymongo import MongoClient
import qrcode
import uuid
import os
import json
from flask_mail import Mail, Message
from flask import send_from_directory


# -------------------
# APP + DATABASE SETUP
# -------------------
app = Flask(__name__)

# MongoDB
client = MongoClient("mongodb://localhost:27017/")
db = client["event_db"]
collection = db["registrations"]

# QR folder
QR_FOLDER = "qr_codes"
os.makedirs(QR_FOLDER, exist_ok=True)

# -------------------
# EMAIL CONFIG
# -------------------
app.config['MAIL_SERVER'] = 'smtp.gmail.com'        # example: Gmail SMTP
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'your_email@gmail.com'       # <-- replace
app.config['MAIL_PASSWORD'] = 'your_email_password'        # <-- replace
app.config['MAIL_DEFAULT_SENDER'] = 'your_email@gmail.com'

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
    activities = request.form.getlist("activities")
    email = request.form.get("email")

    # Unique ID
    user_id = str(uuid.uuid4())

    # Data structure
    data = {
        "_id": user_id,
        "full_name": full_name,
        "meals": meals,
        "activities": activities,
        "email": email
    }

    # Insert into MongoDB
    collection.insert_one(data)

    # Create QR Code
    qr_data = json.dumps(data)
    qr = qrcode.make(qr_data)

    qr_filename = f"{user_id}.png"
    qr_path = f"{QR_FOLDER}/{qr_filename}"
    qr.save(qr_path)

    # -------------------
    # SEND EMAIL WITH QR
    # -------------------
    msg = Message(
        subject="Your QR Code Confirmation",
        recipients=[email]
    )
    msg.body = f"Hello {full_name},\n\nYour registration is confirmed. Please find your QR code attached."

    with app.open_resource(qr_path) as fp:
        msg.attach(qr_filename, "image/png", fp.read())

    mail.send(msg)

    # -------------------
    # RETURN QR INLINE
    # -------------------
    return render_template("success.html", full_name=full_name, qr_image=qr_filename)


# -------------------
# RUN APP
# -------------------
if __name__ == "__main__":
    app.run(debug=True)
