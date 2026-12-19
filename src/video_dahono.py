
import os
import time
import requests

from config import config


def get_headers():
    return {
        "Authorization": f"Bearer {config.DAHONO_API_KEY}",
        "Content-Type": "application/json"
    }


def submit_job(prompt, duration_seconds):

    config.require(
        "DAHONO_API_KEY",
        "DAHONO_BASE_URL"
    )

    url = f"{config.DAHONO_BASE_URL}/api/v1/videos"

    payload = {
        "model": os.getenv("DAHONO_VIDEO_MODEL", "default"),
        "prompt": prompt,
        "duration": duration_seconds
    }

    response = requests.post(
        url,
        headers=get_headers(),
        json=payload,
        timeout=90
    )

    if response.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"Dahono submission failed: "
            f"{response.status_code} {response.text[:500]}"
        )

    data = response.json()

    job_id = (
        data.get("id")
        or data.get("job_id")
        or data.get("generation_id")
    )

    if not job_id:
        raise RuntimeError(
            f"Job ID missing in response: {data}"
        )

    return str(job_id)


def poll_job(job_id, timeout_seconds=900):

    url = (
        f"{config.DAHONO_BASE_URL}/api/v1/videos/{job_id}"
    )

    start = time.monotonic()

    while time.monotonic() - start < timeout_seconds:

        response = requests.get(
            url,
            headers=get_headers(),
            timeout=45
        )

        response.raise_for_status()

        data = response.json()

        status = str(data.get("status", "")).lower()

        if status in ("completed", "succeeded", "success"):
            return data

        if status in ("failed", "error", "cancelled"):
            raise RuntimeError(
                f"Dahono generation failed: {data}"
            )

        time.sleep(10)

    raise TimeoutError(
        f"Video generation timed out: {job_id}"
    )


def download_result(job_data, job_id, out_path):

    video_url = (
        job_data.get("video_url")
        or job_data.get("url")
    )

    if not video_url:
        urls = job_data.get("urls", [])

        if urls:
            video_url = urls[0]

    if not video_url:
        video_url = (
            f"{config.DAHONO_BASE_URL}"
            f"/api/v1/videos/{job_id}/content"
        )

    headers = get_headers()

    if video_url.startswith("http") and (
        not video_url.startswith(config.DAHONO_BASE_URL)
    ):
        headers = {}

    response = requests.get(
        video_url,
        headers=headers,
        timeout=180
    )

    response.raise_for_status()

    if not response.content.startswith(b"\x00\x00\x00"):
        if len(response.content) < 1000:
            raise RuntimeError("Downloaded video is too small")

    os.makedirs(
        os.path.dirname(out_path) or ".",
        exist_ok=True
    )

    with open(out_path, "wb") as video:
        video.write(response.content)

    return out_path


def generate_video_clip(prompt, duration_seconds, out_path):

    job_id = submit_job(
        prompt,
        duration_seconds
    )

    print(f"Dahono Job ID: {job_id}")

    result = poll_job(job_id)

    return download_result(
        result,
        job_id,
        out_path
    )
