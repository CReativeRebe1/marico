import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATA_FILE = ROOT / "Marico_Synthetic_Data.xlsx"
OVERLAY_FILE = ROOT / "app" / "data" / "overlay.yaml"
DB_FILE = Path(os.getenv("SAATHI_DB", ROOT / "saathi.db"))
WEB_DIR = ROOT / "web"
AUDIO_DIR = WEB_DIR / "audio"

# Every history row's Order_Date + Days_Since_Last_Order lands on this date.
TODAY = date(2026, 11, 20)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_THINKING = os.getenv("GEMINI_THINKING", "low")
GEMINI_RPM = int(os.getenv("GEMINI_RPM", "0"))  # free tier allows 15
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "")
SARVAM_LLM_API_KEY = os.getenv("SARVAM_LLM_API_KEY", "")
SARVAM_LLM_MODEL = os.getenv("SARVAM_LLM_MODEL", "sarvam-105b-conversations")
SARVAM_LLM_URL = os.getenv("SARVAM_LLM_URL", "https://api.sarvam.ai/v1/chat/completions")
# "sarvam" or "gemini". Sarvam is used whenever its LLM key is present.
LLM_PROVIDER = os.getenv("LLM_PROVIDER") or ("sarvam" if SARVAM_LLM_API_KEY else "gemini")
SARVAM_STT_MODEL = os.getenv("SARVAM_STT_MODEL", "saaras:v4")
SARVAM_TTS_MODEL = os.getenv("SARVAM_TTS_MODEL", "bulbul:v3")
SARVAM_TTS_SPEAKER = os.getenv("SARVAM_TTS_SPEAKER", "priya")
# Per-language override, e.g. {"hi-IN": "bulbul:v4-flash"}
TTS_MODEL_BY_LANG: dict[str, str] = {}
