"""
models/internship.py - Internship data-access layer.

Responsibility:
- Functions to create, read, update, delete internship records
  (e.g., add_internship, get_all_internships, update_seats)
- Mirrors student.py but for the internships table
"""
"""
models/internship.py
SQLAlchemy model for an internship listing.
Schema mirrors data/internships.csv so CSV rows can be loaded directly into this table.
"""

from datetime import datetime
from database.db import db


class Internship(db.Model):
    __tablename__ = "internships"

    id = db.Column(db.Integer, primary_key=True)
    internship_id = db.Column(db.String(20), unique=True, nullable=False)  # e.g. "INT001"

    title = db.Column(db.String(150), nullable=False)
    company = db.Column(db.String(150), nullable=False)
    sector = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(100), nullable=False)

    # ';'-separated string, same format as students.skills
    required_skills = db.Column(db.Text, nullable=False, default="")

    min_cgpa = db.Column(db.Float, nullable=False, default=0.0)
    capacity = db.Column(db.Integer, nullable=False, default=1)
    stipend_inr = db.Column(db.Integer, nullable=False, default=0)
    duration_weeks = db.Column(db.Integer, nullable=False, default=8)

    # Tracks how many seats are already filled once allocation.py runs
    seats_filled = db.Column(db.Integer, nullable=False, default=0)

    # Reverse side of the FK defined in models/student.py
    allocated_students = db.relationship(
        "Student", backref="allocated_internship", lazy=True
    )

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # ---------- Convenience helpers for matching.py ----------
    def get_required_skills_list(self):
        return [s.strip() for s in self.required_skills.split(";") if s.strip()]

    def set_required_skills_list(self, skills_list):
        self.required_skills = ";".join(skills_list)

    @property
    def seats_available(self):
        return max(self.capacity - self.seats_filled, 0)

    @property
    def is_full(self):
        return self.seats_filled >= self.capacity

    # ---------- Serialization ----------
    def to_dict(self):
        return {
            "id": self.id,
            "internship_id": self.internship_id,
            "title": self.title,
            "company": self.company,
            "sector": self.sector,
            "location": self.location,
            "required_skills": self.get_required_skills_list(),
            "min_cgpa": self.min_cgpa,
            "capacity": self.capacity,
            "seats_filled": self.seats_filled,
            "seats_available": self.seats_available,
            "stipend_inr": self.stipend_inr,
            "duration_weeks": self.duration_weeks,
        }

    def __repr__(self):
        return f"<Internship {self.internship_id} - {self.title} @ {self.company}>"