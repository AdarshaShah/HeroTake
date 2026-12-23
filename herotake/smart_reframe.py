"""
Subject-Aware 9:16 Smart Reframe (P2)
-------------------------------------
Computes subject/face center-of-mass for horizontal (16:9) clips when conforming
to 9:16 vertical timelines. Uses OpenCV Haar face detection with Sobel gradient
saliency fallback so food, couple reactions, and landscapes stay centered without
black bars on Intel Iris Xe hardware.
"""

import os
import cv2
import numpy as np

_FACE_CASCADE = None


def _get_face_cascade():
    global _FACE_CASCADE
    if _FACE_CASCADE is None:
        xml_path = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        if os.path.isfile(xml_path):
            _FACE_CASCADE = cv2.CascadeClassifier(xml_path)
        else:
            _FACE_CASCADE = False
    return _FACE_CASCADE if _FACE_CASCADE is not False else None


def _frame_subject_center_x(frame_bgr):
    """Returns normalized subject X center in [0.0, 1.0] for a single BGR frame."""
    h, w = frame_bgr.shape[:2]
    if w <= 0 or h <= 0:
        return 0.5

    target_w = 320
    scale = target_w / float(w)
    small = cv2.resize(frame_bgr, (target_w, max(1, int(h * scale))))
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

    cascade = _get_face_cascade()
    if cascade is not None:
        faces = cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=4, minSize=(24, 24))
        if len(faces) > 0:
            weights = np.array([fw * fh for (_, _, fw, fh) in faces], dtype=np.float32)
            centers = np.array([(fx + fw * 0.5) / float(target_w) for (fx, _, fw, _) in faces], dtype=np.float32)
            return float(np.clip(np.sum(centers * weights) / np.sum(weights), 0.15, 0.85))

    # Fallback: Sobel gradient saliency center-of-mass
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.sqrt(gx * gx + gy * gy)
    col_energy = np.sum(mag, axis=0)
    total = float(np.sum(col_energy))
    if total <= 1e-6:
        return 0.5
    xs = np.linspace(0.0, 1.0, len(col_energy), dtype=np.float32)
    cx = float(np.sum(xs * col_energy) / total)
    return float(np.clip(cx, 0.2, 0.8))


def estimate_subject_center_x(clip_path, start_sec=0.0, end_sec=2.0, sample_count=3):
    """
    Samples frames across [start_sec, end_sec] and returns:
    {"needs_reframe": bool, "src_width": int, "src_height": int, "center_x": float}
    """
    if not clip_path or not os.path.isfile(clip_path):
        return {"needs_reframe": False, "src_width": 0, "src_height": 0, "center_x": 0.5}

    cap = cv2.VideoCapture(clip_path)
    if not cap.isOpened():
        return {"needs_reframe": False, "src_width": 0, "src_height": 0, "center_x": 0.5}

    try:
        src_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        src_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        if src_w <= src_h or src_h <= 0:
            return {"needs_reframe": False, "src_width": src_w, "src_height": src_h, "center_x": 0.5}

        timestamps = np.linspace(max(0.0, start_sec), max(start_sec + 0.1, end_sec), max(1, sample_count))
        centers = []
        for ts in timestamps:
            cap.set(cv2.CAP_PROP_POS_MSEC, float(ts) * 1000.0)
            ok, frame = cap.read()
            if ok and frame is not None:
                centers.append(_frame_subject_center_x(frame))

        cx = float(np.median(centers)) if centers else 0.5
        return {
            "needs_reframe": True,
            "src_width": src_w,
            "src_height": src_h,
            "center_x": round(cx, 3),
        }
    finally:
        cap.release()


def compute_reframe_transform(center_x, timeline_width=720, timeline_height=1280, src_width=1920, src_height=1080):
    """
    Computes FCPXML adjust-transform dict (scale + horizontal position) to fill a
    vertical frame without black bars while centering the tracked subject.
    """
    if src_width <= src_height or src_height <= 0:
        return {"position": "0 0", "anchor": "0 0", "scale": "1 1"}

    src_aspect = src_width / float(src_height)
    tl_aspect = timeline_width / float(timeline_height)
    fill_scale = round(max(1.0, src_aspect / max(0.1, tl_aspect)), 3)

    # Max safe horizontal pan in FCPXML coordinate units (percentage of frame height)
    max_pan = max(0.0, (fill_scale - 1.0) * 40.0)
    offset_norm = (0.5 - float(center_x)) * 2.0  # -1..+1
    pan_x = round(float(np.clip(offset_norm * max_pan, -max_pan, max_pan)), 2)

    return {
        "position": f"{pan_x} 0",
        "anchor": "0 0",
        "scale": f"{fill_scale} {fill_scale}",
        "reframe_center_x": round(float(center_x), 3),
    }


def apply_smart_reframe_to_segments(segments, aspect="9:16", timeline_res="720p"):
    """
    Enriches horizontal segments with subject-aware transform dicts when aspect == '9:16'.
    Preserves any existing segment transform (e.g., pattern interrupt punch-in).
    """
    if aspect != "9:16" or not segments:
        return segments

    tl_w, tl_h = (1080, 1920) if timeline_res == "1080p" else (720, 1280)
    reframed_count = 0

    for seg in segments:
        if seg.get("transform"):
            continue
        clip_path = seg.get("clip_path")
        info = estimate_subject_center_x(
            clip_path,
            start_sec=float(seg.get("start_sec", 0.0)),
            end_sec=float(seg.get("end_sec", 2.0)),
        )
        if info["needs_reframe"]:
            tf = compute_reframe_transform(
                info["center_x"],
                timeline_width=tl_w,
                timeline_height=tl_h,
                src_width=info["src_width"],
                src_height=info["src_height"],
            )
            seg["transform"] = {
                "position": tf["position"],
                "anchor": tf["anchor"],
                "scale": tf["scale"],
            }
            seg["reframe_center_x"] = tf["reframe_center_x"]
            reframed_count += 1

    return segments
