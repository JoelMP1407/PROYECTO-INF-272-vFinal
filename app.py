
from flask import Flask, session
from config import SECRET_KEY
from controllers.crud_controller import crud_bp
from controllers.auth_controller import auth_bp
from controllers.reportes_controller import reportes_bp


def create_app():
    app = Flask(__name__)
    app.secret_key = SECRET_KEY
    app.register_blueprint(auth_bp)
    app.register_blueprint(crud_bp)
    app.register_blueprint(reportes_bp)

    @app.context_processor
    def inject_current_user():
        return {"current_user": session.get("user")}

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
