import requests
from pathlib import Path

from settings import Settings


def transcribe_audio(audio_file):
    settings = Settings.from_env()

    if not settings.groq_api_key:
        raise RuntimeError("Groq API key is missing")

    audio_path = Path(audio_file)

    if not audio_path.exists():
        raise FileNotFoundError(audio_path)

    url = "https://api.groq.com/openai/v1/audio/transcriptions"

    headers = {
        "Authorization": f"Bearer {settings.groq_api_key}"
    }

    data = {
        "model": "whisper-large-v3",
        "language": "en",
        "response_format": "json",
        "temperature": "0",
        "prompt": (
            "The speaker uses spoken English and may have a Kenyan accent. "
            "Transcribe the words faithfully without translating or "
            "paraphrasing. Preserve names, abbreviations and technical "
            "terms, including Jarvis, AI and NIV."
        )
    }

    with audio_path.open("rb") as audio:
        audio_format = {
            ".m4a": "audio/mp4",
            ".wav": "audio/wav"
        }.get(audio_path.suffix.lower(), "application/octet-stream")

        files = {
            "file": (
                audio_path.name,
                audio,
                audio_format
            )
        }

        response = requests.post(
            url,
            headers=headers,
            data=data,
            files=files,
            timeout=120
        )

    if response.status_code != 200:
        raise RuntimeError(
            f"Groq transcription failed: {response.status_code} "
            f"{response.text[:500]}"
        )

    return response.json()["text"].strip()
