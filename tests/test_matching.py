"""
tests/test_matching.py - Unit tests for ml/matching.py

Responsibility:
- Verify eligibility filtering excludes ineligible students/internships
- Verify TF-IDF + cosine similarity scores behave as expected on
  known sample inputs
- Verify the final weighted compatibility score formula computes
  correctly for hand-calculated test cases
"""
"""
tests/test_matching.py
Unit tests for ml/matching.py's scoring logic.

These tests use lightweight fake Student/Internship objects instead of
real database models — matching.py only needs a few attributes and
methods (get_skills_list(), cgpa, preferred_location, etc.), so we can
test the scoring logic in complete isolation, without needing a running
Flask app or a real database.db. This makes the tests fast and independent
of whatever data happens to be in your database at the time.

Run with:
    py -m pytest tests/test_matching.py -v

or, if you don't have pytest installed:
    py -m unittest tests/test_matching.py -v
"""

import sys
import os
import unittest

# Allow running this file directly from the tests/ folder by adding the
# project root to the import path.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from ml.matching import (
    is_eligible,
    skill_match_score,
    location_match_score,
    interest_match_score,
    experience_score,
    cgpa_margin_score,
    calculate_match_score,
    rank_internships_for_student,
    build_score_matrix,
)


class FakeStudent:
    """Mimics the Student model's interface, without touching the database."""

    def __init__(self, id, name, cgpa, skills, interests, preferred_location, experience_months):
        self.id = id
        self.name = name
        self.cgpa = cgpa
        self.skills = skills          # ';'-separated string, same as the real model
        self.interests = interests
        self.preferred_location = preferred_location
        self.experience_months = experience_months

    def get_skills_list(self):
        return [s.strip() for s in self.skills.split(';') if s.strip()]

    def get_interests_list(self):
        return [i.strip() for i in self.interests.split(';') if i.strip()]


class FakeInternship:
    """Mimics the Internship model's interface, without touching the database."""

    def __init__(self, internship_id, title, sector, location, required_skills, min_cgpa):
        self.internship_id = internship_id
        self.title = title
        self.sector = sector
        self.location = location
        self.required_skills = required_skills
        self.min_cgpa = min_cgpa

    def get_required_skills_list(self):
        return [s.strip() for s in self.required_skills.split(';') if s.strip()]


class TestEligibility(unittest.TestCase):

    def test_eligible_when_cgpa_meets_minimum(self):
        student = FakeStudent(1, "Aditi", 8.0, "Python", "", "Remote", 0)
        internship = FakeInternship("INT001", "Dev Intern", "Software Development", "Remote", "Python", 7.0)
        self.assertTrue(is_eligible(student, internship))

    def test_eligible_when_cgpa_exactly_matches_minimum(self):
        student = FakeStudent(1, "Aditi", 7.0, "Python", "", "Remote", 0)
        internship = FakeInternship("INT001", "Dev Intern", "Software Development", "Remote", "Python", 7.0)
        self.assertTrue(is_eligible(student, internship))

    def test_not_eligible_when_cgpa_below_minimum(self):
        student = FakeStudent(1, "Rahul", 6.0, "Python", "", "Remote", 0)
        internship = FakeInternship("INT001", "Dev Intern", "Software Development", "Remote", "Python", 7.0)
        self.assertFalse(is_eligible(student, internship))

    def test_not_eligible_when_cgpa_missing(self):
        student = FakeStudent(1, "Rahul", None, "Python", "", "Remote", 0)
        internship = FakeInternship("INT001", "Dev Intern", "Software Development", "Remote", "Python", 7.0)
        self.assertFalse(is_eligible(student, internship))


class TestSkillMatching(unittest.TestCase):

    def test_full_skill_overlap_scores_one(self):
        score = skill_match_score(["Python", "SQL"], ["Python", "SQL"])
        self.assertEqual(score, 1.0)

    def test_partial_skill_overlap(self):
        # student has 1 of the 2 required skills
        score = skill_match_score(["Python"], ["Python", "SQL"])
        self.assertEqual(score, 0.5)

    def test_no_skill_overlap_scores_zero(self):
        score = skill_match_score(["Java"], ["Python", "SQL"])
        self.assertEqual(score, 0.0)

    def test_case_insensitive_matching(self):
        score = skill_match_score(["python"], ["Python"])
        self.assertEqual(score, 1.0)

    def test_no_required_skills_scores_full(self):
        # if an internship requires nothing specific, nobody should be penalized
        score = skill_match_score(["Python"], [])
        self.assertEqual(score, 1.0)

    def test_extra_student_skills_dont_hurt_score(self):
        # student has MORE skills than required — should still score 1.0,
        # not be penalized for having extra unrelated skills
        score = skill_match_score(["Python", "SQL", "Excel", "AutoCAD"], ["Python", "SQL"])
        self.assertEqual(score, 1.0)


class TestLocationMatching(unittest.TestCase):

    def test_exact_location_match(self):
        self.assertEqual(location_match_score("Bangalore", "Bangalore"), 1.0)

    def test_case_insensitive_location_match(self):
        self.assertEqual(location_match_score("bangalore", "Bangalore"), 1.0)

    def test_remote_gets_partial_credit(self):
        self.assertEqual(location_match_score("Bangalore", "Remote"), 0.3)
        self.assertEqual(location_match_score("Remote", "Bangalore"), 0.3)

    def test_location_mismatch_scores_zero(self):
        self.assertEqual(location_match_score("Bangalore", "Chennai"), 0.0)

    def test_missing_location_scores_zero(self):
        self.assertEqual(location_match_score(None, "Bangalore"), 0.0)
        self.assertEqual(location_match_score("Bangalore", None), 0.0)


class TestInterestMatching(unittest.TestCase):

    def test_matching_interest_scores_one(self):
        score = interest_match_score(["Data Science"], "Data Science")
        self.assertEqual(score, 1.0)

    def test_substring_interest_match(self):
        # "AI/ML" as an interest should loosely match a "Machine Learning" sector
        score = interest_match_score(["AI/ML"], "AI/ML Research")
        self.assertEqual(score, 1.0)

    def test_no_matching_interest_scores_zero(self):
        score = interest_match_score(["Finance"], "Mechanical Design")
        self.assertEqual(score, 0.0)

    def test_empty_interests_scores_zero(self):
        score = interest_match_score([], "Data Science")
        self.assertEqual(score, 0.0)


class TestExperienceAndCgpaMargin(unittest.TestCase):

    def test_experience_score_scales_up_to_cap(self):
        self.assertEqual(experience_score(0), 0.0)
        self.assertEqual(experience_score(6), 0.5)
        self.assertEqual(experience_score(12), 1.0)
        self.assertEqual(experience_score(24), 1.0)  # capped, not double-counted

    def test_cgpa_margin_zero_at_minimum(self):
        self.assertEqual(cgpa_margin_score(7.0, 7.0), 0.0)

    def test_cgpa_margin_scales_with_distance_above_minimum(self):
        self.assertEqual(cgpa_margin_score(8.0, 7.0), 0.5)   # 1.0 margin / 2.0 cap
        self.assertEqual(cgpa_margin_score(9.0, 7.0), 1.0)   # 2.0+ margin — capped at 1.0

    def test_cgpa_margin_missing_values_scores_zero(self):
        self.assertEqual(cgpa_margin_score(None, 7.0), 0.0)


class TestCalculateMatchScore(unittest.TestCase):

    def test_ineligible_student_scores_zero(self):
        student = FakeStudent(1, "Rahul", 5.0, "Python", "", "Remote", 0)
        internship = FakeInternship("INT001", "Dev Intern", "Software Development", "Remote", "Python", 7.0)
        result = calculate_match_score(student, internship)
        self.assertFalse(result["eligible"])
        self.assertEqual(result["score"], 0.0)

    def test_perfect_match_scores_high(self):
        student = FakeStudent(
            1, "Aditi", 9.0,
            "Python;SQL;Machine Learning",
            "Data Science",
            "Bangalore",
            12
        )
        internship = FakeInternship(
            "INT001", "Data Science Intern", "Data Science", "Bangalore",
            "Python;SQL", 7.0
        )
        result = calculate_match_score(student, internship)
        self.assertTrue(result["eligible"])
        # Should score very high: full skills, exact location, matching interest,
        # good experience, and comfortably above minimum CGPA.
        self.assertGreater(result["score"], 90)

    def test_weak_match_scores_low_but_eligible(self):
        student = FakeStudent(
            1, "Rahul", 7.0,   # exactly at minimum — no CGPA margin bonus
            "Excel",           # no overlap with required skills
            "Finance",         # unrelated interest
            "Chennai",         # different location
            0                  # no experience
        )
        internship = FakeInternship(
            "INT001", "Dev Intern", "Software Development", "Bangalore",
            "Python;SQL", 7.0
        )
        result = calculate_match_score(student, internship)
        self.assertTrue(result["eligible"])  # still eligible, just a poor fit
        self.assertLess(result["score"], 20)

    def test_breakdown_sums_to_total_score(self):
        student = FakeStudent(1, "Aditi", 8.0, "Python", "AI", "Bangalore", 6)
        internship = FakeInternship("INT001", "Dev Intern", "AI Research", "Bangalore", "Python", 7.0)
        result = calculate_match_score(student, internship)
        total_from_breakdown = round(sum(result["breakdown"].values()), 2)
        self.assertEqual(total_from_breakdown, result["score"])


class TestRankingAndMatrix(unittest.TestCase):

    def setUp(self):
        self.student = FakeStudent(1, "Aditi", 8.5, "Python;SQL", "Data Science", "Bangalore", 6)
        self.strong_match = FakeInternship(
            "INT001", "Data Science Intern", "Data Science", "Bangalore", "Python;SQL", 7.0
        )
        self.weak_match = FakeInternship(
            "INT002", "Mechanical Intern", "Mechanical Design", "Chennai", "AutoCAD", 7.0
        )
        self.ineligible = FakeInternship(
            "INT003", "Finance Intern", "Finance", "Bangalore", "Excel", 9.5  # student's 8.5 < 9.5
        )

    def test_ranking_puts_best_match_first(self):
        ranked = rank_internships_for_student(
            self.student, [self.weak_match, self.strong_match, self.ineligible]
        )
        # ineligible internship should be excluded entirely
        internship_ids = [pair[0].internship_id for pair in ranked]
        self.assertNotIn("INT003", internship_ids)
        # strong match should rank above weak match
        self.assertEqual(ranked[0][0].internship_id, "INT001")

    def test_top_n_limits_results(self):
        ranked = rank_internships_for_student(
            self.student, [self.weak_match, self.strong_match], top_n=1
        )
        self.assertEqual(len(ranked), 1)

    def test_build_score_matrix_structure(self):
        matrix = build_score_matrix([self.student], [self.strong_match, self.weak_match])
        self.assertIn(self.student.id, matrix)
        self.assertIsInstance(matrix[self.student.id], list)


if __name__ == '__main__':
    unittest.main()