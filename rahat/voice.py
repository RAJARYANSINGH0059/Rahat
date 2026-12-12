"""Soundbox voice messages via Sarvam Bulbul TTS, with an offline replay cache.

Documented API (docs.sarvam.ai, text-to-speech/convert): POST https://api.sarvam.ai/text-to-speech,
header `api-subscription-key`, JSON {text (1-2500 chars), language_code (e.g. hi-IN), model (bulbul:v3), speaker}.
Response: {"audios": [<base64 wav>]}.
NOT TESTED LIVE in this repo (no API key was available while building). Replay mode needs no network.
Note: Sarvam's language list has no Bhojpuri/Maithili; use hi-IN for Bihar.
"""
import base64
import hashlib
import json
import os
import pathlib
import urllib.request

CACHE = pathlib.Path(__file__).resolve().parent.parent / "dashboard" / "audio"
URL = "https://api.sarvam.ai/text-to-speech"

MESSAGES = {
    "pause_contact": {
        "hi-IN": "आपके इलाके में आपदा का असर दिखा है। आपकी किस्त पर वसूली कॉल रोक दी गई है। राहत के बारे में जल्द बताया जाएगा।",
        "en-IN": "We see a disaster impact in your area. Recovery calls on your instalment are paused. We will tell you about relief options soon.",
    },
    "restart_credit": {
        "hi-IN": "आपकी दुकान की बिक्री सामान्य होने लगी है। चाहें तो छोटा नया लोन शुरू करने का विकल्प उपलब्ध है। फैसला आपका है।",
        "en-IN": "Your shop's sales are returning to normal. A small restart loan is available if you want it. The decision is yours.",
    },
}


class VoiceCacheMiss(Exception):
    pass


def _key(text, language_code, model, speaker):
    return hashlib.sha256(f"{model}|{speaker}|{language_code}|{text}".encode()).hexdigest()[:16]


def cache_path(text, language_code="hi-IN", model="bulbul:v3", speaker="shubh"):
    return CACHE / f"{_key(text, language_code, model, speaker)}.wav"


def synth(text, language_code="hi-IN", model="bulbul:v3", speaker="shubh", mode=None):
    """Return path to a WAV. mode 'replay' (default) reads the cache; 'live' calls Sarvam and fills the cache."""
    if not (1 <= len(text) <= 2500):
        raise ValueError("Sarvam TTS text must be 1-2500 characters")
    mode = mode or os.environ.get("RAHAT_VOICE_MODE", "replay")
    p = cache_path(text, language_code, model, speaker)
    if p.exists():
        return p
    if mode != "live":
        raise VoiceCacheMiss(f"no cached audio for this text ({p.name}); run with RAHAT_VOICE_MODE=live and SARVAM_API_KEY to render it")
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        raise RuntimeError("SARVAM_API_KEY not set")
    body = json.dumps(dict(text=text, language_code=language_code, model=model, speaker=speaker)).encode()
    req = urllib.request.Request(URL, data=body, headers={"api-subscription-key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        audio = base64.b64decode(json.loads(r.read())["audios"][0])
    CACHE.mkdir(parents=True, exist_ok=True)
    p.write_bytes(audio)
    return p


def render_all(mode="live"):
    """Pre-render every message in every language (run once with your own key, commit the audio)."""
    out = []
    for name, langs in MESSAGES.items():
        for lang, text in langs.items():
            out.append((name, lang, str(synth(text, lang, mode=mode))))
    return out


if __name__ == "__main__":
    for row in render_all():
        print(row)
