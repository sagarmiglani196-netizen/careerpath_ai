"""Resume parsing & transparent 100-point Resume Score service (PyMuPDF)."""

import re
from pathlib import Path

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None


EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{3,5}\)?[\s-]?)?\d{3,5}[\s-]?\d{4,5}")
LINK_RE = re.compile(r"(?:github\.com|linkedin\.com|portfolio)", re.IGNORECASE)

EDUCATION_KEYWORDS = [
    "bca", "bachelor of computer applications", "mca", "b.tech", "btech",
    "b.sc", "bsc", "m.sc", "msc", "m.tech", "mtech",
    "b.com", "bcom", "m.com", "bba", "mba", "b.pharm", "bpharm", "m.pharm",
    "b.arch", "llb", "llm", "ba ", "b.a.", "ma ", "b.ed", "diploma",
    "computer science", "information technology", "mechanical", "civil",
    "electrical", "electronics", "chemical", "biotechnology", "pharmacy",
    "commerce", "accounting", "finance", "marketing", "architecture", "law",
    "education", "university", "college", "cgpa", "percentage", "graduation",
]

EXPERIENCE_KEYWORDS = [
    "project", "projects", "internship", "intern", "experience",
    "developed", "built", "implemented", "deployed", "achievement",
    "certification", "hackathon", "workshop",
]

SECTION_HEADINGS = [
    "summary", "objective", "education", "skills", "technical skills",
    "core skills", "key skills", "projects", "experience", "certifications",
    "achievements", "training", "publications",
]


def is_valid_pdf_file(file_path: str | Path) -> bool:
    try:
        with open(file_path, "rb") as fh:
            return fh.read(5) == b"%PDF-"
    except OSError:
        return False


def extract_text_from_pdf(file_path: str | Path) -> str:
    if fitz is None:
        raise RuntimeError("PyMuPDF (fitz) is not installed. Run: pip install PyMuPDF")
    text_chunks = []
    with fitz.open(str(file_path)) as doc:
        for page in doc:
            text_chunks.append(page.get_text("text"))
    return "\n".join(text_chunks).strip()


def _skill_pattern(skill_name: str) -> re.Pattern:
    escaped = re.escape(skill_name.strip())
    return re.compile(rf"(?<![A-Za-z0-9]){escaped}(?![A-Za-z0-9])", re.IGNORECASE)


def match_skills_in_text(text: str, skill_catalog: list[dict]) -> list[dict]:
    matched = []
    seen_ids = set()
    normalized = text or ""

    for skill in skill_catalog:
        name = skill.get("name", "")
        if not name:
            continue
        if _skill_pattern(name).search(normalized):
            sid = skill.get("id")
            if sid not in seen_ids:
                seen_ids.add(sid)
                matched.append({"id": sid, "name": name, "category": skill.get("category", "tool")})
    return matched


def analyze_resume_text(text: str, skill_catalog: list[dict]) -> dict:
    clean_text = (text or "").strip()
    lower_text = clean_text.lower()
    word_count = len(clean_text.split())

    emails = EMAIL_RE.findall(clean_text)
    phones = PHONE_RE.findall(clean_text)
    has_link = bool(LINK_RE.search(clean_text))
    contact_pts = (6 if emails else 0) + (6 if phones else 0) + (3 if has_link else 0)

    edu_hits = [kw for kw in EDUCATION_KEYWORDS if kw in lower_text]
    edu_pts = 15 if len(edu_hits) >= 3 else (9 if edu_hits else 0)

    matched_skills = match_skills_in_text(clean_text, skill_catalog)
    skills_pts = min(35, round(len(matched_skills) * 3.5))

    exp_hits = [kw for kw in EXPERIENCE_KEYWORDS if kw in lower_text]
    exp_pts = 20 if len(exp_hits) >= 4 else (13 if len(exp_hits) >= 2 else (7 if len(exp_hits) == 1 else 0))

    heading_hits = [h for h in SECTION_HEADINGS if h in lower_text]
    length_pts = 8 if 120 <= word_count <= 950 else (4 if word_count >= 50 else 0)
    structure_pts = min(7, len(heading_hits) * 2)
    format_pts = min(15, length_pts + structure_pts)

    total_score = min(100, contact_pts + edu_pts + skills_pts + exp_pts + format_pts)

    tips = []
    if not emails or not phones:
        tips.append("Add both a professional email address and phone number.")
    if not has_link:
        tips.append("Include your GitHub or LinkedIn profile link.")
    if edu_pts < 15:
        tips.append("Clearly list your degree (e.g., BCA), college, graduation year, and CGPA.")
    if len(matched_skills) < 6:
        tips.append("Add more specific technical skills aligned with your target role.")
    if exp_pts < 20:
        tips.append("Highlight 2-3 academic or personal projects with action verbs (Built, Implemented, Deployed).")
    if word_count < 120:
        tips.append("Your resume appears very short; expand project descriptions and skills.")
    elif word_count > 950:
        tips.append("Keep your fresher resume concise (ideally 1 page, ~300-700 words).")

    return {
        "score": int(total_score),
        "word_count": word_count,
        "emails": list(dict.fromkeys(emails))[:2],
        "phones": list(dict.fromkeys(phones))[:2],
        "has_profile_link": has_link,
        "education_detected": bool(edu_hits),
        "experience_keywords": exp_hits[:8],
        "sections_detected": heading_hits,
        "matched_skills": matched_skills,
        "breakdown": [
            {"label": "Contact Info", "score": contact_pts, "max": 15},
            {"label": "Education Section", "score": edu_pts, "max": 15},
            {"label": "Technical & Soft Skills", "score": skills_pts, "max": 35},
            {"label": "Projects & Experience", "score": exp_pts, "max": 20},
            {"label": "Structure & Length", "score": format_pts, "max": 15},
        ],
        "tips": tips,
    }
