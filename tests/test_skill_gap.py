"""Unit tests for rule-based skill gap scoring."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from services.skill_gap import compute_skill_gap


def test_full_match_returns_100():
    student = [{"name": "Python", "proficiency": "advanced"}, {"name": "SQL", "proficiency": "intermediate"}]
    career = [
        {"skill_id": 1, "name": "Python", "category": "programming", "required_level": "intermediate", "importance": "core", "weight": 3},
        {"skill_id": 2, "name": "SQL", "category": "data", "required_level": "intermediate", "importance": "core", "weight": 3},
    ]
    res = compute_skill_gap(student, career)
    assert res["coverage_score"] == 100.0 and res["core_matched"] == 2 and res["missing"] == []


def test_partial_match_flags_gap_and_missing():
    student = [{"name": "SQL", "proficiency": "beginner"}]
    career = [
        {"skill_id": 1, "name": "SQL", "category": "data", "required_level": "intermediate", "importance": "core", "weight": 3},
        {"skill_id": 2, "name": "Power BI", "category": "data", "required_level": "intermediate", "importance": "recommended", "weight": 2},
        {"skill_id": 3, "name": "Python", "category": "programming", "required_level": "intermediate", "importance": "core", "weight": 3},
    ]
    res = compute_skill_gap(student, career)
    assert res["coverage_score"] == 30.0
    assert res["missing"][0]["name"] == "Python"


def test_empty_student_skills_returns_zero():
    career = [{"skill_id": 1, "name": "HTML", "category": "web", "required_level": "intermediate", "importance": "core", "weight": 3}]
    assert compute_skill_gap([], career)["coverage_score"] == 0.0
