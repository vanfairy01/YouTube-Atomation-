import os
import json
import wave
import argparse
import subprocess
import textwrap
import glob

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(".")
OUTPUT = ROOT / "output"
SCENES = ROOT / "scenes" / "story.json"
MODEL = ROOT / "models" / "hi_IN-pratham-medium.onnx"

W, H = 1080, 1920
FPS = 30
SCENE_COUNT = 2
SCENE_DURATION = 10


def run(command):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr[-4000:])


def load_scenes():
    with open(SCENES, encoding="utf-8") as f:
        data = json.load(f)

    scenes = data.get("scenes", [])

    if len(scenes) != SCENE_COUNT:
        raise ValueError(
            f"Exactly {SCENE_COUNT} scenes required. "
            f"Found {len(scenes)}"
        )

    for i, scene in enumerate(scenes, 1):
        for field in ("title", "narration", "visual_note"):
            if not scene.get(field):
                raise ValueError(
                    f"Scene {i}: {field} missing"
                )
        scene["id"] = i

    return data


def find_font(patterns, size):
    for pattern in patterns:
        matches = glob.glob(pattern, recursive=True)
        if matches:
            try:
                return ImageFont.truetype(matches[0], size)
            except Exception:
                pass
    return ImageFont.load_default()


def hindi_font(size):
    return find_font([
        "/usr/share/fonts/**/*Devanagari*Regular*.ttf",
        "/usr/share/fonts/**/*Devanagari*.ttf"
    ], size)


def english_font(size):
    return find_font([
        "/usr/share/fonts/**/*NotoSans-Regular.ttf",
        "/usr/share/fonts/**/*DejaVuSans.ttf"
    ], size)


def draw_background(draw):
    for y in range(H):
        p = y / H
        color = (
            int(5 + p * 5),
            int(13 + p * 12),
            int(27 + p * 18)
        )
        draw.line((0, y, W, y), fill=color)

    for x in range(0, W, 90):
        draw.line(
            (x, 0, x, H),
            fill=(19, 42, 57),
            width=1
        )

    for y in range(0, H, 90):
        draw.line(
            (0, y, W, y),
            fill=(19, 42, 57),
            width=1
        )


def draw_map(draw, scene_id):
    # Stylized Eurasia land silhouette.
    # This is an illustrative map graphic, not satellite imagery.
    land = [
        (80, 650), (145, 570), (240, 535),
        (300, 465), (390, 490), (445, 430),
        (520, 455), (570, 405), (650, 445),
        (710, 410), (770, 460), (850, 430),
        (925, 500), (1000, 520), (960, 600),
        (890, 640), (850, 720), (760, 700),
        (700, 770), (610, 740), (540, 790),
        (460, 745), (380, 790), (300, 735),
        (220, 760), (150, 710)
    ]

    draw.polygon(
        land,
        fill=(32, 67, 75),
        outline=(91, 167, 170)
    )

    # Russia region highlighted.
    if scene_id == 1:
        region = [
            (330, 520), (430, 475), (520, 470),
            (610, 450), (700, 460), (790, 475),
            (875, 510), (850, 575), (740, 590),
            (650, 570), (560, 600), (470, 575),
            (380, 590)
        ]
    else:
        region = [
            (270, 510), (390, 465), (520, 455),
            (650, 435), (780, 455), (900, 500),
            (940, 570), (850, 625), (720, 615),
            (600, 650), (470, 620), (350, 640),
            (260, 590)
        ]

    draw.polygon(
        region,
        fill=(26, 112, 132),
        outline=(80, 225, 240)
    )

    # Border and exploration routes.
    routes = [
        [(350, 570), (460, 530), (580, 545),
         (690, 510), (810, 540), (900, 555)],
        [(400, 600), (500, 650), (630, 620),
         (750, 660), (850, 610)]
    ]

    route = routes[scene_id - 1]

    draw.line(
        route,
        fill=(255, 190, 85),
        width=5
    )

    for x, y in route:
        draw.ellipse(
            (x-9, y-9, x+9, y+9),
            fill=(255, 220, 130),
            outline=(255, 255, 255),
            width=2
        )

    # Coordinate markers.
    for x, y, label in [
        (170, 500, "EUROPE"),
        (690, 390, "RUSSIA"),
        (870, 700, "ASIA")
    ]:
        draw.ellipse(
            (x-5, y-5, x+5, y+5),
            fill=(100, 225, 240)
        )
        draw.text(
            (x+12, y-20),
            label,
            font=english_font(20),
            fill=(180, 220, 225)
        )


def create_visual(scene, output_path):
    img = Image.new(
        "RGB",
        (W, H),
        (5, 13, 25)
    )

    draw = ImageDraw.Draw(img)
    draw_background(draw)

    # Header
    draw.text(
        (65, 130),
        "HISTORY DOCUMENTARY",
        font=english_font( thirty := 30),
        fill=(80, 220, 235)
    )

    draw.text(
        (65, 190),
        f"SCENE {scene['id']:02d} / 02",
        font=english_font(28),
        fill=(180, 205, 215)
    )

    draw.line(
        (65, 250, 1015, 250),
        fill=(50, 150, 175),
        width=3
    )

    # Main map
    draw_map(draw, scene["id"])

    # Map section label
    draw.text(
        (65, 900),
        "GEOGRAPHICAL EXPANSION",
        font=english_font(25),
        fill=(90, 210, 225)
    )

    # Hindi title
    title_font = hindi_font( seventy := 70)
    title_lines = textwrap.wrap(
        scene["title"],
        width=17
    )

    draw.multiline_text(
        (65, 1030),
        "\n".join(title_lines),
        font=title_font,
        fill=(250, 252, 255),
        spacing=22
    )

    # English visual note, to avoid broken Hindi glyphs.
    draw.rounded_rectangle(
        (55, 1390, 1025, 1640),
        radius=22,
        fill=(12, 30, 45),
        outline=(40, 125, 145),
        width=2
    )

    note = scene["visual_note"]
    draw.multiline_text(
        (85, 1450),
        textwrap.fill(note, width=43),
        font=english_font(29),
        fill=(175, 205, 215),
        spacing=18
    )

    draw.text(
        (65, 1740),
        "HISTORY  •  MAPS  •  EXPLAINED",
        font=english_font(25),
        fill=(110, 180, 195)
    )

    img = img.filter(ImageFilter.GaussianBlur(0.15))
    img.save(output_path, quality=95)


def make_voice(text, output_path):
    if not MODEL.exists():
        raise FileNotFoundError(
            f"Hindi voice model missing: {MODEL}"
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

    if duration > SCENE_DURATION:
        print(
            f"WARNING: narration is {duration:.1f}s; "
            "it will be trimmed to 10 seconds."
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
            "z='min(zoom+0.0005,1.10)':"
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
            f.write(
                f"file '{clip.resolve()}'\n"
            )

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

    data = load_scenes()
    clips = []

    print("TOPIC:", topic)
    print("TOTAL DURATION: 20 SECONDS")

    for scene in data["scenes"]:
        sid = scene["id"]

        print(f"Processing scene {sid}/2")

        image = OUTPUT / f"scene_{sid:02d}.png"
        audio = OUTPUT / f"scene_{sid:02d}.wav"
        clip = OUTPUT / f"scene_{sid:02d}.mp4"

        create_visual(scene, image)
        make_voice(scene["narration"], audio)
        make_clip(image, audio, clip)

        clips.append(clip)

    final = OUTPUT / "final-documentary.mp4"
    combine(clips, final)

    print("VIDEO COMPLETE:", final)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic", required=True)
    args = parser.parse_args()

    main(args.topic)
