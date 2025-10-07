import os
from pathlib import Path
from dotenv import load_dotenv
import firebase_admin
from firebase_admin import credentials

# Load environment variables from .env file for local development
load_dotenv()

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# --- CORE PROJECT SETTINGS ---

# Use environment variable for security in production
SECRET_KEY = os.getenv('SECRET_KEY', 'default-insecure-key-for-dev')

# Use environment variable; set to False in production
DEBUG = os.getenv('DEBUG', 'True') == 'True'

# Allow all hosts during development/Cloud Run deployment
ALLOWED_HOSTS = ['*'] 

# Your unique application ID (used for Firestore collection paths)
APP_ID = "nutrismart" 

# --- APPLICATION DEFINITION ---

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Third-party apps
    'rest_framework',
    'corsheaders',
    # Your app
    'nutrismart_app',
]

MIDDLEWARE = [
    # CORS middleware MUST be placed before CommonMiddleware
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'NutriSmart.urls'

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

WSGI_APPLICATION = 'NutriSmart.wsgi.application'

# Database (Django's built-in database for sessions/auth is separate from Firestore)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# --- REST FRAMEWORK CONFIGURATION ---
REST_FRAMEWORK = {
    # Use your custom Firebase token authentication globally
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'nutrismart_app.authentication.FirebaseAuthentication',
    ],
    # Default to JSON for API responses
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ]
}

# --- CORS HEADERS CONFIGURATION ---
# Allows React to talk to Django
CORS_ALLOW_ALL_ORIGINS = True

# --- FIREBASE ADMIN SDK INITIALIZATION ---
# Get the path to your service account key from the environment
FIREBASE_SERVICE_ACCOUNT_PATH = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH")

if FIREBASE_SERVICE_ACCOUNT_PATH and not firebase_admin._apps:
    try:
        # Initialize Firebase Admin SDK using the path to your secret key
        cred = credentials.Certificate(FIREBASE_SERVICE_ACCOUNT_PATH)
        firebase_admin.initialize_app(cred)
        print("Firebase Admin SDK initialized successfully.")
    except Exception as e:
        print(f"ERROR: Failed to initialize Firebase Admin SDK: {e}")
        
# --- GOOGLE GEMINI CONFIGURATION ---
# The GEMINI_API_KEY is used directly in gemini_client.py via os.getenv()
# Ensure this key is set in your local .env file or deployment environment.

# Standard Django settings below (not modified)
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True
STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'