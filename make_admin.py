"""
make_admin.py
One-off script to create the first admin account, since public registration
is locked to always create role='student' (by design — see app.py).

Run this ONCE from your project root:
    py make_admin.py

Edit the ADMIN_EMAIL / ADMIN_PASSWORD / ADMIN_NAME constants below before
running if you want different credentials. Safe to re-run — it won't create
a duplicate if the email already exists.
"""

from app import app, db
from models.student import Student

ADMIN_NAME = "Admin User"
ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "admin1234"  # change this before actually submitting/deploying


def create_admin():
    existing = Student.query.filter_by(email=ADMIN_EMAIL).first()
    if existing:
        if existing.role == 'admin':
            print(f"Admin account already exists: {ADMIN_EMAIL}")
        else:
            existing.role = 'admin'
            db.session.commit()
            print(f"Existing account {ADMIN_EMAIL} upgraded to admin.")
        return

    last_student = Student.query.order_by(Student.id.desc()).first()
    next_num = (last_student.id + 1) if last_student else 1
    student_id = f"STU{next_num:03d}"

    admin = Student(
        student_id=student_id,
        name=ADMIN_NAME,
        email=ADMIN_EMAIL,
        role='admin',
        branch=None,
        cgpa=None,
        skills='',
        interests='',
        preferred_location=None,
        experience_months=0,
    )
    admin.set_password(ADMIN_PASSWORD)

    db.session.add(admin)
    db.session.commit()

    print("Admin account created:")
    print(f"  Email:    {ADMIN_EMAIL}")
    print(f"  Password: {ADMIN_PASSWORD}")
    print("Log in at /login with these credentials to reach /admin/dashboard.")


if __name__ == '__main__':
    with app.app_context():
        create_admin()