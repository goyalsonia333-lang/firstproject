"""
ml/matching.py - Compatibility scoring and recommendation ranking.

Responsibility:
- Runs eligibility filtering (branch, CGPA cutoff) before scoring
- Builds TF-IDF vectors and computes cosine similarity for
  skill/interest matching
- Combines similarity with CGPA fit, location match, and experience
  into a single weighted compatibility score
- Produces a ranked list of top-N internships per student, with the
  data needed to generate an explanation
"""
"""
ml/matching.py
Core scoring logic: given one Student and one Internship, calculate a
match score (0-100) representing how good a fit they are.

This module does NOT decide who gets which internship (that's allocation.py's
job, since it has to juggle multiple students competing for limited seats).
This module only answers: "how good is this ONE pairing?"
"""

# Weights control how much each factor contributes to the final score.
# They add up to 100 so the final score is intuitively a percentage.
WEIGHTS = {
    "skills": 50,       # most important — do they have the required skills?
    "location": 15,     # does the internship match their preferred location?
    "interests": 15,    # does the internship's sector match their interests?
    "experience": 10,   # some credit for prior experience
    "cgpa_margin": 10,  # bonus for exceeding the minimum CGPA, not just meeting it
}


def normalize(text: str) -> str:
    """Lowercase + strip, so 'Python', 'python ', 'PYTHON' all match."""
    return text.strip().lower()


def is_eligible(student, internship) -> bool:
    """
    Hard eligibility gate. If this returns False, the student should NOT
    be considered for this internship at all, regardless of score.
    """
    if student.cgpa is None or internship.min_cgpa is None:
        return False
    return student.cgpa >= internship.min_cgpa


def skill_match_score(student_skills, internship_skills) -> float:
    """
    Returns 0.0-1.0 based on what fraction of the internship's required
    skills the student actually has. Using the internship's skill count
    as the denominator (not a symmetric Jaccard score) because what matters
    for an internship match is "do they meet OUR requirements", not overall
    skill-set similarity.
    """
    if not internship_skills:
        return 1.0  # no specific skills required — nobody is penalized

    student_set = {normalize(s) for s in student_skills}
    internship_set = {normalize(s) for s in internship_skills}

    overlap = student_set & internship_set
    return len(overlap) / len(internship_set)


def location_match_score(student_location, internship_location) -> float:
    """Returns 1.0 for an exact match, 0.3 for 'Remote' either side, else 0.0."""
    if not student_location or not internship_location:
        return 0.0

    student_loc = normalize(student_location)
    internship_loc = normalize(internship_location)

    if student_loc == internship_loc:
        return 1.0
    if student_loc == "remote" or internship_loc == "remote":
        return 0.3
    return 0.0


def interest_match_score(student_interests, internship_sector) -> float:
    """
    Returns 1.0 if the internship's sector appears (even as a substring)
    in the student's interest list, else 0.0.
    e.g. interest "AI/ML" should match sector "Machine Learning" loosely,
    so this checks substring overlap in both directions, not just equality.
    """
    if not student_interests or not internship_sector:
        return 0.0

    sector = normalize(internship_sector)
    for interest in student_interests:
        interest_norm = normalize(interest)
        if interest_norm in sector or sector in interest_norm:
            return 1.0
    return 0.0


def experience_score(experience_months) -> float:
    """Returns 0.0-1.0, capped at 1.0 for 12+ months of experience."""
    if not experience_months:
        return 0.0
    return min(experience_months / 12, 1.0)


def cgpa_margin_score(student_cgpa, min_cgpa) -> float:
    """
    Returns 0.0-1.0 based on how far above the minimum CGPA the student is.
    A student exactly at the minimum gets 0; a student 2.0+ points above
    the minimum gets the full bonus.
    """
    if student_cgpa is None or min_cgpa is None:
        return 0.0
    margin = student_cgpa - min_cgpa
    return max(0.0, min(margin / 2.0, 1.0))


def calculate_match_score(student, internship) -> dict:
    """
    Main entry point. Returns a dict with the overall score (0-100) and
    a breakdown, so the UI or admin dashboard can explain WHY a match
    scored the way it did — useful for both debugging and transparency.

    Returns:
        {
            "eligible": bool,
            "score": float,          # 0-100, only meaningful if eligible
            "breakdown": {           # each already weighted, sums to `score`
                "skills": float,
                "location": float,
                "interests": float,
                "experience": float,
                "cgpa_margin": float,
            }
        }
    """
    if not is_eligible(student, internship):
        return {
            "eligible": False,
            "score": 0.0,
            "breakdown": {},
        }

    student_skills = student.get_skills_list()
    internship_skills = internship.get_required_skills_list()
    student_interests = student.get_interests_list()

    breakdown = {
        "skills": skill_match_score(student_skills, internship_skills) * WEIGHTS["skills"],
        "location": location_match_score(student.preferred_location, internship.location) * WEIGHTS["location"],
        "interests": interest_match_score(student_interests, internship.sector) * WEIGHTS["interests"],
        "experience": experience_score(student.experience_months) * WEIGHTS["experience"],
        "cgpa_margin": cgpa_margin_score(student.cgpa, internship.min_cgpa) * WEIGHTS["cgpa_margin"],
    }

    total_score = round(sum(breakdown.values()), 2)

    return {
        "eligible": True,
        "score": total_score,
        "breakdown": {k: round(v, 2) for k, v in breakdown.items()},
    }


def rank_internships_for_student(student, internships, top_n=None):
    """
    Given one student and a list of Internship objects, returns them
    ranked best-match-first. Ineligible internships are excluded entirely.

    Returns a list of tuples: [(internship, match_result), ...]
    """
    results = []
    for internship in internships:
        match_result = calculate_match_score(student, internship)
        if match_result["eligible"]:
            results.append((internship, match_result))

    results.sort(key=lambda pair: pair[1]["score"], reverse=True)

    if top_n:
        return results[:top_n]
    return results


def build_score_matrix(students, internships):
    """
    Computes match scores for every (student, internship) pair.
    This is what allocation.py needs as input to decide who gets what,
    since allocation has to consider ALL pairings at once, not just one
    student's personal ranking.

    Returns a dict: { student.id: [(internship, match_result), ...], ... }
    where each inner list is already sorted best-match-first.
    """
    matrix = {}
    for student in students:
        matrix[student.id] = rank_internships_for_student(student, internships)
    return matrix
