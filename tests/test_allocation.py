"""
tests/test_allocation.py
Unit tests for ml/allocation.py's greedy assignment algorithm.

Like test_matching.py, these use lightweight fake Student/Internship
objects instead of the real database — allocation.py's run_allocation()
accepts explicit `students` and `internships` lists as parameters
specifically to make this kind of isolated testing possible, without
needing a running Flask app or a populated database.db.

Run with:
    py -m unittest tests.test_allocation -v
"""

import sys
import os
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from ml.allocation import run_allocation


class FakeStudent:
    """Mimics the Student model's interface without touching the database."""

    def __init__(self, id, student_id, name, cgpa, skills, interests, preferred_location, experience_months=0):
        self.id = id
        self.student_id = student_id
        self.name = name
        self.cgpa = cgpa
        self.skills = skills
        self.interests = interests
        self.preferred_location = preferred_location
        self.experience_months = experience_months

        # These get set by run_allocation() when NOT in dry_run mode —
        # tracked here so tests can assert on them afterward.
        self.is_allocated = False
        self.allocated_internship_id = None

    def get_skills_list(self):
        return [s.strip() for s in self.skills.split(';') if s.strip()]

    def get_interests_list(self):
        return [i.strip() for i in self.interests.split(';') if i.strip()]


class FakeInternship:
    """Mimics the Internship model's interface without touching the database."""

    def __init__(self, id, internship_id, title, company, sector, location, required_skills, min_cgpa, capacity):
        self.id = id
        self.internship_id = internship_id
        self.title = title
        self.company = company
        self.sector = sector
        self.location = location
        self.required_skills = required_skills
        self.min_cgpa = min_cgpa
        self.capacity = capacity
        self.seats_filled = 0

    def get_required_skills_list(self):
        return [s.strip() for s in self.required_skills.split(';') if s.strip()]

    @property
    def seats_available(self):
        return max(self.capacity - self.seats_filled, 0)

    @property
    def is_full(self):
        return self.seats_filled >= self.capacity


class TestBasicAllocation(unittest.TestCase):

    def test_dry_run_does_not_mutate_objects(self):
        """dry_run=True should compute results WITHOUT changing is_allocated etc."""
        student = FakeStudent(1, "STU001", "Aditi", 8.0, "Python", "", "Bangalore")
        internship = FakeInternship(1, "INT001", "Dev Intern", "TCS", "Software Development",
                                     "Bangalore", "Python", 7.0, capacity=1)

        results = run_allocation([student], [internship], dry_run=True)

        self.assertEqual(len(results), 1)
        # dry_run should NOT have actually changed the fake objects
        self.assertFalse(student.is_allocated)
        self.assertIsNone(student.allocated_internship_id)
        self.assertEqual(internship.seats_filled, 0)

    def test_real_run_mutates_student_and_internship(self):
        """Without dry_run, the actual objects should be updated."""
        student = FakeStudent(1, "STU001", "Aditi", 8.0, "Python", "", "Bangalore")
        internship = FakeInternship(1, "INT001", "Dev Intern", "TCS", "Software Development",
                                     "Bangalore", "Python", 7.0, capacity=1)

        # Bypass the actual db.session.commit() call inside run_allocation
        # by monkeypatching db — see note in setUp-free approach below.
        results = _run_allocation_without_db_commit([student], [internship])

        self.assertEqual(len(results), 1)
        self.assertTrue(student.is_allocated)
        self.assertEqual(student.allocated_internship_id, "INT001")
        self.assertEqual(internship.seats_filled, 1)

    def test_ineligible_student_never_gets_allocated(self):
        student = FakeStudent(1, "STU001", "Rahul", 5.0, "Python", "", "Bangalore")  # low CGPA
        internship = FakeInternship(1, "INT001", "Dev Intern", "TCS", "Software Development",
                                     "Bangalore", "Python", 7.0, capacity=1)

        results = run_allocation([student], [internship], dry_run=True)
        self.assertEqual(len(results), 0)


class TestCapacityLimits(unittest.TestCase):

    def test_internship_does_not_exceed_capacity(self):
        """3 equally good students competing for 2 seats — only 2 should be allocated."""
        students = [
            FakeStudent(1, "STU001", "Aditi", 8.0, "Python", "", "Bangalore"),
            FakeStudent(2, "STU002", "Rahul", 8.0, "Python", "", "Bangalore"),
            FakeStudent(3, "STU003", "Meera", 8.0, "Python", "", "Bangalore"),
        ]
        internship = FakeInternship(1, "INT001", "Dev Intern", "TCS", "Software Development",
                                     "Bangalore", "Python", 7.0, capacity=2)

        results = _run_allocation_without_db_commit(students, [internship])

        self.assertEqual(len(results), 2)
        allocated_count = sum(1 for s in students if s.is_allocated)
        self.assertEqual(allocated_count, 2)
        self.assertEqual(internship.seats_filled, 2)

    def test_best_scoring_students_win_when_seats_are_limited(self):
        """
        With only 1 seat, the student with the better overall match
        (more skills, better location fit) should be the one who gets it,
        not whichever happens to be processed first.
        """
        strong_student = FakeStudent(1, "STU001", "Aditi", 9.0, "Python;SQL", "Data Science", "Bangalore", 12)
        weak_student = FakeStudent(2, "STU002", "Rahul", 7.0, "Python", "", "Chennai", 0)

        internship = FakeInternship(1, "INT001", "Data Science Intern", "TCS", "Data Science",
                                     "Bangalore", "Python;SQL", 7.0, capacity=1)

        # Pass weak_student FIRST in the list to make sure ordering in the
        # input list isn't what determines the winner — the score should.
        results = _run_allocation_without_db_commit([weak_student, strong_student], [internship])

        self.assertEqual(len(results), 1)
        self.assertTrue(strong_student.is_allocated)
        self.assertFalse(weak_student.is_allocated)


class TestMultipleInternships(unittest.TestCase):

    def test_each_student_gets_at_most_one_internship(self):
        """A student shouldn't be double-counted across multiple good matches."""
        student = FakeStudent(1, "STU001", "Aditi", 9.0, "Python;SQL", "Data Science", "Bangalore", 12)

        internship_a = FakeInternship(1, "INT001", "Data Science Intern A", "TCS", "Data Science",
                                       "Bangalore", "Python;SQL", 7.0, capacity=1)
        internship_b = FakeInternship(2, "INT002", "Data Science Intern B", "Infosys", "Data Science",
                                       "Bangalore", "Python;SQL", 7.0, capacity=1)

        results = _run_allocation_without_db_commit([student], [internship_a, internship_b])

        self.assertEqual(len(results), 1)  # only ONE assignment, not two
        self.assertTrue(student.is_allocated)

    def test_students_spread_across_different_internships(self):
        """Two students with different skill sets should land on different internships."""
        dev_student = FakeStudent(1, "STU001", "Aditi", 8.0, "Python;SQL", "Software Development", "Bangalore")
        design_student = FakeStudent(2, "STU002", "Rahul", 8.0, "AutoCAD", "Mechanical Design", "Chennai")

        dev_internship = FakeInternship(1, "INT001", "Dev Intern", "TCS", "Software Development",
                                         "Bangalore", "Python;SQL", 7.0, capacity=1)
        design_internship = FakeInternship(2, "INT002", "Mechanical Intern", "L&T", "Mechanical Design",
                                            "Chennai", "AutoCAD", 7.0, capacity=1)

        results = _run_allocation_without_db_commit(
            [dev_student, design_student], [dev_internship, design_internship]
        )

        self.assertEqual(len(results), 2)
        self.assertEqual(dev_student.allocated_internship_id, "INT001")
        self.assertEqual(design_student.allocated_internship_id, "INT002")


class TestEmptyInputs(unittest.TestCase):

    def test_no_students_returns_empty_list(self):
        internship = FakeInternship(1, "INT001", "Dev Intern", "TCS", "Software Development",
                                     "Bangalore", "Python", 7.0, capacity=1)
        results = run_allocation([], [internship], dry_run=True)
        self.assertEqual(results, [])

    def test_no_internships_returns_empty_list(self):
        student = FakeStudent(1, "STU001", "Aditi", 8.0, "Python", "", "Bangalore")
        results = run_allocation([student], [], dry_run=True)
        self.assertEqual(results, [])


# ---------------------------------------------------------------------------
# run_allocation() calls db.session.commit() internally when dry_run=False.
# Since these tests use fake objects with no real database behind them,
# we patch db.session.commit to a no-op for the handful of tests that need
# to verify real (non-dry-run) mutation behavior.
# ---------------------------------------------------------------------------
def _run_allocation_without_db_commit(students, internships):
    from ml import allocation as allocation_module

    original_commit = allocation_module.db.session.commit
    allocation_module.db.session.commit = lambda: None
    try:
        return allocation_module.run_allocation(students, internships, dry_run=False)
    finally:
        allocation_module.db.session.commit = original_commit


class TestMinimumScoreThreshold(unittest.TestCase):

    def test_poor_fit_student_stays_unallocated_rather_than_forced_into_irrelevant_match(self):
        """
        Regression test for a real bug found in testing: a Mechanical
        Engineering student (AutoCAD/MATLAB skills) was getting matched to
        a Data Science internship purely because they were CGPA-eligible
        and it happened to score marginally higher than their other
        equally-irrelevant options. They should stay unallocated instead.
        """
        mechanical_student = FakeStudent(
            1, "STU001", "Rahul", 7.2, "AutoCAD;MATLAB", "Mechanical Design", "Chennai", 0
        )
        # An internship with ZERO real overlap with this student's actual
        # skills/interests/location — only technically CGPA-eligible.
        data_science_internship = FakeInternship(
            1, "INT001", "Data Science Intern", "Wipro", "Data Science",
            "Bangalore", "Python;SQL;Machine Learning", 7.0, capacity=5
        )

        results = _run_allocation_without_db_commit(
            [mechanical_student], [data_science_internship]
        )

        self.assertEqual(len(results), 0)
        self.assertFalse(mechanical_student.is_allocated)
        self.assertIsNone(mechanical_student.allocated_internship_id)

    def test_genuinely_good_match_still_gets_allocated(self):
        """Make sure the threshold doesn't accidentally block real matches."""
        mechanical_student = FakeStudent(
            1, "STU001", "Rahul", 7.2, "AutoCAD;MATLAB", "Mechanical Design", "Chennai", 0
        )
        mechanical_internship = FakeInternship(
            1, "INT001", "Mechanical Design Intern", "L&T", "Mechanical Design",
            "Chennai", "AutoCAD;MATLAB", 7.0, capacity=1
        )

        results = _run_allocation_without_db_commit(
            [mechanical_student], [mechanical_internship]
        )

        self.assertEqual(len(results), 1)
        self.assertTrue(mechanical_student.is_allocated)


if __name__ == '__main__':
    unittest.main()