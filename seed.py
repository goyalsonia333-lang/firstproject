"""
seed.py
One-time script to load data/internships.csv into database.db.

Run this from your project root with:
    py seed.py

Safe to re-run: it skips any internship_id that's already in the database,
so running it twice won't create duplicates.
"""

import csv
import os

from app import app, db
from models.internship import Internship

CSV_PATH = os.path.join(os.path.dirname(__file__), 'data', 'internships.csv')


def seed_internships():
    if not os.path.exists(CSV_PATH):
        print(f"Could not find {CSV_PATH} — check the file exists at data/internships.csv")
        return

    added = 0
    skipped = 0

    with open(CSV_PATH, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            existing = Internship.query.filter_by(internship_id=row['internship_id']).first()
            if existing:
                skipped += 1
                continue

            internship = Internship(
                internship_id=row['internship_id'],
                title=row['title'],
                company=row['company'],
                sector=row['sector'],
                location=row['location'],
                required_skills=row['required_skills'],
                min_cgpa=float(row['min_cgpa']),
                capacity=int(row['capacity']),
                stipend_inr=int(row['stipend_inr']),
                duration_weeks=int(row['duration_weeks']),
            )
            db.session.add(internship)
            added += 1

    db.session.commit()
    print(f"Done. Added {added} new internship(s), skipped {skipped} already in the database.")


if __name__ == '__main__':
    with app.app_context():
        seed_internships()