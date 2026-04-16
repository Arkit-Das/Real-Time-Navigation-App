"""
Logger Utility

Provides centralized logging configuration for the application.
"""

import logging
import sys
from typing import Optional
from flask import Flask


def setup_logger(app: Flask) -> None:
    """
    Configure logging for the Flask application.
    
    Args:
        app: Flask application instance
    """
    log_level = app.config.get('LOG_LEVEL', 'INFO')
    
    # Configure root logger
    logging.basicConfig(
        level=getattr(logging, log_level),
        format='%(asctime)s | %(levelname)s | %(name)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
        handlers=[
            logging.StreamHandler(sys.stdout),
        ]
    )
    
    # Set Flask logger level
    app.logger.setLevel(getattr(logging, log_level))
    
    # Reduce noise from external libraries
    logging.getLogger('werkzeug').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance with the specified name.
    
    Args:
        name: Logger name (typically __name__)
    
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    
    # Only add handler if logger doesn't have one
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter(
            '%(asctime)s | %(levelname)s | %(name)s | %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        ))
        logger.addHandler(handler)
    
    return logger


class RequestLogger:
    """
    Middleware for logging HTTP requests.
    """
    
    def __init__(self, app: Optional[Flask] = None):
        """Initialize request logger."""
        self.logger = get_logger('request')
        if app:
            self.init_app(app)
    
    def init_app(self, app: Flask) -> None:
        """
        Initialize request logging for a Flask app.
        
        Args:
            app: Flask application instance
        """
        @app.before_request
        def log_request():
            from flask import request
            self.logger.debug(
                f"Request: {request.method} {request.path} "
                f"from {request.remote_addr}"
            )
        
        @app.after_request
        def log_response(response):
            from flask import request
            self.logger.info(
                f"{request.method} {request.path} - {response.status_code}"
            )
            return response
