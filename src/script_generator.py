
import json
import re

from config import config

SYSTEM_PROMPT = """
You are a professional cinematic documentary writer.

Create exactly the requested number of connected scenes.

Rules:
1. Every scene represents approximately 10 seconds.
2. Story must follow chronological order.
3. Hindi natural documentary male voiceover.
4. English cinematic AI video prompts.
5. Every video prompt must be under 850 characters.
6. No host or presenter.
7. No background music.
8. No sound effects.
9. No subtitles or unnecessary text.
10. Visuals must match the narration.
11. Maintain consistent visual style.
12. Use smooth cinematic camera movement.
13. Scenes must connect continuously.
14. Use realistic satellite maps when geographically relevant.
15. Vertical 9:16 composition, 4K quality.

Return ONLY valid JSON in this format:

{
  "scenes": [
    {
      "id": 1,
      "voiceover_hindi": "Hindi narration",
      "video_prompt": "English cinematic prompt"
    }
  ]
}
"""


def generate_scenes_with_claude(topic, num_scenes, style):

    config.require("ANTHROPIC_API_KEY")

    from anthropic import Anthropic

    client = Anthropic(
        api_key=config.ANTHROPIC_API_KEY
    )

    prompt = f"""
Documentary topic: {topic}

Number of scenes: {num_scenes}

Scene duration: 10 seconds.

Visual style: {style}

Total duration: {num_scenes * 10} seconds.

Each scene must contain:
- Natural Hindi male voiceover.
- English video generation prompt.
- Maximum 850 characters per video prompt.

Create a complete connected documentary.
"""

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=12000,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    result = "".join(
        block.text
        for block in response.content
        if block.type == "text"
    )

    result = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        result.strip(),
        flags=re.MULTILINE
    )

    data = json.loads(result)

    data["topic"] = topic
    data["style"] = style

    return validate_scenes(data)


def load_scenes_from_json(raw_json):

    data = json.loads(raw_json)

    if not isinstance(data.get("scenes"), list):
        raise ValueError("Invalid scenes JSON")

    return validate_scenes(data)


def validate_scenes(data):

    scenes = data.get("scenes", [])

    if not scenes:
        raise ValueError("No scenes found")

    for index, scene in enumerate(scenes, start=1):

        scene["id"] = index

        if not scene.get("voiceover_hindi"):
            raise ValueError(
                f"Scene {index}: Hindi voiceover missing"
            )

        if not scene.get("video_prompt"):
            raise ValueError(
                f"Scene {index}: Video prompt missing"
            )

        if len(scene["video_prompt"]) > config.MAX_PROMPT_CHARS:
            raise ValueError(
                f"Scene {index}: Prompt exceeds 850 characters"
            )

    return data
