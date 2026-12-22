"""
ml/allocation.py
Takes match scores from matching.py and actually assigns students to
internships, respecting each internship's limited capacity.

Algorithm: greedy by score, highest first.
  1. Compute a score for every (eligible) student-internship pair.
  2. Sort ALL pairs across the entire pool by score, descending.
  3. Walk down the sorted list: assign a student to an internship if
     BOTH the student hasn't been allocated yet AND the internship
     still has an open seat.
  4. Skip pairs where either side is already "used up".

This is a simple, explainable, greedy assignment — not a globally optimal
matching (that would need something like the Hungarian algorithm or
Gale-Shapley), but it's a solid, defensible approach for a project like
this: every assignment made is the best available score at the time it
was locked in.
"""

from database.db import db
from models.student import Student
from models.internship import Internship
from ml.matching import build_score_matrix
import json

# A student's best available match must score at least this well (out of 100)
# to actually be allocated. Without this, a student can get "matched" to a
# completely irrelevant internship just because they're CGPA-eligible and it
# happened to score marginally higher than their other equally-bad options —
# e.g. a Mechanical Engineering student getting placed into a Data Science
# role purely on a small CGPA-margin bonus, with zero actual skill overlap.
# Being left unallocated is a more honest outcome than a nonsense match.
MINIMUM_SCORE_THRESHOLD = 30


def get_eligible_students():
    """
    Only students with a complete profile can be allocated — matching.py
    can't score someone with no branch/cgpa/skills/preferred_location.
    """
    return Student.query.filter(
        Student.role == 'student',
        Student.branch.isnot(None),
        Student.cgpa.isnot(None),
        Student.preferred_location.isnot(None),
        Student.skills != '',
    ).all()


def get_open_internships():
    """Only internships with at least one open seat are worth considering."""
    return [i for i in Internship.query.all() if not i.is_full]


def run_allocation(students=None, internships=None, dry_run=False):
    """
    Runs the full allocation process.

    Args:
        students: optional list of Student objects. Defaults to all
                  students with complete profiles.
        internships: optional list of Internship objects. Defaults to
                     all internships with open seats.
        dry_run: if True, computes assignments but does NOT write to the
                 database. Useful for testing/previewing before committing.

    Returns:
        A list of result dicts, one per assignment made:
        [
            {
                "student_id": "STU001",
                "student_name": "...",
                "internship_id": "INT007",
                "internship_title": "...",
                "score": 82.5,
            },
            ...
        ]
    """
    if students is None:
        students = get_eligible_students()
    if internships is None:
        internships = get_open_internships()

    if not students or not internships:
        return []

    score_matrix = build_score_matrix(students, internships)

    # Flatten into a single list of (score, student, internship, match_result)
    # so we can sort ALL pairs together, not just within each student's list.
    all_pairs = []
    for student in students:
        for internship, match_result in score_matrix.get(student.id, []):
            all_pairs.append((match_result["score"], student, internship, match_result))

    # Highest score first — greedy assignment locks in the best pairings first.
    all_pairs.sort(key=lambda pair: pair[0], reverse=True)

    allocated_student_ids = set()
    seats_remaining = {internship.id: internship.seats_available for internship in internships}

    results = []

    for score, student, internship, match_result in all_pairs:
        if student.id in allocated_student_ids:
            continue  # this student already got a better match earlier in the list
        if seats_remaining.get(internship.id, 0) <= 0:
            continue  # this internship is already full
        if score < MINIMUM_SCORE_THRESHOLD:
            continue  # too poor a fit to count as a real match — leave unallocated instead

        # Lock in this assignment
        allocated_student_ids.add(student.id)
        seats_remaining[internship.id] -= 1

        if not dry_run:
            student.is_allocated = True
            student.allocated_internship_id = internship.internship_id
            student.match_score = score
            student.match_breakdown = json.dumps(match_result["breakdown"])
            internship.seats_filled += 1

        results.append({
            "student_id": student.student_id,
            "student_name": student.name,
            "internship_id": internship.internship_id,
            "internship_title": internship.title,
            "company": internship.company,
            "score": score,
        })

    if not dry_run:
        db.session.commit()

    return results


def reset_allocation():
    """
    Clears all previous allocation results — useful if you want to re-run
    allocation from scratch (e.g. after more students complete their profile,
    or after adjusting matching.py's weights).
    """
    students = Student.query.filter_by(is_allocated=True).all()
    for student in students:
        student.is_allocated = False
        student.allocated_internship_id = None
        student.match_score = None
        student.match_breakdown = None

    internships = Internship.query.all()
    for internship in internships:
        internship.seats_filled = 0

    db.session.commit()