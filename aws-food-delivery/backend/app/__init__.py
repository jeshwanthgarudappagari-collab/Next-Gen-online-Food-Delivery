import os
from pathlib import Path

import boto3
from dotenv import load_dotenv
from flask import Flask, request, send_from_directory
from flask_cors import CORS

from .config import CONFIG_MAP, DEFAULT_DEV_SECRETS
from .events import OrderEventBus
from .notifications import create_notifier
from .routes import register_blueprints
from .storage import create_store


def _resolve_production_secret(app: Flask, env: str) -> None:
    """Load JWT secret from AWS SSM Parameter Store if configured and enforce non-default secret in production."""
    ssm_param = app.config.get("SSM_SECRET_KEY_PARAM")
    if ssm_param and app.config.get("SECRET_KEY") in DEFAULT_DEV_SECRETS:
        ssm = boto3.client("ssm", region_name=app.config.get("AWS_REGION", "us-east-1"))
        res = ssm.get_parameter(Name=ssm_param, WithDecryption=True)
        app.config["SECRET_KEY"] = res["Parameter"]["Value"]

    if (
        env == "production"
        and not app.config.get("TESTING")
        and not app.config.get("ALLOW_INSECURE_SECRET")
        and app.config.get("SECRET_KEY") in DEFAULT_DEV_SECRETS
    ):
        raise RuntimeError(
            "Production startup blocked: configure a strong SECRET_KEY or SSM_SECRET_KEY_PARAM."
        )


def create_app(config_name: str | None = None, test_config: dict | None = None) -> Flask:
    """Flask application factory."""
    load_dotenv()

    env = config_name or os.environ.get("FLASK_ENV", "development")
    config_cls = CONFIG_MAP.get(env, CONFIG_MAP["development"])

    frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    app = Flask(__name__, static_folder=str(frontend_dist), static_url_path="/")
    app.config.from_object(config_cls)
    if test_config:
        app.config.update(test_config)

    _resolve_production_secret(app, env)

    CORS(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=False,
    )

    store = create_store(app)
    notifier = create_notifier(app, store)
    app.extensions["store"] = store
    app.extensions["notifier"] = notifier
    app.extensions["event_bus"] = OrderEventBus()

    register_blueprints(app)

    @app.get("/")
    def serve_frontend_index():
        index_file = frontend_dist / "index.html"
        if index_file.exists():
            return send_from_directory(str(frontend_dist), "index.html")
        return {
            "message": "AWS Food Delivery API is running",
            "health": "/api/health",
        }, 200

    @app.errorhandler(404)
    def handle_not_found(err):
        # Serve SPA entrypoint only for non-API routes when frontend build exists
        index_file = frontend_dist / "index.html"
        if not request.path.startswith("/api/") and index_file.exists():
            return send_from_directory(str(frontend_dist), "index.html")
        return {"error": "Resource not found"}, 404

    return app
