"""Hybrid ML Career Recommendation Engine (Random Forest + TF-IDF + Skill Coverage)."""

import json
from pathlib import Path
import joblib
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from services.skill_gap import compute_skill_gap


class CareerRecommender:
    def __init__(self, artifacts_dir: str | Path):
        self.artifacts_dir = Path(artifacts_dir)
        self.rf_model = None
        self.label_encoder = None
        self.skill_columns = []
        self.domain_columns = []
        self.experience_columns = []
        self.tfidf_vectorizer = None
        self.career_tfidf_matrix = None
        self.career_titles = []
        self.metrics = {}
        self.is_loaded = False

    def load(self) -> bool:
        rf_path = self.artifacts_dir / "rf_model.pkl"
        meta_path = self.artifacts_dir / "feature_meta.json"
        if not rf_path.exists() or not meta_path.exists():
            self.is_loaded = False
            return False

        self.rf_model = joblib.load(rf_path)
        self.label_encoder = joblib.load(self.artifacts_dir / "label_encoder.pkl")
        self.tfidf_vectorizer = joblib.load(self.artifacts_dir / "tfidf_vectorizer.pkl")
        self.career_tfidf_matrix = joblib.load(self.artifacts_dir / "career_tfidf_matrix.pkl")

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        self.skill_columns = meta["skill_columns"]
        self.domain_columns = meta["domain_columns"]
        self.experience_columns = meta["experience_columns"]
        self.career_titles = meta["career_titles"]

        metrics_path = self.artifacts_dir / "metrics.json"
        if metrics_path.exists():
            self.metrics = json.loads(metrics_path.read_text(encoding="utf-8"))

        self.is_loaded = True
        return True

    def _build_feature_vector(self, skill_names: list[str], preferred_domain: str, experience_level: str):
        owned = {s.strip().lower() for s in skill_names}
        vec = [1.0 if col.lower() in owned else 0.0 for col in self.skill_columns]

        domain_val = (preferred_domain or "").strip().lower()
        for d in self.domain_columns:
            vec.append(1.0 if d.lower() == domain_val else 0.0)

        exp_val = (experience_level or "fresher").strip().lower()
        for e in self.experience_columns:
            vec.append(1.0 if e.lower() == exp_val else 0.0)

        return np.array([vec], dtype=np.float32)

    def recommend(
        self,
        student_profile: dict,
        student_skills: list[dict],
        careers: list[dict],
        career_skills_by_id: dict[int, list[dict]],
    ) -> list[dict]:
        if not self.is_loaded:
            self.load()

        skill_names = [s["name"] for s in student_skills]
        preferred_domain = (student_profile or {}).get("preferred_domain") or ""
        experience_level = (student_profile or {}).get("experience_level") or "fresher"
        interests = (student_profile or {}).get("interests") or ""

        rf_scores = {}
        tfidf_scores = {}

        if self.is_loaded:
            x_vec = self._build_feature_vector(skill_names, preferred_domain, experience_level)
            probs = self.rf_model.predict_proba(x_vec)[0]
            for idx, class_name in enumerate(self.label_encoder.classes_):
                rf_scores[class_name] = float(probs[idx]) * 100.0

            student_doc = " ".join(skill_names + [preferred_domain, interests])
            q_tfidf = self.tfidf_vectorizer.transform([student_doc])
            sims = cosine_similarity(q_tfidf, self.career_tfidf_matrix)[0]
            for title, sim_val in zip(self.career_titles, sims):
                tfidf_scores[title] = float(max(0.0, min(1.0, sim_val))) * 100.0

        results = []
        for career in careers:
            cid = career["id"]
            title = career["title"]
            req_skills = career_skills_by_id.get(cid, [])
            gap = compute_skill_gap(student_skills, req_skills)
            coverage = gap["coverage_score"]

            if self.is_loaded:
                ml_conf = round(rf_scores.get(title, 0.0), 2)
                sim_score = round(tfidf_scores.get(title, 0.0), 2)
                combined = round(0.45 * ml_conf + 0.35 * sim_score + 0.20 * coverage, 2)
            else:
                ml_conf = 0.0
                sim_score = 0.0
                combined = round(coverage, 2)

            results.append(
                {
                    "career_id": cid,
                    "title": title,
                    "category": career["category"],
                    "description": career["description"],
                    "avg_salary_lpa": career.get("avg_salary_lpa"),
                    "demand_level": career.get("demand_level", "medium"),
                    "ml_confidence": ml_conf,
                    "similarity_score": sim_score,
                    "skill_coverage": coverage,
                    "combined_score": combined,
                    "matched_skills": gap["matched"],
                    "missing_skills": gap["missing"],
                    "proficiency_gaps": gap["proficiency_gaps"],
                }
            )

        results.sort(key=lambda r: r["combined_score"], reverse=True)
        return results
