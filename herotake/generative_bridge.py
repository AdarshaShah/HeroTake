"""
Generative Pickup & Transition Bridge (P2)
------------------------------------------
Bridges HeroTake project timelines with Gemini Omni 1.2 Flash (`gemini-omni-1.2-flash`)
to generate missing pickup B-roll or smooth first-and-last-frame transitions in the cloud
(720x1280 9:16 default) with zero Intel Iris Xe GPU load. Outputs strictly to <Project_Dir>/previews/.
"""

import os
import subprocess
import sys
import cv2

DEFAULT_OMNI_SCRIPT = os.path.join(
    os.path.expanduser("~"),
    ".gemini",
    "config",
    "plugins",
    "gemini-api",
    "skills",
    "gemini-omni-flash-api",
    "scripts",
    "video",
    "generate_video.py",
)


def extract_frame_png(video_path, time_sec, output_png):
    """Extracts a single PNG frame from video_path at time_sec."""
    if not video_path or not os.path.isfile(video_path):
        return None
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return None
    try:
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, float(time_sec)) * 1000.0)
        ok, frame = cap.read()
        if not ok or frame is None:
            return None
        os.makedirs(os.path.dirname(os.path.abspath(output_png)), exist_ok=True)
        cv2.imwrite(output_png, frame)
        return os.path.abspath(output_png)
    finally:
        cap.release()


def check_omni_readiness(omni_script=DEFAULT_OMNI_SCRIPT):
    """Checks whether GEMINI_API_KEY, google-genai, and the Omni Flash script are available."""
    has_key = bool(os.environ.get("GEMINI_API_KEY"))
    has_script = os.path.isfile(omni_script)
    try:
        import google.genai  # noqa: F401
        has_sdk = True
    except Exception:
        has_sdk = False
    return {
        "ready": has_key and has_script and has_sdk,
        "has_api_key": has_key,
        "has_google_genai": has_sdk,
        "has_omni_script": has_script,
        "omni_script": omni_script,
    }


def generate_pickup_or_transition(
    project_dir,
    prompt,
    output_name="pickup_transition.mp4",
    first_clip=None,
    first_time_sec=0.0,
    last_clip=None,
    last_time_sec=0.0,
    duration=3,
    aspect_ratio="9:16",
    resolution="720p",
    execute=True,
):
    """
    Prepares keyframes (if first_clip / last_clip are supplied) and invokes Gemini Omni 1.2 Flash
    to generate a 720p vertical pickup shot or transition into <Project_Dir>/previews/.
    """
    project_dir = os.path.abspath(project_dir)
    previews_dir = os.path.join(project_dir, "previews")
    os.makedirs(previews_dir, exist_ok=True)

    duration = max(3, min(10 if (first_clip and last_clip) else 15, int(duration)))
    out_video = os.path.join(previews_dir, output_name)

    first_png = None
    last_png = None
    if first_clip:
        first_png = extract_frame_png(first_clip, first_time_sec, os.path.join(previews_dir, "pickup_first.png"))
    if last_clip:
        last_png = extract_frame_png(last_clip, last_time_sec, os.path.join(previews_dir, "pickup_last.png"))

    readiness = check_omni_readiness()
    cmd = [
        sys.executable,
        readiness["omni_script"],
        prompt,
        "--aspect-ratio", aspect_ratio,
        "--resolution", resolution,
        "--duration", str(duration),
        "--output", out_video,
    ]
    if first_png:
        cmd.extend(["--first-frame", first_png])
    if last_png and first_png:
        cmd.extend(["--last-frame", last_png])

    if not execute or not readiness["ready"]:
        return {
            "status": "needs_setup" if not readiness["ready"] else "dry_run",
            "readiness": readiness,
            "first_frame": first_png,
            "last_frame": last_png,
            "planned_output": out_video,
            "command": cmd,
        }

    proc = subprocess.run(cmd, capture_output=True, text=True)
    return {
        "status": "ok" if proc.returncode == 0 and os.path.isfile(out_video) else "error",
        "output_video": out_video if os.path.isfile(out_video) else None,
        "first_frame": first_png,
        "last_frame": last_png,
        "returncode": proc.returncode,
        "stdout": proc.stdout[-1500:] if proc.stdout else "",
        "stderr": proc.stderr[-1500:] if proc.stderr else "",
    }
