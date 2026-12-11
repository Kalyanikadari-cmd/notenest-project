import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "notenest-dev-secret-change-in-prod")
    PORT = int(os.getenv("PORT", "5000"))
    DEMO_MODE_ENV = os.getenv("DEMO_MODE", "false").lower() == "true"

    FIREBASE_SERVICE_ACCOUNT_PATH = os.getenv(
        "FIREBASE_SERVICE_ACCOUNT_PATH", str(BASE_DIR / "firebase-service-account.json")
    )
    FIREBASE_SERVICE_ACCOUNT_JSON = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "")
    FIREBASE_STORAGE_BUCKET = os.getenv("FIREBASE_STORAGE_BUCKET", "")

    ADMIN_EMAILS = {
        e.strip().lower()
        for e in os.getenv("ADMIN_EMAILS", "admin@notenest.edu").split(",")
        if e.strip()
    }

    DATA_DIR = BASE_DIR / "data"
    LOCAL_UPLOADS_DIR = DATA_DIR / "uploads"
    DEMO_DB_PATH = DATA_DIR / "demo_db.json"
    MAX_UPLOAD_MB = 15
