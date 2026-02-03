import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

class Config:
    """Base configuration for production-ready SaaS"""
    
    # Security
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'jwt-secret-change-in-production')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=24)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)
    
    # Database - PostgreSQL for production
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 
        'postgresql://legal_saas_user:password@localhost/legal_saas_prod')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 20,
        'max_overflow': 30,
        'pool_recycle': 3600,
        'pool_pre_ping': True,
        'pool_timeout': 30
    }
    
    # Session Management
    SESSION_COOKIE_SECURE = os.environ.get('FLASK_ENV') == 'production'
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # Rate Limiting
    RATELIMIT_DEFAULT = "200/hour;50/5minutes"
    RATELIMIT_STORAGE_URL = os.environ.get('REDIS_URL', 'memory://')
    
    # File Upload
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB max
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
    ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'xls', 'xlsx', 'jpg', 'jpeg', 'png'}
    
    # Email Configuration
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() == 'true'
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', 'noreply@legal-saas.com')
    
    # AI Configuration
    OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
    AI_MODEL = 'gpt-3.5-turbo'  # Lightweight for text processing
    AI_MAX_TOKENS = 1000
    
    # Compliance Rules
    COMPLIANCE_RULES = {
        'gst': {
            'name': 'GST Return Filing',
            'frequency': 'monthly',
            'due_day': 20,
            'late_fee_per_day': 50,
            'max_penalty': 5000,
            'authority': 'GST Department',
            'forms': ['GSTR-1', 'GSTR-3B', 'GSTR-9']
        },
        'tds': {
            'name': 'TDS Return Filing',
            'frequency': 'quarterly',
            'due_day': 7,
            'late_fee_per_day': 200,
            'max_penalty': 10000,
            'authority': 'Income Tax Department',
            'forms': ['24Q', '26Q', '27Q', '27EQ']
        },
        'income_tax': {
            'name': 'Income Tax Return',
            'frequency': 'annual',
            'due_month': 7,
            'due_day': 31,
            'late_fee_per_day': 0,
            'max_penalty': 10000,
            'authority': 'Income Tax Department',
            'forms': ['ITR-1', 'ITR-2', 'ITR-3', 'ITR-4', 'ITR-5', 'ITR-6', 'ITR-7']
        },
        'roc': {
            'name': 'ROC Annual Filing',
            'frequency': 'annual',
            'due_month': 10,
            'due_day': 30,
            'late_fee_per_day': 100,
            'max_penalty': 100000,
            'authority': 'Ministry of Corporate Affairs',
            'forms': ['AOC-4', 'MGT-7']
        },
        'pf': {
            'name': 'PF Return Filing',
            'frequency': 'monthly',
            'due_day': 15,
            'late_fee_per_day': 25,
            'max_penalty': 2500,
            'authority': 'EPFO',
            'forms': ['ECR']
        },
        'esic': {
            'name': 'ESIC Return Filing',
            'frequency': 'monthly',
            'due_day': 15,
            'late_fee_per_day': 25,
            'max_penalty': 2500,
            'authority': 'ESIC',
            'forms': ['ESIC Return']
        }
    }
    
    # Subscription Plans
    SUBSCRIPTION_PLANS = {
        'free': {
            'price': 0,
            'max_users': 2,
            'max_documents': 20,
            'compliance_rules': ['gst', 'tds'],
            'ai_access': False,
            'api_access': False
        },
        'basic': {
            'price': 1999,
            'max_users': 5,
            'max_documents': 100,
            'compliance_rules': ['gst', 'tds', 'income_tax'],
            'ai_access': True,
            'api_access': False
        },
        'professional': {
            'price': 4999,
            'max_users': 20,
            'max_documents': 500,
            'compliance_rules': ['gst', 'tds', 'income_tax', 'roc', 'pf', 'esic'],
            'ai_access': True,
            'api_access': True
        },
        'enterprise': {
            'price': 14999,
            'max_users': 100,
            'max_documents': 5000,
            'compliance_rules': ['gst', 'tds', 'income_tax', 'roc', 'pf', 'esic'],
            'ai_access': True,
            'api_access': True,
            'custom_rules': True
        }
    }
    
    # Logging
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')
    LOG_FILE = os.environ.get('LOG_FILE', 'logs/app.log')
    
    # Cache
    CACHE_TYPE = 'redis' if os.environ.get('REDIS_URL') else 'simple'
    CACHE_REDIS_URL = os.environ.get('REDIS_URL')
    CACHE_DEFAULT_TIMEOUT = 300


class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.environ.get('DEV_DATABASE_URL', 
        'postgresql://legal_saas_user:password@localhost/legal_saas_dev')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=7)


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'postgresql://test_user:test_pass@localhost/legal_saas_test'
    WTF_CSRF_ENABLED = False


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True
    JWT_COOKIE_SECURE = True


config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}