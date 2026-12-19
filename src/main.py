import os
import json
import wave
import argparse
import subprocess
import textwrap

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(".")
OUTPUT = ROOT / "output"
SCENES = ROOT / "scenes" / "story.json"
MODEL = ROOT / "models" / "hi_IN-pratham-medium.onnx"

W, H = 1080, 1920
FPS = 30


def run(command):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        raise RuntimeError(
            result.stderr[-3000:]
        )


def load_scenes():

    if not SCENES.exists():
        raise FileNotFoundError(
            "scenes/story.json not found"
        )

    with open(SCENES, encoding="utf-8") as f:
        data = json.load(f)

    scenes = data.get("scenes", [])

    if len(scenes) != 30:
        raise ValueError(
            f"Exactly 30 scenes required. Found {len(scenes)}"
        )

    for index, scene in enumerate(scenes, 1):

        scene["id"] = index

        if not scene.get("narration"):
            raise ValueError(
                f"Scene {index}: narration missing"
            )

        if not scene.get("title"):
            raise ValueError(
                f"Scene {index}: title missing"
            )

        if not scene.get("visual_note"):
            raise ValueError(
                f"Scene {index}: visual_note missing"
            )

    return data


def get_font(size):

    paths = [
        "/usr/share/fonts/truetype/noto/"
        "NotoSansDevanagari-Regular.ttf",

        "/usr/share/fonts/truetype/dejavu/"
        "DejaVuSans.ttf"
    ]

    for path in paths:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)

    return ImageFont.load_default()


def create_visual(scene, output_path):

    img = Image.new(
        "RGB",
        (W, H),
        (8, 13, 25)
    )

    draw = ImageDraw.Draw(img)

    # Cinematic background
    for y in range(H):

        ratio = y / H

        color = (
            int(8 + ratio * 7),
            int(14 + ratio * 9),
            int(27 + ratio * 15)
        )

        draw.line(
            (0, y, W, y),
            fill=color
        )

    # Blueprint grid
    for x in range(0, W, 90):
        draw.line(
            (x, 0, x, H),
            fill=(22, 43, 60),
            width=1
        )

    for y in range(0, H, 90):
        draw.line(
            (0, y, W, y),
            fill=(22, 43, 60),
            width=1
        )

    # Animated map-style route graphic
    points = [
        (120, 900),
        (280, 720),
        (440, 800),
        (610, 560),
        (790, 650),
        (940, 420)
    ]

    draw.line(
        points,
        fill=(30, 180, 220),
        width=7
    )

    for x, y in points:

        draw.ellipse(
            (x-12, y-12, x+12, y+12),
            fill=(65, 220, 255)
        )

    # Header
    draw.text(
        (70, 160),
        "CINEMATIC DOCUMENTARY",
        font=get_font(34),
        fill=(90, 205, 230)
    )

    draw.text(
        (70, 260),
        f"SCENE {scene['id']:02d} / 30",
        font=get_font(32),
        fill=(190, 205, 220)
    )

    # Title
    title = scene["title"]

    wrapped_title = textwrap.fill(
        title,
        width=19
    )

    draw.multiline_text(
        (70, 1120),
        wrapped_title,
        font=get_font(78),
        fill=(245, 248, 255),
        spacing=24
    )

    # Visual description
    note = scene["visual_note"]

    draw.multiline_text(
        (75, 1450),
        textwrap.fill(note, width=32),
        font=get_font(36),
        fill=(150, 190, 210),
        spacing=15
    )

    draw.line(
        (70, 1740, 1010, 1740),
        fill=(40, 170, 210),
        width=4
    )

    draw.text(
        (70, 1780),
        "HISTORY • GEOGRAPHY • EXPLAINED",
        font=get_font(26),
        fill=(120, 170, 190)
    )

    img.save(
        output_path,
        quality=95
    )


def make_voice(text, output_path):

    if not MODEL.exists():
        raise FileNotFoundError(
            "Hindi Piper voice model missing"
        )

    run([
        "python",
        "-m",
        "piper",
        "-m",
        str(MODEL),
        "-f",
        str(output_path),
        "--",
        text
    ])

    with wave.open(str(output_path), "rb") as audio:

        duration = (
            audio.getnframes() /
            audio.getframerate()
        )

    if duration > 10:
        print(
            f"Warning: Scene narration is "
            f"{duration:.1f} seconds"
        )


def make_clip(image, audio, output):

    command = [
        "ffmpeg",
        "-y",

        "-loop", "1",
        "-framerate", str(FPS),
        "-i", str(image),

        "-i", str(audio),

        "-filter_complex",

        (
            "[0:v]"
            "zoompan="
            "z='min(zoom+0.0005,1.12)':"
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
    ]

    run(command)


def combine(clips, output):

    list_path = OUTPUT / "concat.txt"

    with open(
        list_path,
        "w",
        encoding="utf-8"
    ) as f:

        for clip in clips:

            absolute_path = (
                str(clip.resolve())
                .replace("'", "'\\''")
            )

            f.write(
                f"file '{absolute_path}'\n"
            )

    run([
        "ffmpeg",
        "-y",

        "-f", "concat",
        "-safe", "0",

        "-i", str(list_path),

        "-c", "copy",

        str(output)
    ])


def main(topic):

    OUTPUT.mkdir(
        parents=True,
        exist_ok=True
    )

    data = load_scenes()

    clips = []

    print(
        "DOCUMENTARY TOPIC:",
        topic
    )

    for scene in data["scenes"]:

        sid = scene["id"]

        print(
            f"Processing scene {sid}/30"
        )

        image = OUTPUT / f"scene_{sid:02d}.png"

        audio = OUTPUT / f"scene_{sid:02d}.wav"

        clip = OUTPUT / f"scene_{sid:02d}.mp4"

        create_visual(
            scene,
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

        print(
            f"Scene {sid} completed"
        )

    final = OUTPUT / "final-documentary.mp4"

    combine(
        clips,
        final
    )

    print(
        "DOCUMENTARY COMPLETE:",
        final
    )


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--topic",
        required=True
    )

    args = parser.parse_args()

    main(args.topic)
