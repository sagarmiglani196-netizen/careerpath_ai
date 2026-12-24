"""Rule-based skill gap analysis and weighted readiness scoring."""

LEVEL_ORDER = {"beginner": 1, "intermediate": 2, "advanced": 3}
IMPORTANCE_WEIGHT = {"core": 3, "recommended": 2, "optional": 1}
IMPORTANCE_RANK = {"core": 0, "recommended": 1, "optional": 2}


def compute_skill_gap(student_skills: list[dict], career_skills: list[dict]) -> dict:
    student_map = {}
    for sk in student_skills:
        key = sk.get("name", "").strip().lower()
        if key:
            student_map[key] = sk

    matched = []
    missing = []
    proficiency_gaps = []

    total_weight = 0.0
    earned_weight = 0.0

    for req in career_skills:
        name = req["name"]
        key = name.strip().lower()
        importance = (req.get("importance") or "recommended").lower()
        required_level = (req.get("required_level") or "intermediate").lower()
        base_weight = float(req.get("weight") or IMPORTANCE_WEIGHT.get(importance, 2))
        total_weight += base_weight

        if key in student_map:
            current_level = (student_map[key].get("proficiency") or "beginner").lower()
            cur_rank = LEVEL_ORDER.get(current_level, 1)
            req_rank = LEVEL_ORDER.get(required_level, 2)

            if cur_rank >= req_rank:
                factor = 1.0
                meets_level = True
            elif req_rank - cur_rank == 1:
                factor = 0.8
                meets_level = False
            else:
                factor = 0.6
                meets_level = False

            earned_weight += base_weight * factor
            entry = {
                "skill_id": req.get("skill_id"),
                "name": name,
                "category": req.get("category", "tool"),
                "importance": importance,
                "required_level": required_level,
                "current_level": current_level,
                "meets_level": meets_level,
                "weight": base_weight,
            }
            matched.append(entry)
            if not meets_level:
                proficiency_gaps.append(entry)
        else:
            missing.append(
                {
                    "skill_id": req.get("skill_id"),
                    "name": name,
                    "category": req.get("category", "tool"),
                    "importance": importance,
                    "required_level": required_level,
                    "weight": base_weight,
                }
            )

    missing.sort(key=lambda item: (IMPORTANCE_RANK.get(item["importance"], 9), -item["weight"], item["name"]))
    matched.sort(key=lambda item: (IMPORTANCE_RANK.get(item["importance"], 9), item["name"]))

    coverage_pct = round((earned_weight / total_weight) * 100.0, 2) if total_weight > 0 else 0.0
    core_total = sum(1 for r in career_skills if (r.get("importance") or "").lower() == "core")
    core_matched = sum(1 for m in matched if m.get("importance") == "core")

    return {
        "coverage_score": coverage_pct,
        "core_matched": core_matched,
        "core_total": core_total,
        "matched": matched,
        "missing": missing,
        "proficiency_gaps": proficiency_gaps,
    }
