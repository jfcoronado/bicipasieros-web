"""Application configuration loaded from environment variables."""

import os


def required_setting(name):
    """Return a required setting without ever including its value in errors."""
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"Missing required environment variable: {name}. "
            "Configure it in Azure Web App > Settings > Environment variables."
        )
    return value


def boolean_setting(name, default):
    raw_value = os.getenv(name, str(default)).strip().lower()
    if raw_value in {"1", "true", "yes", "on"}:
        return True
    if raw_value in {"0", "false", "no", "off"}:
        return False
    raise RuntimeError(f"{name} must be true or false.")


STRAVA_CLIENT_ID = required_setting("STRAVA_CLIENT_ID")
STRAVA_CLIENT_SECRET = required_setting("STRAVA_CLIENT_SECRET")
STRAVA_REDIRECT_URI = required_setting("STRAVA_REDIRECT_URI")
FLASK_SECRET_KEY = required_setting("FLASK_SECRET_KEY")
AZURE_STORAGE_CONNECTION_STRING = required_setting(
    "AZURE_STORAGE_CONNECTION_STRING"
)

AZURE_STORAGE_CONTAINER = os.getenv("AZURE_STORAGE_CONTAINER", "tokens")
TOKEN_BLOB_NAME = os.getenv("TOKEN_BLOB_NAME", "tokens.json")
CACHE_BLOB_NAME = os.getenv("CACHE_BLOB_NAME", "cached_data.json")
SESSION_COOKIE_SECURE = boolean_setting("SESSION_COOKIE_SECURE", True)
