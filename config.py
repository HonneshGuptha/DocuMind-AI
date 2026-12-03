"""
DocuMind-AI Configuration Module
Defines application settings and paths for SQLite database, upload storage,
and file validation.
"""

import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    """Base application configuration."""
    
    BASE_DIR = BASE_DIR
    
    # Secret key for session management and CSRF protection
    SECRET_KEY = os.environ.get('SECRET_KEY', 'documind-ai-dev-secret-key-2026')
    
    # Storage paths
    PUBLIC_DEMO = os.environ.get('DOCUMIND_PUBLIC_DEMO', '').lower() == 'true' or (
        'DOCUMIND_PUBLIC_DEMO' not in os.environ and bool(os.environ.get('RENDER'))
        and not os.environ.get('DOCUMIND_DATA_DIR')
    )
    DATA_DIR = os.environ.get('DOCUMIND_DATA_DIR', os.path.join(BASE_DIR, 'public-demo') if PUBLIC_DEMO else BASE_DIR)
    UPLOAD_FOLDER = os.path.join(DATA_DIR, 'uploads')
    DATABASE_PATH = os.path.join(DATA_DIR, 'database', 'documind.db')
    OWNER_PASSWORD = os.environ.get('DOCUMIND_OWNER_PASSWORD')
    PRIVATE_WORKSPACE = not PUBLIC_DEMO and bool(os.environ.get('RENDER') or OWNER_PASSWORD)
    
    # File upload restrictions
    ALLOWED_EXTENSIONS = {'pdf', 'docx', 'txt'}
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB maximum file size
    
    # Application settings
    DEBUG = False
    TESTING = False


class DevelopmentConfig(Config):
    """Development environment configuration."""
    DEBUG = True


class TestingConfig(Config):
    """Testing environment configuration."""
    TESTING = True
    DATABASE_PATH = os.path.join(Config.DATA_DIR, 'database', 'test_documind.db')
