import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

TOKEN = os.environ["DISCORD_TOKEN"]
OWNER_UID = 704696800501694476
DONO_IDS: list[str] = [value.strip() for value in os.getenv("DONO_IDS", "").split(",") if value.strip()]

BASE_DIR = Path(__file__).resolve().parent
STORAGE_DIR = BASE_DIR / "storage" / "attachments"
DB_DIR = BASE_DIR / "data"

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
PRIVATE_CHANNEL_ID = int(os.getenv("PRIVATE_CHANNEL_ID", "0"))
SESSION_CHUNK_SIZE = int(os.getenv("SESSION_CHUNK_SIZE", "35"))
