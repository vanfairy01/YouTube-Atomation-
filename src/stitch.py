
import os
import subprocess


def run_ffmpeg(command):

    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        raise RuntimeError(
            "FFmpeg Error:\n" + result.stderr[-3000:]
        )


def mux_audio_into_video(video_path, audio_path, out_path):

    os.makedirs(
        os.path.dirname(out_path) or ".",
        exist_ok=True
    )

    command = [
        "ffmpeg",
        "-y",
        "-i", video_path,
        "-i", audio_path,
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        out_path
    ]

    run_ffmpeg(command)

    return out_path


def concat_videos(video_paths, out_path):

    if not video_paths:
        raise ValueError("No video clips to combine")

    os.makedirs(
        os.path.dirname(out_path) or ".",
        exist_ok=True
    )

    list_file = os.path.join(
        os.path.dirname(out_path) or ".",
        "concat_list.txt"
    )

    with open(list_file, "w", encoding="utf-8") as file:

        for path in video_paths:

            absolute_path = os.path.abspath(path)

            safe_path = absolute_path.replace("'", "'\\''")

            file.write(f"file '{safe_path}'\n")

    command = [
        "ffmpeg",
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", list_file,
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        out_path
    ]

    run_ffmpeg(command)

    return out_path
