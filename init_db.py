"""Initialize and safely migrate the existing CareerPath AI MySQL database.

Preserves all original table and column names:
  users (user_id, name, email, password, role, created_at)
  student_profiles (profile_id, user_id, education, branch, graduation_year, interests)
  skills (skill_id, skill_name)
  student_skills (id, user_id, skill_id, proficiency_level)
  career_roles (career_id, career_name, description)
  career_skills (id, career_id, skill_id, required_level)
  recommendations (recommendation_id, user_id, career_id, match_score, recommended_at)
  learning_resources (resource_id, skill_id, title, resource_url)
  learning_progress (progress_id, user_id, resource_id, status)

Also adds non-breaking optional columns needed by ML, Resume Analyzer, Roadmap & Admin,
seeds 55 skills / 12 career roles / 120 mappings / 48 learning resources, and ensures
the default admin account exists.
"""

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
import mysql.connector
from werkzeug.security import generate_password_hash

from ml.catalog import CAREERS, RESOURCES, SKILLS

load_dotenv(ROOT / ".env")


def ensure_column(cursor, db_name: str, table: str, column: str, definition: str):
    """Safely add a column only if it does not already exist."""
    cursor.execute(
        """
        SELECT COUNT(*) FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s
        """,
        (db_name, table, column),
    )
    if cursor.fetchone()[0] == 0:
        cursor.execute(f"ALTER TABLE `{table}` ADD COLUMN `{column}` {definition}")
        print(f"  + Added column {table}.{column}")


def main():
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = int(os.getenv("DB_PORT", "3306"))
    db_user = os.getenv("DB_USER", "sagar")
    db_password = os.getenv("DB_PASSWORD", "")
    db_name = os.getenv("DB_NAME", "careerpath_ai")
    db_ssl = os.getenv("DB_SSL", "false").strip().lower() in {"1", "true", "yes"}
    db_ssl_ca = os.getenv("DB_SSL_CA", "").strip()

    admin_name = os.getenv("ADMIN_NAME", "System Admin")
    admin_email = os.getenv("ADMIN_EMAIL", "admin@careerpath.local").strip().lower()
    admin_password = os.getenv("ADMIN_PASSWORD", "ChangeMe@123")

    if not db_password:
        print("NOTE: DB_PASSWORD is empty in .env. Edit .env if your MySQL user requires a password.")

    ssl_kwargs = {}
    if db_ssl:
        ca_path = db_ssl_ca
        if not ca_path:
            try:
                import certifi
                ca_path = certifi.where()
            except ImportError:
                ca_path = ""
        if ca_path:
            ssl_kwargs = {"ssl_ca": ca_path, "ssl_verify_cert": True, "ssl_verify_identity": True}
        else:
            ssl_kwargs = {"ssl_disabled": False}

    db = None
    cursor = None
    try:
        conn_kwargs = {
            "host": db_host,
            "port": db_port,
            "user": db_user,
            "password": db_password,
            **ssl_kwargs,
        }
        try:
            db = mysql.connector.connect(**conn_kwargs)
            cursor = db.cursor()
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cursor.execute(f"USE `{db_name}`")
        except mysql.connector.Error:
            # Some managed hosts restrict CREATE DATABASE; connect straight to the assigned DB
            if cursor is not None:
                cursor.close()
            if db is not None and db.is_connected():
                db.close()
            db = mysql.connector.connect(database=db_name, **conn_kwargs)
            cursor = db.cursor()

        # 1. Create original 9 tables if missing
        tables = [
            """CREATE TABLE IF NOT EXISTS users (
                user_id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(150) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                role ENUM('student','admin') DEFAULT 'student',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE IF NOT EXISTS student_profiles (
                profile_id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT UNIQUE,
                education VARCHAR(100),
                branch VARCHAR(100),
                graduation_year INT,
                interests TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            )""",
            """CREATE TABLE IF NOT EXISTS skills (
                skill_id INT AUTO_INCREMENT PRIMARY KEY,
                skill_name VARCHAR(100) UNIQUE NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS student_skills (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                skill_id INT,
                proficiency_level VARCHAR(30) DEFAULT 'intermediate',
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (skill_id) REFERENCES skills(skill_id) ON DELETE CASCADE,
                UNIQUE(user_id, skill_id)
            )""",
            """CREATE TABLE IF NOT EXISTS career_roles (
                career_id INT AUTO_INCREMENT PRIMARY KEY,
                career_name VARCHAR(100) UNIQUE NOT NULL,
                description TEXT
            )""",
            """CREATE TABLE IF NOT EXISTS career_skills (
                id INT AUTO_INCREMENT PRIMARY KEY,
                career_id INT,
                skill_id INT,
                required_level VARCHAR(30) DEFAULT 'intermediate',
                FOREIGN KEY (career_id) REFERENCES career_roles(career_id) ON DELETE CASCADE,
                FOREIGN KEY (skill_id) REFERENCES skills(skill_id) ON DELETE CASCADE,
                UNIQUE(career_id, skill_id)
            )""",
            """CREATE TABLE IF NOT EXISTS recommendations (
                recommendation_id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                career_id INT,
                match_score DECIMAL(5,2),
                recommended_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (career_id) REFERENCES career_roles(career_id) ON DELETE CASCADE
            )""",
            """CREATE TABLE IF NOT EXISTS learning_resources (
                resource_id INT AUTO_INCREMENT PRIMARY KEY,
                skill_id INT,
                title VARCHAR(200),
                resource_url VARCHAR(500),
                FOREIGN KEY (skill_id) REFERENCES skills(skill_id) ON DELETE CASCADE
            )""",
            """CREATE TABLE IF NOT EXISTS learning_progress (
                progress_id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                resource_id INT,
                status VARCHAR(30) DEFAULT 'Not Started',
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (resource_id) REFERENCES learning_resources(resource_id) ON DELETE SET NULL
            )""",
        ]
        for ddl in tables:
            cursor.execute(ddl)

        # 2. Safe non-breaking column additions for full CareerPath AI features
        print("Checking schema columns...")
        ensure_column(cursor, db_name, "users", "is_active", "TINYINT(1) NOT NULL DEFAULT 1")

        ensure_column(cursor, db_name, "student_profiles", "experience_level", "VARCHAR(30) NOT NULL DEFAULT 'fresher'")
        ensure_column(cursor, db_name, "student_profiles", "preferred_domain", "VARCHAR(100) DEFAULT NULL")
        ensure_column(cursor, db_name, "student_profiles", "cgpa", "DECIMAL(3,2) DEFAULT NULL")
        ensure_column(cursor, db_name, "student_profiles", "bio", "TEXT DEFAULT NULL")
        ensure_column(cursor, db_name, "student_profiles", "resume_filename", "VARCHAR(255) DEFAULT NULL")
        ensure_column(cursor, db_name, "student_profiles", "resume_original_name", "VARCHAR(255) DEFAULT NULL")
        ensure_column(cursor, db_name, "student_profiles", "resume_score", "TINYINT UNSIGNED NOT NULL DEFAULT 0")
        ensure_column(cursor, db_name, "student_profiles", "resume_updated_at", "DATETIME DEFAULT NULL")

        ensure_column(cursor, db_name, "skills", "category", "VARCHAR(40) NOT NULL DEFAULT 'tool'")
        ensure_column(cursor, db_name, "skills", "description", "VARCHAR(255) DEFAULT NULL")

        ensure_column(cursor, db_name, "student_skills", "source", "VARCHAR(20) NOT NULL DEFAULT 'manual'")

        ensure_column(cursor, db_name, "career_roles", "category", "VARCHAR(80) DEFAULT 'Technology'")
        ensure_column(cursor, db_name, "career_roles", "avg_salary_lpa", "VARCHAR(40) DEFAULT NULL")
        ensure_column(cursor, db_name, "career_roles", "demand_level", "VARCHAR(20) NOT NULL DEFAULT 'medium'")
        ensure_column(cursor, db_name, "career_roles", "is_active", "TINYINT(1) NOT NULL DEFAULT 1")

        ensure_column(cursor, db_name, "career_skills", "importance", "VARCHAR(20) NOT NULL DEFAULT 'recommended'")
        ensure_column(cursor, db_name, "career_skills", "weight", "TINYINT UNSIGNED NOT NULL DEFAULT 2")

        ensure_column(cursor, db_name, "recommendations", "ml_confidence", "DECIMAL(5,2) NOT NULL DEFAULT 0.00")
        ensure_column(cursor, db_name, "recommendations", "similarity_score", "DECIMAL(5,2) NOT NULL DEFAULT 0.00")
        ensure_column(cursor, db_name, "recommendations", "skill_coverage", "DECIMAL(5,2) NOT NULL DEFAULT 0.00")
        ensure_column(cursor, db_name, "recommendations", "matched_skills_json", "JSON DEFAULT NULL")
        ensure_column(cursor, db_name, "recommendations", "missing_skills_json", "JSON DEFAULT NULL")

        ensure_column(cursor, db_name, "learning_resources", "provider", "VARCHAR(80) DEFAULT 'Online'")
        ensure_column(cursor, db_name, "learning_resources", "resource_type", "VARCHAR(30) DEFAULT 'course'")
        ensure_column(cursor, db_name, "learning_resources", "difficulty", "VARCHAR(30) DEFAULT 'beginner'")
        ensure_column(cursor, db_name, "learning_resources", "is_free", "TINYINT(1) NOT NULL DEFAULT 1")

        ensure_column(cursor, db_name, "learning_progress", "skill_id", "INT DEFAULT NULL")
        ensure_column(cursor, db_name, "learning_progress", "percent_complete", "TINYINT UNSIGNED NOT NULL DEFAULT 0")
        ensure_column(cursor, db_name, "learning_progress", "notes", "VARCHAR(500) DEFAULT NULL")
        ensure_column(cursor, db_name, "learning_progress", "updated_at", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP")

        # 3. Seed skills catalog
        for name, category, desc in SKILLS:
            cursor.execute(
                """
                INSERT INTO skills (skill_name, category, description)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE category = VALUES(category), description = VALUES(description)
                """,
                (name, category, desc),
            )

        # 4. Seed career roles
        for c in CAREERS:
            cursor.execute(
                """
                INSERT INTO career_roles (career_name, description, category, avg_salary_lpa, demand_level, is_active)
                VALUES (%s, %s, %s, %s, %s, 1)
                ON DUPLICATE KEY UPDATE
                    description = VALUES(description),
                    category = VALUES(category),
                    avg_salary_lpa = VALUES(avg_salary_lpa),
                    demand_level = VALUES(demand_level)
                """,
                (c["title"], c["description"], c["category"], c["avg_salary_lpa"], c["demand_level"]),
            )

        # 5. Seed career_skills mappings
        for c in CAREERS:
            cursor.execute("SELECT career_id FROM career_roles WHERE career_name = %s", (c["title"],))
            career_row = cursor.fetchone()
            if not career_row:
                continue
            career_id = career_row[0]
            for skill_name, req_level, importance, weight in c["skills"]:
                cursor.execute("SELECT skill_id FROM skills WHERE skill_name = %s", (skill_name,))
                skill_row = cursor.fetchone()
                if not skill_row:
                    continue
                skill_id = skill_row[0]
                cursor.execute(
                    """
                    INSERT INTO career_skills (career_id, skill_id, required_level, importance, weight)
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        required_level = VALUES(required_level),
                        importance = VALUES(importance),
                        weight = VALUES(weight)
                    """,
                    (career_id, skill_id, req_level, importance, weight),
                )

        # 6. Seed learning resources (skip duplicates)
        for skill_name, rtitle, provider, url, rtype, diff, is_free in RESOURCES:
            cursor.execute("SELECT skill_id FROM skills WHERE skill_name = %s", (skill_name,))
            skill_row = cursor.fetchone()
            if not skill_row:
                continue
            skill_id = skill_row[0]
            cursor.execute(
                "SELECT resource_id FROM learning_resources WHERE skill_id = %s AND title = %s",
                (skill_id, rtitle),
            )
            if cursor.fetchone() is None:
                cursor.execute(
                    """
                    INSERT INTO learning_resources
                        (skill_id, title, resource_url, provider, resource_type, difficulty, is_free)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (skill_id, rtitle, url, provider, rtype, diff, is_free),
                )

        # 7. Ensure default admin account exists
        cursor.execute("SELECT user_id FROM users WHERE email = %s", (admin_email,))
        if cursor.fetchone() is None:
            pw_hash = generate_password_hash(admin_password)
            cursor.execute(
                """
                INSERT INTO users (name, email, password, role, is_active)
                VALUES (%s, %s, %s, 'admin', 1)
                """,
                (admin_name, admin_email, pw_hash),
            )
            print(f"Created admin account: {admin_email}")
        else:
            print(f"Admin account already exists: {admin_email}")

        db.commit()

        cursor.execute("SHOW TABLES")
        print("\nCareerPath AI Database Tables:")
        for (tname,) in cursor.fetchall():
            print(f"  - {tname}")
        print(f"\nSeeded {len(SKILLS)} skills, {len(CAREERS)} careers, and {len(RESOURCES)} learning resources.")
        print("Database initialization completed successfully!")

    except mysql.connector.Error as error:
        print("Database Error:", error)
    finally:
        if cursor is not None:
            cursor.close()
        if db is not None and db.is_connected():
            db.close()


if __name__ == "__main__":
    main()
