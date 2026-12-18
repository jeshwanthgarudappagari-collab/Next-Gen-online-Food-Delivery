from .auth import auth_bp
from .delivery import delivery_bp
from .health import health_bp
from .orders import orders_bp
from .restaurants import restaurants_bp


def register_blueprints(app) -> None:
    """Register all API route blueprints on the Flask application."""
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(restaurants_bp)
    app.register_blueprint(orders_bp)
    app.register_blueprint(delivery_bp)
