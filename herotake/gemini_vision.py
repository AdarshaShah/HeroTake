import os
import json
import cv2
import base64
import numpy as np

def sample_clip_keyframes(video_path, num_samples=None, fps_sample=4.0, max_samples=24):
    """
    Extracts keyframe images from a video clip defaulting to 4 FPS (250ms cadence).
    Returns a list of OpenCV BGR images and timestamps.
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return [], []
        
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    duration = total_frames / fps
    
    if total_frames <= 0:
        cap.release()
        return [], []
        
    if num_samples is None:
        target_count = int(round(duration * fps_sample))
        actual_samples = min(max_samples, max(4, target_count))
    else:
        actual_samples = num_samples

    indices = np.linspace(0, max(0, total_frames - 1), actual_samples, dtype=int)
    frames = []
    timestamps = []
    
    for idx in indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if ret and frame is not None:
            frames.append(frame)
            timestamps.append(round(idx / fps, 2))
            
    cap.release()
    return frames, timestamps

def analyze_clip_with_gemini(video_path, metadata=None):
    """
    Multimodal Gemini AI Vision Analysis.
    Sends sample keyframes to Gemini to extract semantic tags, visual climax points,
    narrative role, and cinematic trim recommendations.
    
    Gracefully falls back if GEMINI_API_KEY is not set.
    """
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        return {
            "source": "fallback_cv",
            "scene_type": "travel_scene",
            "subject_tags": ["landscape", "outdoors"],
            "camera_motion": "pan",
            "aesthetic_assessment": "Standard travel clip",
            "hero_climax_timestamp": None,
            "recommended_trim": None
        }

    frames, timestamps = sample_clip_keyframes(video_path, num_samples=4)
    if not frames:
        return None
        
    encoded_images = []
    for f in frames:
        small = cv2.resize(f, (640, 360))
        _, buf = cv2.imencode('.jpg', small, [cv2.IMWRITE_JPEG_QUALITY, 85])
        b64 = base64.b64encode(buf.tobytes()).decode('utf-8')
        encoded_images.append(b64)
        
    prompt = f"""You are an expert film director and video editor analyzing keyframes extracted from the video file: {os.path.basename(video_path)}.
Keyframe Timestamps (seconds): {timestamps}

Analyze the visual content, depth of field, camera movement, subject composition, and emotional appeal across these keyframes.

Respond strictly with a valid JSON object matching this structure:
{{
  "scene_type": "<e.g., waterfall_hero_reveal, river_stream, mountain_panorama, travel_portrait, driving_broll>",
  "subject_tags": ["tag1", "tag2"],
  "camera_motion": "<e.g., tilt_up_reveal, slow_pan, shaky_handheld, static>",
  "aesthetic_score": <numeric 1-100>,
  "hero_climax_timestamp": <seconds where hero reveal or action peaks, e.g. 7.5>,
  "cinematic_quality": "<description of visual depth, focus, lighting, and bokeh>",
  "recommended_trim_start": <start_time_seconds>,
  "recommended_trim_end": <end_time_seconds>
}}
"""

    try:
        try:
            from google import genai
            client = genai.Client(api_key=api_key)
            
            contents = [prompt]
            for img_b64 in encoded_images:
                contents.append({
                    "inline_data": {
                        "mime_type": "image/jpeg",
                        "data": img_b64
                    }
                })
                
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=contents
            )
            text_out = response.text
        except ImportError:
            import urllib.request
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
            parts = [{"text": prompt}]
            for img_b64 in encoded_images:
                parts.append({
                    "inline_data": {
                        "mime_type": "image/jpeg",
                        "data": img_b64
                    }
                })
            req_data = json.dumps({"contents": [{"parts": parts}]}).encode('utf-8')
            req = urllib.request.Request(url, data=req_data, headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                text_out = result['candidates'][0]['content']['parts'][0]['text']

        import re
        json_match = re.search(r'\{.*\}', text_out, re.DOTALL)
        if json_match:
            data = json.loads(json_match.group(0))
            data['source'] = 'gemini_vision_api'
            return data
            
    except Exception as e:
        print(f"[Gemini Vision API] Warning: Failed to query Gemini API ({e}). Falling back to CV.")
        
    return {
        "source": "fallback_cv",
        "scene_type": "travel_scene",
        "subject_tags": ["outdoors"],
        "camera_motion": "pan",
        "aesthetic_score": 75,
        "hero_climax_timestamp": None,
        "recommended_trim_start": None,
        "recommended_trim_end": None
    }
