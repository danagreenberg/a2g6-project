import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()

def send_alert_email(alert):
    msg = EmailMessage()
    msg["Subject"] = f"[SECURITY ALERT] Quarantined file from {alert['lab_id']}"
    msg["From"] = os.environ["GMAIL_USER"]
    msg["To"] = os.environ["ALERT_TO"]
    msg.set_content(
        "A file was isolated in quarantine.\n\n"
        f"Time: {alert['time']}\n"
        f"Lab: {alert['lab_id']}\n"
        f"File: {alert['file']}\n"
        f"Reason: {alert['reason']}\n"
        f"Quarantine path: {alert['quarantine_path']}\n"
    )
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(os.environ["GMAIL_USER"], os.environ["GMAIL_APP_PASSWORD"])
        smtp.send_message(msg)
    print("Email sent to", msg["To"])