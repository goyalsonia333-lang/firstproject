"""
models/student.py
SQLAlchemy model for a registered student.
Schema mirrors data/students.csv so CSV rows can be loaded directly into this table.
"""

from datetime import datetime
import json
from werkzeug.security import generate_password_hash, check_password_hash

# Import the shared db instance from your app/extensions module.
# If your project initializes SQLAlchemy differently, update this import.
from database.db import db  # e.g. db = SQLAlchemy() defined in database/db.py


class Student(db.Model):
    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), unique=True, nullable=False)  # e.g. "STU001"

    # Basic info
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(20), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")  # "student" or "admin"

    # Academic info
    institute = db.Column(db.String(150), nullable=True)
    branch = db.Column(db.String(100), nullable=True)   # TODO: not collected at registration yet — needs a profile-completion step
    cgpa = db.Column(db.Float, nullable=True)            # TODO: same as above

    # Matching-relevant fields (stored as ';'-separated strings, same as CSV)
    skills = db.Column(db.Text, nullable=False, default="")
    interests = db.Column(db.Text, nullable=False, default="")
    preferred_location = db.Column(db.String(100), nullable=True)  # TODO: not collected at registration yet
    experience_months = db.Column(db.Integer, nullable=False, default=0)

    # Allocation status (useful once allocation.py assigns internships)
    is_allocated = db.Column(db.Boolean, default=False)
    allocated_internship_id = db.Column(
        db.String(20), db.ForeignKey("internships.internship_id"), nullable=True
    )
    match_score = db.Column(db.Float, nullable=True)
    match_breakdown = db.Column(db.Text, nullable=True)  # JSON string, e.g. '{"skills": 45.0, ...}'

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # ---------- Password helpers ----------
    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    # ---------- Convenience helpers for matching.py ----------
    def get_skills_list(self):
        return [s.strip() for s in self.skills.split(";") if s.strip()]

    def get_interests_list(self):
        return [i.strip() for i in self.interests.split(";") if i.strip()]

    def set_skills_list(self, skills_list):
        self.skills = ";".join(skills_list)

    def set_interests_list(self, interests_list):
        self.interests = ";".join(interests_list)

    def get_match_breakdown(self):
        """Returns the stored score breakdown as a dict, or {} if none exists yet."""
        if not self.match_breakdown:
            return {}
        try:
            return json.loads(self.match_breakdown)
        except (ValueError, TypeError):
            return {}

    # ---------- Serialization ----------
    def to_dict(self):
        return {
            "id": self.id,
            "student_id": self.student_id,
            "name": self.name,
            "email": self.email,
            "branch": self.branch,
            "cgpa": self.cgpa,
            "skills": self.get_skills_list(),
            "interests": self.get_interests_list(),
            "preferred_location": self.preferred_location,
            "experience_months": self.experience_months,
            "is_allocated": self.is_allocated,
            "allocated_internship_id": self.allocated_internship_id,
        }

    def __repr__(self):
        return f"<Student {self.student_id} - {self.name}>"