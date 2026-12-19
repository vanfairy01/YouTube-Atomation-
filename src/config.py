
import os


class Config:
    ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
    ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "")

    DAHONO_API_KEY = os.getenv("DAHONO_API_KEY", "")
    DAHONO_BASE_URL = os.getenv("DAHONO_BASE_URL", "").rstrip("/")

    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

    OUTPUT_DIR = os.getenv("OUTPUT_DIR", "output")

    SCENE_DURATION_SECONDS = 10
    MAX_PROMPT_CHARS = 850
    DEFAULT_SCENES = 30

    def require(self, *names):
        missing = [
            name for name in names
            if not getattr(self, name, "")
        ]

        if missing:
            raise RuntimeError(
                "Missing GitHub Secrets: " + ", ".join(missing)
            )


config = Config()
