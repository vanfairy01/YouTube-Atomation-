
import argparse
import json
import os
import sys

from config import config
import script_generator
import tts_elevenlabs
import video_dahono
import stitch


def build_scenes(args):

    if args.scenes_json:

        if os.path.isfile(args.scenes_json):

            with open(
                args.scenes_json,
                "r",
                encoding="utf-8"
            ) as file:
                raw = file.read()

        else:
            raw = args.scenes_json

        return script_generator.load_scenes_from_json(raw)

    if not args.topic:
        raise ValueError("Please enter a documentary topic")

    return script_generator.generate_scenes_with_claude(
        topic=args.topic,
        num_scenes=args.num_scenes,
        style=args.style
    )


def run_pipeline(args):

    os.makedirs(config.OUTPUT_DIR, exist_ok=True)

    data = build_scenes(args)

    scenes = data["scenes"]

    print(f"Total scenes: {len(scenes)}")

    final_clips = []

    for scene in scenes:

        sid = scene["id"]

        print(f"\n========== SCENE {sid} ==========")

        audio_path = os.path.join(
            config.OUTPUT_DIR,
            f"scene_{sid}_audio.mp3"
        )

        raw_video_path = os.path.join(
            config.OUTPUT_DIR,
            f"scene_{sid}_raw.mp4"
        )

        final_scene_path = os.path.join(
            config.OUTPUT_DIR,
            f"scene_{sid}_final.mp4"
        )

        print("Generating Hindi voiceover...")

        tts_elevenlabs.generate_voiceover(
            scene["voiceover_hindi"],
            audio_path
        )

        print("Generating AI video...")

        video_dahono.generate_video_clip(
            scene["video_prompt"],
            config.SCENE_DURATION_SECONDS,
            raw_video_path
        )

        print("Combining audio and video...")

        stitch.mux_audio_into_video(
            raw_video_path,
            audio_path,
            final_scene_path
        )

        final_clips.append(final_scene_path)

        print(f"Scene {sid} completed!")

    final_path = os.path.join(
        config.OUTPUT_DIR,
        "final-video.mp4"
    )

    print("\nCombining all scenes...")

    stitch.concat_videos(
        final_clips,
        final_path
    )

    scenes_file = os.path.join(
        config.OUTPUT_DIR,
        "scenes_used.json"
    )

    with open(
        scenes_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("\n================================")
    print("DOCUMENTARY GENERATION COMPLETE")
    print(f"Final video: {final_path}")
    print("================================")

    return final_path


def parse_args():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--topic",
        default=""
    )

    parser.add_argument(
        "--num-scenes",
        type=int,
        default=30
    )

    parser.add_argument(
        "--style",
        default=(
            "Cinematic satellite map documentary, "
            "realistic geographical animation, "
            "4K vertical 9:16"
        )
    )

    parser.add_argument(
        "--scenes-json",
        default=""
    )

    return parser.parse_args()


if __name__ == "__main__":

    try:
        arguments = parse_args()
        run_pipeline(arguments)

    except Exception as error:

        print(
            f"\nAUTOMATION FAILED: {error}",
            file=sys.stderr
        )

        sys.exit(1)
