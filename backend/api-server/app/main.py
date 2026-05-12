"""
RTNAi Backend API Server

Main entry point for the Flask application.
This module initializes the Flask app, registers blueprints,
and configures middleware.
"""

import os
from flask import Flask, jsonify
from flask_cors import CORS

from app.config import Config, get_config
from app.api.admin_api import admin_bp
from app.api.mobile_compat_api import mobile_bp
from app.utils.logger import setup_logger


def create_app(config_name: str | None = None) -> Flask:
    """
    Application factory for creating Flask app instances.
    
    Args:
        config_name: Configuration environment name (development, production, testing)
    
    Returns:
        Configured Flask application instance
    """
    app = Flask(__name__)
    
    # Load configuration
    config = get_config(config_name or os.getenv('FLASK_ENV', 'development'))
    app.config.from_object(config)
    
    # Setup logging
    setup_logger(app)
    
    # Enable CORS
    CORS(app, origins=app.config.get('CORS_ORIGINS', '*'))
    
    # Register blueprints
    _register_blueprints(app)
    
    # Register error handlers
    _register_error_handlers(app)

    from app.services.traffic_poller import start_traffic_poller
    from app.services.graph_warmup import warm_graph_for_city

    start_traffic_poller(os.getenv("GOOGLE_MAPS_API_KEY", ""))
    warm_graph_for_city("Jalgaon, Maharashtra, India")
    
    app.logger.info(f"RTNAi API Server initialized in {config_name or 'development'} mode")
    
    return app


def _register_blueprints(app: Flask) -> None:
    """Register all API blueprints."""
    app.register_blueprint(mobile_bp)
    app.register_blueprint(admin_bp)


def _register_error_handlers(app: Flask) -> None:
    """Register global error handlers."""
    
    @app.errorhandler(400)
    def bad_request(error):
        return jsonify({
            'success': False,
            'error': {
                'code': 'BAD_REQUEST',
                'message': str(error.description)
            }
        }), 400
    
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({
            'success': False,
            'error': {
                'code': 'NOT_FOUND',
                'message': 'Resource not found'
            }
        }), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        app.logger.error(f"Internal server error: {error}")
        return jsonify({
            'success': False,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': 'An internal server error occurred'
            }
        }), 500


# Create default app instance
app = create_app()


if __name__ == '__main__':
    app.run(
        host=app.config.get('HOST', '0.0.0.0'),
        port=app.config.get('PORT', 5000),
        debug=app.config.get('DEBUG', False)
    )
