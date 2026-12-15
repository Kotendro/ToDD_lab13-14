"""
Django settings for config project.

Данные хранятся в MongoDB (см. MONGO ниже), реляционная БД проекту не нужна.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = "django-insecure-courier-delivery-lab13-14-not-for-production"

DEBUG = True

ALLOWED_HOSTS = []


INSTALLED_APPS = [
    "django.contrib.messages",
    "django.contrib.staticfiles",

    "widget_tweaks",
    "main",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


DATABASES = {}

MONGO = {
    "URI": os.environ.get(
        "MONGO_URI",
        "mongodb://courier:courier@127.0.0.1:27017/?authSource=admin",
    ),
    "NAME": os.environ.get("MONGO_DB", "courier_delivery"),
}

MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"


LANGUAGE_CODE = "ru-ru"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True


STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
