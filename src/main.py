import os
import re
import json
import wave
import argparse
import subprocess
from pathlib import Path
from datetime import date, timedelta

import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

ROOT = Path(".")
OUTPUT = ROOT / "output"
ASSETS = ROOT / "assets"
SCENES = ROOT / "scenes" / "story.json"
MODEL = ROOT / "models" / "hi_IN-pratham-medium.onnx"

W, H = 1080, 1920
FPS = 30
DURATION = 10
SCENE_COUNT = 2

HEADERS = {
    "User-Agent": "DocumentaryVideoGenerator/1.0 (educational project)"
}

# Approximate coordinates for commonly used documentary topics.
PLACES = {
    "russia": (60, 100),
    "alaska": (64, -150),
    "america": (39, -98),
    "united states": (39, -98),
    "india": (22, 79),
    "andaman": (11.7, 92.7),
    "everest": (27.9, 86.9),
    "china": (35, 103),
    "japan": (36, 138),
    "france": (46, 2),
    "egypt": (26, 30),
    "canada": (56, -106),
}


def run(command):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr[-4000:])


def get_json(url, params):
    response = requests.get(
        url,
        params=params,
        headers=HEADERS,
        timeout=45
    )
    response.raise_for_status()
    return response.json()


def load_scenes():
    with open(SCENES, encoding="utf-8") as f:
        data = json.load(f)

    scenes = data.get("scenes", [])

    if len(scenes) != SCENE_COUNT:
        raise ValueError(
            f"Exactly 2 scenes required. Found {len(scenes)}"
        )

    for i, scene in enumerate(scenes, 1):
        scene["id"] = i
        for field in ("title", "narration", "visual_note"):
            if not scene.get(field):
                raise ValueError(
                    f"Scene {i}: {field} missing"
                )

    return scenes


def topic_coordinates(topic):
    key = topic.lower()

    for name, coordinates in PLACES.items():
        if name in key:
            return coordinates

    # Try location search for topics not in the local list.
    try:
        data = get_json(
            "https://nominatim.openstreetmap.org/search",
            {
                "q": topic,
                "format": "json",
                "limit": 1
            }
        )
        if data:
            return (
                float(data[0]["lat"]),
                float(data[0]["lon"])
            )
    except Exception as error:
        print("Location search warning:", error)

    print("Using world overview map.")
    return (25, 20)


def download_satellite(topic, destination):
    lat, lon = topic_coordinates(topic)

    # NASA GIBS true-colour satellite image.
    # A broad regional view is used for the documentary.
    lat_span = 18
    lon_span = 25

    bbox = (
        lon - lon_span,
        lat - lat_span,
        lon + lon_span,
        lat + lat_span
    )

    image_date = (date.today() - timedelta(days=5)).isoformat()

    params = {
        "SERVICE": "WMS",
        "VERSION": "1.1.1",
        "REQUEST": "GetMap",
        "LAYERS": "MODIS_Terra_CorrectedReflectance_TrueColor",
        "STYLES": "",
        "SRS": "EPSG:4326",
        "BBOX": ",".join(str(x) for x in bbox),
        "WIDTH": "1200",
        "HEIGHT": "1000",
        "FORMAT": "image/jpeg",
        "TIME": image_date
    }

    url = (
        "https://gibs.earthdata.nasa.gov/"
        "wms/epsg4326/best/wms.cgi"
    )

    try:
        response = requests.get(
            url,
            params=params,
            headers=HEADERS,
            timeout=90
        )
        response.raise_for_status()

        if not response.headers.get(
            "Content-Type", ""
        ).startswith("image/"):
            raise RuntimeError("NASA returned a non-image response")

        destination.write_bytes(response.content)

        with Image.open(destination) as image:
            image.verify()

        print("NASA satellite image downloaded.")

    except Exception as error:
        print("NASA image unavailable:", error)
        create_fallback_map(destination, topic)


def create_fallback_map(destination, topic):
    image = Image.new(
        "RGB",
        (1200, 1000),
        (10, 28, 40)
    )
    draw = ImageDraw.Draw(image)

    for x in range(0, 1200, 60):
        draw.line(
            (x, 0, x, 1000),
            fill=(30, 65, 75),
            width=1
        )

    for y in range(0, 1000, 60):
        draw.line(
            (0, y, 1200, y),
            fill=(30, 65, 75),
            width=1
        )

    draw.ellipse(
        (200, 200, 1000, 850),
        fill=(27, 75, 76),
        outline=(80, 180, 180),
        width=5
    )

    draw.text(
        (70, 80),
        "REGIONAL MAP UNAVAILABLE",
        fill="white"
    )

    draw.text(
        (70, 150),
        topic.upper()[:45],
        fill=(80, 220, 240)
    )

    image.save(destination)


def commons_search(query, destination):
    """Find a freely accessible Wikimedia Commons image."""
    try:
        data = get_json(
            "https://commons.wikimedia.org/w/api.php",
            {
                "action": "query",
                "generator": "search",
                "gsrsearch": query + " filetype:bitmap",
                "gsrnamespace": 6,
                "gsrlimit": 15,
                "prop": "imageinfo",
                "iiprop": "url",
                "iiurlwidth": 1200,
                "format": "json"
            }
        )

        pages = data.get("query", {}).get("pages", {})
        candidates = []

        for page in pages.values():
            info = page.get("imageinfo", [{}])[0]
            image_url = info.get("thumburl") or info.get("url")

            if image_url:
                candidates.append(image_url)

        for image_url in candidates:
            try:
                response = requests.get(
                    image_url,
                    headers=HEADERS,
                    timeout=45
                )
                response.raise_for_status()

                destination.write_bytes(response.content)

                with Image.open(destination) as image:
                    image.verify()

                print("Commons image downloaded:", query)
                return True

            except Exception:
                continue

    except Exception as error:
        print("Commons search warning:", error)

    return False


def get_font(size, hindi=False):
    candidates = []

    if hindi:
        candidates = [
            "/usr/share/fonts/truetype/noto/"
            "NotoSansDevanagari-Regular.ttf",
            "/usr/share/fonts/truetype/noto/"
            "NotoSansDevanagariUI-Regular.ttf"
        ]
    else:
        candidates = [
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        ]

    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)

    return ImageFont.load_default()


def cover_image(source, size):
    source = source.convert("RGB")
    sw, sh = source.size
    tw, th = size

    scale = max(tw / sw, th / sh)
    nw = int(sw * scale)
    nh = int(sh * scale)

    source = source.resize(
        (nw, nh),
        Image.Resampling.LANCZOS
    )

    left = (nw - tw) // 2
    top = (nh - th) // 2

    return source.crop(
        (left, top, left + tw, top + th)
    )


def create_scene_image(scene, satellite_path,
                       cartoon_path, history_path, output_path):

    sid = scene["id"]

    if sid == 1:
        # Scene 1: Satellite map.
        with Image.open(satellite_path) as source:
            img = cover_image(source, (W, H))

        img = ImageEnhance.Color(img).enhance(1.2)
        img = ImageEnhance.Contrast(img).enhance(1.15)

    else:
        # Scene 2: Historical image with cartoon panel.
        with Image.open(history_path) as source:
            img = cover_image(source, (W, H))

        img = ImageEnhance.Color(img).enhance(1.15)

        panel = Image.new(
            "RGBA",
            (W, 650),
            (5, 15, 27, 225)
        )

        with Image.open(cartoon_path) as source:
            cartoon = cover_image(source, (360, 430))

        panel.alpha_composite(
            cartoon.convert("RGBA"),
            (650, 120)
        )

        img = img.convert("RGBA")
        img.alpha_composite(panel, (0, 1150))
        img = img.convert("RGB")

    # Dark cinematic title panel.
    overlay = Image.new(
        "RGBA",
        (W, H),
        (0, 0, 0, 0)
    )
    draw = ImageDraw.Draw(overlay)

    draw.rectangle(
        (0, 0, W, 310),
        fill=(0, 0, 0, 155)
    )

    draw.rectangle(
        (0, 1370, W, H),
        fill=(0, 0, 0, 185)
    )

    img = img.convert("RGBA")
    img.alpha_composite(overlay)
    draw = ImageDraw.Draw(img)

    draw.text(
        (65, 100),
        "CINEMATIC HISTORY DOCUMENTARY",
        font=get_font(29),
        fill=(100, 225, 245)
    )

    draw.text(
        (65, 165),
        f"SCENE {sid:02d} / 02",
        font=get_font(27),
        fill=(230, 235, 240)
    )

    draw.text(
        (65, 1430),
        scene["title"][:55],
        font=get_font(65, hindi=True),
        fill=(255, 255, 255),
        stroke_width=2,
        stroke_fill=(0, 0, 0)
    )

    note = scene["visual_note"][:150]

    draw.multiline_text(
        (70, 1560),
        note,
        font=get_font(27),
        fill=(200, 220, 230),
        spacing=12
    )

    draw.text(
        (65, 1800),
        "HISTORY • GEOGRAPHY • EXPLAINED",
        font=get_font(24),
        fill=(100, 220, 235)
    )

    img.convert("RGB").save(output_path, quality=95)


def make_voice(text, output_path):
    if not MODEL.exists():
        raise FileNotFoundError(
            f"Hindi Piper voice model missing: {MODEL}"
        )

    run([
        "python", "-m", "piper",
        "-m", str(MODEL),
        "-f", str(output_path),
        "--", text
    ])

    with wave.open(str(output_path), "rb") as audio:
        duration = (
            audio.getnframes() /
            audio.getframerate()
        )

    if duration > DURATION:
        print(
            f"Warning: narration is {duration:.1f}s "
            "and will be trimmed to 10 seconds."
        )


def make_clip(image, audio, output):
    run([
        "ffmpeg", "-y",
        "-loop", "1",
        "-framerate", str(FPS),
        "-i", str(image),
        "-i", str(audio),
        "-filter_complex",
        (
            "[0:v]"
            "zoompan="
            "z='min(zoom+0.0007,1.18)':"
            "d=300:"
            "s=1080x1920:"
            "fps=30,"
            "format=yuv420p[v];"
            "[1:a]"
            "apad,"
            "atrim=0:10,"
            "asetpts=PTS-STARTPTS[a]"
        ),
        "-map", "[v]",
        "-map", "[a]",
        "-t", "10",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        str(output)
    ])


def combine(clips, output):
    list_path = OUTPUT / "concat.txt"

    with open(list_path, "w", encoding="utf-8") as f:
        for clip in clips:
            f.write(f"file '{clip.resolve()}'\n")

    run([
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(list_path),
        "-c", "copy",
        str(output)
    ])


def main(topic):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)

    scenes = load_scenes()

    print("TOPIC:", topic)
    print("DURATION: EXACTLY 20 SECONDS")

    satellite = ASSETS / "satellite.jpg"
    cartoon = ASSETS / "cartoon.jpg"
    history = ASSETS / "historical.jpg"

    download_satellite(topic, satellite)

    visual_query = scenes[1]["visual_note"]
    title_query = scenes[1]["title"]

    cartoon_found = commons_search(
        f"{topic} cartoon illustration",
        cartoon
    )

    if not cartoon_found:
        cartoon_found = commons_search(
            "historical cartoon illustration",
            cartoon
        )

    history_found = commons_search(
        f"{topic} {title_query} historical photograph",
        history
    )

    if not history_found:
        history_found = commons_search(
            f"{topic} historical photograph",
            history
        )

    if not cartoon_found:
        cartoon = satellite

    if not history_found:
        history = satellite

    clips = []

    for scene in scenes:
        sid = scene["id"]

        print(f"Processing scene {sid}/2")

        image = OUTPUT / f"scene_{sid:02d}.png"
        audio = OUTPUT / f"scene_{sid:02d}.wav"
        clip = OUTPUT / f"scene_{sid:02d}.mp4"

        create_scene_image(
            scene,
            satellite,
            cartoon,
            history,
            image
        )

        make_voice(
            scene["narration"],
            audio
        )

        make_clip(
            image,
            audio,
            clip
        )

        clips.append(clip)

    final = OUTPUT / "final-documentary.mp4"

    combine(clips, final)

    print("VIDEO COMPLETE:", final)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic", required=True)
    args = parser.parse_args()

    main(args.topic)
