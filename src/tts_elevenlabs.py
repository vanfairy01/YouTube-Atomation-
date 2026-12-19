
import os
import requests

from config import config


def generate_voiceover(text, out_path):

    config.require(
        "ELEVENLABS_API_KEY",
        "ELEVENLABS_VOICE_ID"
    )

    url = (
        "https://api.elevenlabs.io/v1/text-to-speech/"
        + config.ELEVENLABS_VOICE_ID
    )

    headers = {
        "xi-api-key": config.ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg"
    }

    payload = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.45,
            "similarity_boost": 0.80,
            "style": 0.25,
            "use_speaker_boost": True
        }
    }

    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=180
    )

    if response.status_code != 200:
        raise RuntimeError(
            f"ElevenLabs Error: {response.status_code} "
            f"{response.text[:500]}"
        )

    os.makedirs(
        os.path.dirname(out_path) or ".",
        exist_ok=True
    )

    with open(out_path, "wb") as audio:
        audio.write(response.content)

    return out_path
