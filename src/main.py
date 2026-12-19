import os
import re
import json
import wave
import argparse
import subprocess
import unicodedata
from pathlib import Path
from datetime import date, timedelta

import requests
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageOps

ROOT = Path(".")
OUTPUT = ROOT / "output"
ASSETS = ROOT / "assets"
SCENES = ROOT / "scenes" / "story.json"
MODEL = ROOT / "models" / "hi_IN-pratham-medium.onnx"

W, H = 1080, 1920
FPS = 30
SCENE_COUNT = 2
SCENE_DURATION = 10

HEADERS = {
    "User-Agent": "FreeHistoryDocumentary/1.0 (educational project)"
}

PLACES = {
    "russia": (60, 100),
    "rashi ya": (60, 100),
    "rashiyaa": (60, 100),
    "rashiya": (60, 100),
    "rasiya": (60, 100),
    "history of russia": (60, 100),
    "history of rashiya": (60, 100),
    "history of rashi ya": (60, 100),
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
    "canada": (56, -106)
}


def run(command):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr[-4000:])


def clean_topic(topic):
    value = unicodedata.normalize("NFKC", topic.lower())
    value = re.sub(r"[^a-z0-9 ]", " ", value)
    return " ".join(value.split())


def topic_coordinates(topic):
    key = clean_topic(topic)

    # Match the longest known phrase first.
    for name in sorted(PLACES, key=len, reverse=True):
        if name in key:
            print("Recognized location:", name)
            return PLACES[name]

    # Try online place search if no alias matches.
    try:
        response = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": topic,
                "format": "json",
                "limit": 1
            },
            headers=HEADERS,
            timeout=30
        )
        response.raise_for_status()
        results = response.json()

        if results:
            print("Location found online:", results[0]["display_name"])
            return (
                float(results[0]["lat"]),
                float(results[0]["lon"])
            )
    except Exception as error:
        print("Location search warning:", error)

    print("Location not recognized. Using world overview.")
    return (25, 20)


def load_scenes():
    with open(SCENES, encoding="utf-8") as file:
        data = json.load(file)

    scenes = data.get("scenes", [])

    if len(scenes) != SCENE_COUNT:
        raise ValueError(
            f"Exactly 2 scenes required. Found {len(scenes)}"
        )

    for index, scene in enumerate(scenes, 1):
        scene["id"] = index

        for field in ("title", "narration", "visual_note"):
            if not scene.get(field):
                raise ValueError(
                    f"Scene {index}: {field} missing"
                )

    return scenes


def valid_image(path):
    try:
        with Image.open(path) as image:
            image.verify()

        with Image.open(path) as image:
            image = image.convert("RGB")
            extrema = image.getextrema()

            # Reject completely black or almost empty images.
            if all(high < 12 for low, high in extrema):
                return False

            return image.width >= 200 and image.height >= 150

    except Exception:
        return False


def download_image(url, destination):
    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=60
        )
        response.raise_for_status()

        destination.write_bytes(response.content)

        if not valid_image(destination):
            destination.unlink(missing_ok=True)
            return False

        return True

    except Exception as error:
        print("Image download failed:", error)
        destination.unlink(missing_ok=True)
        return False


def commons_search(queries, destination):
    api = "https://commons.wikimedia.org/w/api.php"

    for query in queries:
        print("Searching Wikimedia:", query)

        try:
            response = requests.get(
                api,
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": query,
                    "gsrnamespace": 6,
                    "gsrlimit": 20,
                    "prop": "imageinfo",
                    "iiprop": "url|extmetadata",
                    "iiurlwidth": 1400,
                    "format": "json"
                },
                headers=HEADERS,
                timeout=45
            )
            response.raise_for_status()

            pages = response.json().get(
                "query", {}
            ).get("pages", {})

            candidates = []

            for page in pages.values():
                info = page.get("imageinfo", [{}])[0]
                metadata = info.get("extmetadata", {})

                image_url = (
                    info.get("thumburl")
                    or info.get("url")
                )

                if not image_url:
                    continue

                # Skip obvious non-image files.
                mime = info.get("mime", "")
                if mime and not mime.startswith("image/"):
                    continue

                candidates.append((
                    image_url,
                    page.get("title", ""),
                    metadata
                ))

            for image_url, title, metadata in candidates:
                if download_image(image_url, destination):
                    print("Downloaded:", title)

                    # Save attribution information.
                    attribution = {
                        "title": title,
                        "source": image_url,
                        "license": metadata.get(
                            "LicenseShortName", {}
                        ).get("value", "Check original file page"),
                        "artist": metadata.get(
                            "Artist", {}
                        ).get("value", "Not specified")
                    }

                    attribution_path = destination.with_suffix(
                        ".source.json"
                    )

                    attribution_path.write_text(
                        json.dumps(
                            attribution,
                            ensure_ascii=False,
                            indent=2
                        ),
                        encoding="utf-8"
                    )

                    return True

        except Exception as error:
            print("Wikimedia search warning:", error)

    return False


def download_satellite(topic, destination):
    lat, lon = topic_coordinates(topic)

    span_lat = 18
    span_lon = 25

    bbox = (
        lon - span_lon,
        lat - span_lat,
        lon + span_lon,
        lat + span_lat
    )

    endpoint = (
        "https://gibs.earthdata.nasa.gov/"
        "wms/epsg4326/best/wms.cgi"
    )

    for days_ago in (5, 10, 15, 20):
        image_date = (
            date.today() - timedelta(days=days_ago)
        ).isoformat()

        try:
            response = requests.get(
                endpoint,
                params={
                    "SERVICE": "WMS",
                    "VERSION": "1.1.1",
                    "REQUEST": "GetMap",
                    "LAYERS": (
                        "MODIS_Terra_CorrectedReflectance_TrueColor"
                    ),
                    "STYLES": "",
                    "SRS": "EPSG:4326",
                    "BBOX": ",".join(
                        str(value) for value in bbox
                    ),
                    "WIDTH": "1200",
                    "HEIGHT": "1000",
                    "FORMAT": "image/jpeg",
                    "TIME": image_date
                },
                headers=HEADERS,
                timeout=90
            )

            response.raise_for_status()
            destination.write_bytes(response.content)

            if valid_image(destination):
                print(
                    "NASA satellite image downloaded:",
                    image_date
                )
                return True

        except Exception as error:
            print("NASA date failed:", image_date, error)

    print("NASA imagery unavailable.")
    return False


def make_fallback_map(destination, topic):
    image = Image.new(
        "RGB",
        (1200, 1000),
        (16, 36, 48)
    )
    draw = ImageDraw.Draw(image)

    for x in range(0, 1200, 50):
        draw.line(
            (x, 0, x, 1000),
            fill=(35, 70, 78),
            width=1
        )

    for y in range(0, 1000, 50):
        draw.line(
            (0, y, 1200, y),
            fill=(35, 70, 78),
            width=1
        )

    draw.ellipse(
        (160, 140, 1040, 900),
        fill=(35, 90, 90),
        outline=(100, 200, 200),
        width=5
    )

    draw.text(
        (80, 80),
        "MAP DATA UNAVAILABLE",
        fill="white"
    )

    draw.text(
        (80, 140),
        topic.upper()[:50],
        fill=(100, 230, 245)
    )

    image.save(destination)


def get_font(size, hindi=False):
    if hindi:
        paths = [
            "/usr/share/fonts/truetype/noto/"
            "NotoSansDevanagari-Regular.ttf",
            "/usr/share/fonts/truetype/noto/"
            "NotoSansDevanagariUI-Regular.ttf"
        ]
    else:
        paths = [
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        ]

    for path in paths:
        if Path(path).exists():
            return ImageFont.truetype(path, size)

    return ImageFont.load_default()


def cover_image(source, size):
    source = source.convert("RGB")
    tw, th = size

    scale = max(
        tw / source.width,
        th / source.height
    )

    resized = source.resize(
        (
            int(source.width * scale),
            int(source.height * scale)
        ),
        Image.Resampling.LANCZOS
    )

    left = (resized.width - tw) // 2
    top = (resized.height - th) // 2

    return resized.crop(
        (left, top, left + tw, top + th)
    )


def make_map_visual(source, destination):
    with Image.open(source) as original:
        image = cover_image(original, (W, H))

    image = ImageEnhance.Color(image).enhance(1.25)
    image = ImageEnhance.Contrast(image).enhance(1.15)

    # Dark cinematic gradient overlay.
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    draw.rectangle(
        (0, 0, W, 330),
        fill=(0, 0, 0, 150)
    )

    draw.rectangle(
        (0, 1350, W, H),
        fill=(0, 0, 0, 185)
    )

    image = image.convert("RGBA")
    image.alpha_composite(overlay)

    image.convert("RGB").save(destination, quality=95)


def make_history_visual(history, cartoon, scene, destination):
    with Image.open(history) as original:
        image = cover_image(original, (W, H))

    image = ImageEnhance.Color(image).enhance(1.2)

    # Cartoon image appears in a visible framed inset.
    with Image.open(cartoon) as original:
        character = cover_image(original, (420, 470))

    character = ImageOps.expand(
        character,
        border=8,
        fill=(230, 190, 105)
    )

    image.paste(character, (590, 790))

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    draw.rectangle(
        (0, 0, W, 300),
        fill=(0, 0, 0, 145)
    )

    draw.rectangle(
        (0, 1370, W, H),
        fill=(0, 0, 0, 190)
    )

    image = image.convert("RGBA")
    image.alpha_composite(overlay)

    image.convert("RGB").save(destination, quality=95)


def add_text_to_map(scene, image_path, output_path):
    with Image.open(image_path) as original:
        image = original.convert("RGBA")

    draw = ImageDraw.Draw(image)

    draw.text(
        (60, 100),
        "SATELLITE DOCUMENTARY",
        font=get_font(28),
        fill=(100, 225, 245)
    )

    draw.text(
        (60, 170),
        "SCENE 01 / 02",
        font=get_font(28),
        fill=(255, 255, 255)
    )

    draw.text(
        (60, 1430),
        scene["title"],
        font=get_font(65, hindi=True),
        fill=(255, 255, 255),
        stroke_width=2,
        stroke_fill=(0, 0, 0)
    )

    draw.text(
        (60, 1740),
        "HISTORY • GEOGRAPHY • EXPLAINED",
        font=get_font(24),
        fill=(100, 220, 240)
    )

    image.convert("RGB").save(output_path, quality=95)


def add_text_to_history(scene, image_path, output_path):
    with Image.open(image_path) as original:
        image = original.convert("RGBA")

    draw = ImageDraw.Draw(image)

    draw.text(
        (60, 100),
        "HISTORICAL DOCUMENTARY",
        font=get_font(28),
        fill=(100, 225, 245)
    )

    draw.text(
        (60, 170),
        "SCENE 02 / 02",
        font=get_font(28),
        fill=(255, 255, 255)
    )

    draw.text(
        (60, 1430),
        scene["title"],
        font=get_font(65, hindi=True),
        fill=(255, 255, 255),
        stroke_width=2,
        stroke_fill=(0, 0, 0)
    )

    draw.text(
        (60, 1740),
        "HISTORY • PEOPLE • EVENTS",
        font=get_font(24),
        fill=(100, 220, 240)
    )

    image.convert("RGB").save(output_path, quality=95)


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

    print(f"Voice duration: {duration:.1f} seconds")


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

    with open(list_path, "w", encoding="utf-8") as file:
        for clip in clips:
            file.write(f"file '{clip.resolve()}'\n")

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

    satellite_ok = download_satellite(
        topic,
        satellite
    )

    if not satellite_ok:
        make_fallback_map(satellite, topic)

    # Use the topic and scene-specific titles for relevant searches.
    cartoon_queries = [
        f"{topic} historical illustration",
        f"{topic} cartoon illustration",
        "historical cartoon character illustration"
    ]

    history_queries = [
        f"{topic} historical photograph",
        f"{topic} historical people photograph",
        f"{topic} historical building photograph"
    ]

    cartoon_ok = commons_search(
        cartoon_queries,
        cartoon
    )

    history_ok = commons_search(
        history_queries,
        history
    )

    if not cartoon_ok:
        print("Cartoon image unavailable; using illustrated fallback.")
        make_fallback_map(cartoon, "CARTOON ASSET UNAVAILABLE")

    if not history_ok:
        print("Historical photo unavailable; using satellite image.")
        history = satellite

    print("Satellite asset:", satellite_ok)
    print("Cartoon asset:", cartoon_ok)
    print("Historical asset:", history_ok)

    clips = []

    for scene in scenes:
        sid = scene["id"]

        print(f"Processing scene {sid}/2")

        raw_image = OUTPUT / f"raw_{sid:02d}.jpg"
        image = OUTPUT / f"scene_{sid:02d}.png"
        audio = OUTPUT / f"scene_{sid:02d}.wav"
        clip = OUTPUT / f"scene_{sid:02d}.mp4"

        if sid == 1:
            make_map_visual(
                satellite,
                raw_image
            )
            add_text_to_map(
                scene,
                raw_image,
                image
            )
        else:
            make_history_visual(
                history,
                cartoon,
                scene,
                raw_image
            )
            add_text_to_history(
                scene,
                raw_image,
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
    print("TOTAL DURATION: 20 SECONDS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic", required=True)
    args = parser.parse_args()

    main(args.topic)
