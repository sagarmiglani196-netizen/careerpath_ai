"""Prepare and clean the training dataset for CareerPath AI's ML models."""

from pathlib import Path
import random
import sys
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ml.catalog import CAREERS, SKILLS

DATA_DIR = ROOT / "ml" / "data"
RAW_PATH = DATA_DIR / "raw_career_dataset.csv"
CLEAN_PATH = DATA_DIR / "cleaned_career_dataset.csv"

EXPERIENCE_LEVELS = ["fresher", "internship", "junior"]
DEGREES = [
    "BCA", "MCA", "B.Tech CS", "B.Sc CS",
    "B.Tech ME", "B.Tech CE", "B.Tech EE", "B.Tech ECE", "B.Tech Chemical",
    "B.Com", "BBA", "MBA",
    "B.Pharm", "B.Sc Biotech", "LLB", "B.Arch", "BA", "B.Ed",
]


def generate_dataset(samples_per_career: int = 180, seed: int = 42) -> pd.DataFrame:
    rng = random.Random(seed)
    all_skill_names = [s[0] for s in SKILLS]
    all_domains = sorted({c["domain"] for c in CAREERS})
    rows = []

    for career in CAREERS:
        core_skills = [s[0] for s in career["skills"] if s[2] == "core"]
        rec_skills = [s[0] for s in career["skills"] if s[2] == "recommended"]
        opt_skills = [s[0] for s in career["skills"] if s[2] == "optional"]
        career_skill_set = {s[0] for s in career["skills"]}
        unrelated_pool = [s for s in all_skill_names if s not in career_skill_set]
        kw_tokens = career["keywords"].split()

        for _ in range(samples_per_career):
            chosen = set()
            if core_skills:
                n_core = rng.randint(max(1, len(core_skills) - 2), len(core_skills))
                chosen.update(rng.sample(core_skills, n_core))
            if rec_skills:
                chosen.update(rng.sample(rec_skills, rng.randint(0, len(rec_skills))))
            if opt_skills and rng.random() < 0.55:
                chosen.update(rng.sample(opt_skills, rng.randint(1, len(opt_skills))))

            noise_count = rng.choices([0, 1, 2, 3], weights=[0.25, 0.35, 0.25, 0.15])[0]
            if noise_count > 0:
                chosen.update(rng.sample(unrelated_pool, noise_count))

            pref_domain = career["domain"] if rng.random() < 0.80 else rng.choice(all_domains)
            degree = rng.choice(DEGREES)
            exp = rng.choices(EXPERIENCE_LEVELS, weights=[0.60, 0.28, 0.12])[0]
            interests = " ".join(rng.sample(kw_tokens, min(len(kw_tokens), rng.randint(2, 4))))

            rows.append(
                {
                    "degree": degree,
                    "experience_level": exp,
                    "preferred_domain": pref_domain,
                    "interests": interests,
                    "skills": ", ".join(sorted(chosen)),
                    "career_role": career["title"],
                }
            )

    return pd.DataFrame(rows).sample(frac=1.0, random_state=seed).reset_index(drop=True)


def clean_dataset(df: pd.DataFrame) -> pd.DataFrame:
    cleaned = df.copy().dropna(subset=["skills", "career_role"])
    for col in ("skills", "preferred_domain", "interests", "career_role"):
        cleaned[col] = cleaned[col].fillna("").astype(str).str.strip()
    cleaned["experience_level"] = cleaned["experience_level"].fillna("fresher").astype(str).str.strip().str.lower()
    return cleaned[cleaned["skills"] != ""].reset_index(drop=True)


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    raw_df = generate_dataset(samples_per_career=160, seed=42)
    raw_df.to_csv(RAW_PATH, index=False)
    clean_df = clean_dataset(raw_df)
    clean_df.to_csv(CLEAN_PATH, index=False)
    print(f"Saved raw dataset:     {RAW_PATH} ({len(raw_df)} rows)")
    print(f"Saved cleaned dataset: {CLEAN_PATH} ({len(clean_df)} rows, {clean_df['career_role'].nunique()} careers)")


if __name__ == "__main__":
    main()
