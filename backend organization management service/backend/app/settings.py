from pathlib import Path
import os
import datetime
from datetime import timedelta
from dotenv import load_dotenv
import mongoengine

load_dotenv()

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Quick-start development settings - unsuitable for production
SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-key')

# Security: Control DEBUG from env to prevent accidents in production
DEBUG = os.getenv("DEBUG", "0") == "1"

# Security: Define allowed hosts via env to restrict access in prod
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "*").split(",")

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Third party
    'rest_framework',
    'drf_yasg',
    'corsheaders',  # CORS support
    'rest_framework_simplejwt', # JWT library
    
    # Local
    'org_service',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',  # CORS must be high up
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    
    # Custom
    'org_service.middleware.RequestLogMiddleware',
]

ROOT_URLCONF = 'app.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'app.wsgi.application'

# Database configuration
# We use MongoEngine for main data. SQLite handles internal Django contrib apps.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# MongoEngine Connection
# We use environment variables to configure the standard specific mongo connection
MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongo:27017/masterdb")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "masterdb")

try:
    print(f"Connecting to MongoDB at {MONGO_URI} (DB: {MONGO_DB_NAME})...")
    mongoengine.connect(db=MONGO_DB_NAME, host=MONGO_URI)
    print(f"✅ Connected to MongoDB: {MONGO_URI}")
except Exception as e:
    print(f"❌ MongoDB connection failed: {e}")
    # In strict production, you might raise here to fail fast

# Password validation
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.BCryptSHA256PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
]

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
]

# CORS Configuration
# Allow all origins for dev simplicity, or configure specific list
CORS_ALLOW_ALL_ORIGINS = True
# CORS_ALLOWED_ORIGINS = os.getenv("CORS_ALLOWED_ORIGINS", "").split(",")

# Security Defaults (Production hardening)
CSRF_COOKIE_SECURE = False  # Set to True in HTTPS production
SESSION_COOKIE_SECURE = False # Set to True in HTTPS production
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = 'static/'

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# REST Framework
# Enforces JWT Authentication globally for any protected view
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        # We use our custom authentication class to support MongoEngine models
        # and custom "Tenant Context" (org_id, etc)
        'org_service.authentication.JWTAuthentication',
    ),
}

# JWT Settings
# Centralized configuration for Token generation and validation
JWT_SECRET = os.getenv('JWT_SECRET', 'secret')
JWT_ALGORITHM = os.getenv('JWT_ALGORITHM', 'HS256')
JWT_EXPIRY_SECONDS = int(os.getenv('JWT_EXPIRY_SECONDS', 3600))

# Simple JWT Configuration (if using standard library features)
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(seconds=JWT_EXPIRY_SECONDS),
    "ALGORITHM": JWT_ALGORITHM,
    "SIGNING_KEY": JWT_SECRET,
}
