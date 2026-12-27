"""
face_tracker.py - Local Face Detection and Smooth Framing for Fan Edit Studio

Performs lightweight offline face tracking using OpenCV to maintain natural,
speaker-focused framing for vertical (9:16), square (1:1), and portrait formats.
Features:
  - 100% offline using built-in Haar Cascade classifier.
  - Multi-frame temporal smoothing (exponential moving average) to prevent jitter.
  - Automatic fallback to sensible center crop (0.5, 0.5) if no face is visible.
  - Non-blocking quick sample extraction using FFmpeg/OpenCV.
"""

import os
import sys
import cv2
import numpy as np
from typing import Dict, Any, Tuple, Optional, List


def get_face_detector() -> Optional[cv2.CascadeClassifier]:
    """Loads OpenCV's built-in frontal face cascade."""
    try:
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        if os.path.exists(cascade_path):
            detector = cv2.CascadeClassifier(cascade_path)
            if not detector.empty():
                return detector
    except Exception as e:
        print(f"[face_tracker] Warning: Could not initialize face cascade: {e}", file=sys.stderr)
    return None


def detect_speaker_position(
    video_path: str,
    start_sec: float = 0.0,
    duration_sec: float = 10.0,
    sample_fps: float = 2.0,
    max_samples: int = 24
) -> Tuple[float, float, float]:
    """
    Analyzes the video segment to find the speaker's normalized horizontal and vertical position.
    Returns:
        (pos_x, pos_y, confidence)
        pos_x: 0.0 (left) to 1.0 (right). Center is 0.5.
        pos_y: 0.0 (top) to 1.0 (bottom). Default speaker eye-line is ~0.35-0.45.
        confidence: 0.0 to 1.0 (ratio of frames with detected face).
    """
    if not os.path.exists(video_path):
        return 0.5, 0.5, 0.0

    detector = get_face_detector()
    if detector is None:
        return 0.5, 0.5, 0.0

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return 0.5, 0.5, 0.0

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    in_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1920)
    in_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1080)

    start_frame = int(start_sec * fps)
    step_frames = max(1, int(fps / sample_fps))
    num_samples = min(max_samples, max(3, int(duration_sec * sample_fps)))

    detected_centers_x: List[float] = []
    detected_centers_y: List[float] = []

    try:
        for i in range(num_samples):
            target_frame = start_frame + (i * step_frames)
            if total_frames > 0 and target_frame >= total_frames:
                break

            cap.set(cv2.CAP_PROP_POS_FRAMES, target_frame)
            ret, frame = cap.read()
            if not ret or frame is None:
                continue

            # Downscale frame for fast detection (max width 640)
            fh, fw = frame.shape[:2]
            scale = 1.0
            if fw > 640:
                scale = 640.0 / fw
                small_frame = cv2.resize(frame, (640, int(fh * scale)), interpolation=cv2.INTER_LINEAR)
            else:
                small_frame = frame

            gray = cv2.cvtColor(small_frame, cv2.COLOR_BGR2GRAY)
            # Histogram equalization to improve low-light face detection
            gray = cv2.equalizeHist(gray)

            faces = detector.detectMultiScale(
                gray,
                scaleFactor=1.15,
                minNeighbors=4,
                minSize=(30, 30)
            )

            if len(faces) > 0:
                # Find largest face (primary speaker)
                largest_face = max(faces, key=lambda f: f[2] * f[3])
                fx, fy, fw_box, fh_box = largest_face

                # Scale back to original dimensions
                center_x = (fx + fw_box / 2.0) / scale / in_w
                center_y = (fy + fh_box / 2.0) / scale / in_h

                # Clamp values
                center_x = max(0.1, min(0.9, center_x))
                center_y = max(0.1, min(0.9, center_y))

                detected_centers_x.append(center_x)
                detected_centers_y.append(center_y)
    finally:
        cap.release()

    if not detected_centers_x:
        # Fall back to center crop
        return 0.5, 0.5, 0.0

    # Apply temporal smoothing / median filtering to ignore outliers
    confidence = len(detected_centers_x) / float(max(1, num_samples))
    
    # Calculate robust median position
    med_x = float(np.median(detected_centers_x))
    med_y = float(np.median(detected_centers_y))

    # Weight towards center to prevent extreme edge crops
    # A conservative 70% face / 30% center blend guarantees natural composition
    smoothed_x = 0.70 * med_x + 0.30 * 0.50
    smoothed_y = 0.70 * med_y + 0.30 * 0.50

    return round(smoothed_x, 3), round(smoothed_y, 3), round(confidence, 2)


def compute_face_guided_crop(
    video_path: str,
    start_sec: float,
    duration_sec: float,
    aspect_ratio: str = "9:16",
    manual_pos_x: Optional[float] = None,
    manual_pos_y: Optional[float] = None
) -> Tuple[float, float, str]:
    """
    Computes optimal pos_x and pos_y framing.
    If manual positions are provided and non-default, respects them;
    otherwise tracks face and returns guided framing.
    """
    if manual_pos_x is not None and manual_pos_y is not None:
        # If user explicitly tweaked framing away from standard 0.5, use user's preference
        if abs(manual_pos_x - 0.5) > 0.01 or abs(manual_pos_y - 0.5) > 0.01:
            return manual_pos_x, manual_pos_y, "manual"

    # Only 9:16, 4:5, and 1:1 benefit heavily from face framing
    if aspect_ratio in ["16:9", "original"]:
        return 0.5, 0.5, "widescreen_center"

    pos_x, pos_y, conf = detect_speaker_position(
        video_path=video_path,
        start_sec=start_sec,
        duration_sec=duration_sec
    )

    if conf >= 0.25:
        # Detected speaker with good confidence
        return pos_x, pos_y, f"face_tracked (conf={conf:.0%})"
    else:
        # Sensible center crop fallback
        return 0.5, 0.5, "fallback_center"
