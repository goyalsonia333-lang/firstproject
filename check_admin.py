"""
check_admin.py
One-off diagnostic — checks whether the admin account exists and whether
the stored password actually verifies. Delete this file once done debugging.

Run with:
    py check_admin.py
"""

from app import app
from models.student import Student

with app.app_context():
    s = Student.query.filter_by(email='admin@example.com').first()

    if not s:
        print("No student found with that email at all.")
    else:
        print("Email in DB:", repr(s.email))
        print("Role in DB:", repr(s.role))
        print("Password check result:", s.check_password('admin1234'))