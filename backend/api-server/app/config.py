"""
RTNAi Configuration Module

Contains configuration classes for different environments.
"""

import os

from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv(usecwd=True), override=False)
from typing import Type


class Config:
    """Base configuration class."""
    
    # Flask settings
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    DEBUG = False
    TESTING = False
    
    # Server settings
    HOST = os.getenv('HOST', '0.0.0.0')
    PORT = int(os.getenv('PORT', 5000))
    
    # Database settings
    DATABASE_URL = os.getenv(
        'DATABASE_URL',
        'postgresql://rtnai_user:rtnai_password@localhost:5432/rtnai_db'
    )
    
    # Redis settings
    REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
    
    # CORS settings
    CORS_ORIGINS = os.getenv('CORS_ORIGINS', '*')
    
    # API settings
    API_VERSION = '1.0.0'
    API_RATE_LIMIT = '100/minute'
    
    # Gemini AI settings
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY', '')
    GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-2.5-flash')
    GOOGLE_MAPS_API_KEY = os.getenv('GOOGLE_MAPS_API_KEY', '')
    BACKGROUND_TRAFFIC_REFRESH_SECONDS = int(os.getenv('TRAFFIC_REFRESH_SECONDS', 1800))
    
    # Graph cache settings
    GRAPH_CACHE_DIR = os.getenv('GRAPH_CACHE_DIR', '../../../osm-data/graph_cache')
    
    # Logging
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')


class DevelopmentConfig(Config):
    """Development environment configuration."""
    
    DEBUG = True
    LOG_LEVEL = 'DEBUG'


class ProductionConfig(Config):
    """Production environment configuration."""
    
    DEBUG = False
    LOG_LEVEL = 'WARNING'
    
    # Override with stricter settings
    API_RATE_LIMIT = '30/minute'


class TestingConfig(Config):
    """Testing environment configuration."""
    
    TESTING = True
    DEBUG = True
    
    # Use in-memory or test database
    DATABASE_URL = 'sqlite:///:memory:'


# Configuration mapping
config_map: dict[str, Type[Config]] = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
}


def get_config(env: str = 'development') -> Config:
    """
    Get configuration for the specified environment.
    
    Args:
        env: Environment name (development, production, testing)
    
    Returns:
        Configuration instance for the environment
    """
    config_class = config_map.get(env.lower(), DevelopmentConfig)
    return config_class()
