"""Flask application factory and entry point for CareerPath AI."""

from pathlib import Path
from flask import Flask, render_template, session
from flask_wtf.csrf import CSRFProtect

from config import Config
from database.db import close_db
from routes.main_routes import main_bp
from routes.auth_routes import auth_bp
from routes.student_routes import student_bp
from routes.resume_routes import resume_bp
from routes.career_routes import career_bp
from routes.roadmap_routes import roadmap_bp
from routes.admin_routes import admin_bp

csrf = CSRFProtect()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["ML_ARTIFACTS_DIR"]).mkdir(parents=True, exist_ok=True)

    csrf.init_app(app)
    app.teardown_appcontext(close_db)

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(resume_bp)
    app.register_blueprint(career_bp)
    app.register_blueprint(roadmap_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_user_context():
        return {
            "current_user_name": session.get("user_name"),
            "current_user_role": session.get("user_role"),
            "current_user_id": session.get("user_id"),
        }

    @app.errorhandler(404)
    def not_found(error):
        return render_template("main/error.html", code=404, message="Page not found."), 404

    @app.errorhandler(413)
    def file_too_large(error):
        return (
            render_template("main/error.html", code=413, message="Uploaded file exceeds the 5 MB limit."),
            413,
        )

    @app.errorhandler(500)
    def server_error(error):
        return (
            render_template("main/error.html", code=500, message="Something went wrong on our side."),
            500,
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
