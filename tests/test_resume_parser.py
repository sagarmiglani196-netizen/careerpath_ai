"""Unit tests for resume skill extraction and scoring rubric."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from services.resume_parser import analyze_resume_text, match_skills_in_text

SAMPLE_CATALOG = [
    {"id": 1, "name": "Python", "category": "programming"},
    {"id": 2, "name": "SQL", "category": "data"},
    {"id": 3, "name": "C++", "category": "programming"},
    {"id": 4, "name": "Node.js", "category": "web"},
    {"id": 5, "name": "Excel", "category": "data"},
    {"id": 6, "name": "Pandas", "category": "data"},
]


def test_matches_special_character_skills():
    found = {s["name"] for s in match_skills_in_text("Experience with C++, Node.js, Python, and SQL.", SAMPLE_CATALOG)}
    assert found == {"C++", "Node.js", "Python", "SQL"}


def test_does_not_false_match_substrings():
    assert "Excel" not in {s["name"] for s in match_skills_in_text("Excellent communication skills.", SAMPLE_CATALOG)}


def test_resume_analysis_scores_realistic_resume():
    resume = """
    Aarav Sharma | aarav@example.com | +91 9876543210 | github.com/aarav
    Education: BCA, CGPA 8.2
    Technical Skills: Python, SQL, Excel, Pandas, C++
    Projects: Built and deployed a Student Placement Analysis dashboard.
    Experience: Summer internship analyzing sales reports.
    """
    res = analyze_resume_text(resume, SAMPLE_CATALOG)
    assert res["score"] >= 60 and res["education_detected"] and len(res["matched_skills"]) == 5
