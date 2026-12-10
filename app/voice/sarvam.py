"""Sarvam STT/TTS. Any failure returns None so the browser fallback can take over."""
from __future__ import annotations

import base64
import json
import logging
import time

import httpx

from app import config
from app.domain import i18n

BASE = "https://api.sarvam.ai"
log = logging.getLogger("saathi.voice")
_client = httpx.Client(timeout=20)

KEYTERMS = ["Marico", "Parachute", "Saffola", "Saffola Gold", "Saffola Active", "Livon", "Set Wet", "Nihar",
            "Nihar Naturals", "Advansed", "Jasmine", "Aloe Vera", "Masala Oats", "Oats", "Peanut Butter",
            "Honey", "Hair Gel", "Hair Cream", "Deodorant", "Serum", "coconut oil", "500 ml", "200 ml",
            "1 litre", "5 litre", "peti", "box", "dozen", "darjan"]


def enabled() -> bool:
    return bool(config.SARVAM_API_KEY)


def _headers() -> dict:
    return {"api-subscription-key": config.SARVAM_API_KEY}


def stt(audio: bytes, filename: str = "turn.webm", content_type: str = "audio/webm") -> dict | None:
    if not enabled():
        return None
    started = time.perf_counter()
    models = [config.SARVAM_STT_MODEL] + (["saaras:v3"] if config.SARVAM_STT_MODEL != "saaras:v3" else [])
    for model in models:
        data = {"model": model, "mode": "codemix", "language_code": "unknown"}
        if model == "saaras:v4":
            data["keyterms"] = json.dumps(KEYTERMS)
        try:
            resp = _client.post(f"{BASE}/speech-to-text", headers=_headers(), data=data,
                                files={"file": (filename, audio, content_type.split(";")[0])})
            resp.raise_for_status()
            body = resp.json()
            return {"transcript": (body.get("transcript") or "").strip(), "language": body.get("language_code"),
                    "ms": int((time.perf_counter() - started) * 1000)}
        except (httpx.HTTPError, ValueError) as e:
            log.warning("STT failed with %s: %s", model, e)
    return None


def tts(text: str, lang: str) -> dict | None:
    if not enabled() or lang not in i18n.TTS_LANGS:
        return None
    model = config.TTS_MODEL_BY_LANG.get(lang, config.SARVAM_TTS_MODEL)
    body = {"text": i18n.for_tts(text, lang)[:2500], "language_code": lang, "model": model}
    if model == "bulbul:v3":
        body["speaker"] = config.SARVAM_TTS_SPEAKER
    started = time.perf_counter()
    try:
        resp = _client.post(f"{BASE}/text-to-speech", headers=_headers(), json=body)
        resp.raise_for_status()
        audio = resp.json()["audios"][0]
    except (httpx.HTTPError, ValueError, KeyError, IndexError) as e:
        log.warning("TTS failed: %s", e)
        return None
    return {"audio": audio, "ms": int((time.perf_counter() - started) * 1000)}


def render_fillers() -> None:
    """Pre-render the short 'one moment' clips once per language."""
    if not enabled():
        return
    config.AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    for lang in sorted(i18n.TTS_LANGS):
        for i in (1, 2, 3):
            path = config.AUDIO_DIR / f"{lang}_{i}.wav"
            if path.exists():
                continue
            out = tts(i18n.t(lang, f"filler{i}"), lang)
            if not out:
                return
            path.write_bytes(base64.b64decode(out["audio"]))
