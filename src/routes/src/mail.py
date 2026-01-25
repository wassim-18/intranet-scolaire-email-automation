import smtplib
import os

SMTP = os.getenv("MAIL_SERVER")

def send_mail(to, subject, msg):

    message = f"""From: Intranet <no-reply>
To: {to}
Subject: {subject}

{msg}
"""

    server = smtplib.SMTP(SMTP)
    server.sendmail("no-reply", to, message)
    server.quit()
