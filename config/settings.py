from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
# This project is a local experiment, with no authentication or production data.
SECRET_KEY = "local-signal-experiments-only-not-a-production-secret"
DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
INSTALLED_APPS = ["experiments.apps.ExperimentsConfig"]
MIDDLEWARE = []
ROOT_URLCONF = "config.urls"
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
