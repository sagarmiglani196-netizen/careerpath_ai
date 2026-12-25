"""Database helper using parameterized mysql-connector-python queries."""

from flask import current_app, g
import mysql.connector


def _build_ssl_kwargs(use_ssl: bool, ssl_ca: str = "") -> dict:
    """Build TLS/SSL options for managed cloud MySQL hosts such as TiDB Cloud / Aiven."""
    if not use_ssl:
        return {}
    ca_path = ssl_ca
    if not ca_path:
        try:
            import certifi
            ca_path = certifi.where()
        except ImportError:
            ca_path = ""
    if ca_path:
        return {"ssl_ca": ca_path, "ssl_verify_cert": True, "ssl_verify_identity": True}
    return {"ssl_disabled": False}


def get_db():
    """Return a per-request MySQL connection stored on Flask's `g` object."""
    if "db" not in g:
        kwargs = {
            "host": current_app.config["DB_HOST"],
            "port": current_app.config["DB_PORT"],
            "user": current_app.config["DB_USER"],
            "password": current_app.config["DB_PASSWORD"],
            "database": current_app.config["DB_NAME"],
            "autocommit": False,
        }
        kwargs.update(
            _build_ssl_kwargs(
                current_app.config.get("DB_SSL", False),
                current_app.config.get("DB_SSL_CA", ""),
            )
        )
        g.db = mysql.connector.connect(**kwargs)
    return g.db


def close_db(error=None):
    """Close the per-request MySQL connection cleanly during teardown."""
    db = g.pop("db", None)
    if db is not None and db.is_connected():
        db.close()


def query_all(sql, params=()):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        cursor.close()


def query_one(sql, params=()):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        return cursor.fetchone()
    finally:
        cursor.close()


def execute(sql, params=(), commit=True):
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(sql, params)
        if commit:
            conn.commit()
        return cursor.lastrowid
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
