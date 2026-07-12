import os

API_KEY = os.environ.get("GEMINI_API_KEY", "DAN_KEY_GEMINI_VAO_DAY")

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

MODEL_MAC_DINH = "gemini-2.5-flash"
DANH_SACH_MODEL = [
    {"id": "gemini-2.5-flash", "ten": "Gemini 2.5 Flash"},
    {"id": "gemini-2.5-flash-lite", "ten": "Gemini 2.5 Flash Lite"},
    {"id": "gemini-2.5-pro", "ten": "Gemini 2.5 Pro"},
]

MAX_TOKENS = 3000


def co_key():
    k = (API_KEY or "").strip()
    return bool(k) and not k.upper().startswith("DAN_KEY")
