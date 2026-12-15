import csv
import os
import shutil
import sys

import cv2
import numpy as np

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from database import save_capillary_analysis

BASE_DIR = os.path.dirname(BACKEND_DIR)
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
BUNDLED_OUTPUT_FOLDER = os.path.join(BASE_DIR, "dataset", "processed_images")
OUTPUT_FOLDER = (
    "/tmp/bioprint/processed_images" if IS_VERCEL else BUNDLED_OUTPUT_FOLDER
)
CSV_PATH = os.path.join(OUTPUT_FOLDER, "capillary_features.csv")

os.makedirs(OUTPUT_FOLDER, exist_ok=True)
if IS_VERCEL and not os.path.exists(CSV_PATH):
    bundled_csv = os.path.join(BUNDLED_OUTPUT_FOLDER, "capillary_features.csv")
    if os.path.isfile(bundled_csv):
        shutil.copy2(bundled_csv, CSV_PATH)


def get_video_info(video_path):
    """Validate a video file and extract basic stream metadata."""
    if not os.path.isfile(video_path):
        raise FileNotFoundError("Video file not found.")

    if os.path.getsize(video_path) == 0:
        raise ValueError("Video file is empty (0 bytes).")

    video = cv2.VideoCapture(video_path)
    if not video.isOpened():
        video.release()
        raise ValueError("Unable to open video. The codec or container may be unsupported.")

    try:
        fps = float(video.get(cv2.CAP_PROP_FPS))
        frames = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))
    finally:
        video.release()

    if width <= 0 or height <= 0:
        raise ValueError("Invalid video frame dimensions.")
    if fps <= 0 or fps > 240:
        fps = 30.0  # Safe fallback for containers omitting FPS metadata

    duration = round(frames / fps, 2) if frames > 0 else 0.0

    return {
        "fps": round(fps, 2),
        "frame_count": frames,
        "width": width,
        "height": height,
        "duration_seconds": duration,
    }


def extract_preview_frame(video_path, preview_path):
    """Extract the first readable frame from a video as a JPEG preview."""
    info = get_video_info(video_path)
    video = cv2.VideoCapture(video_path)
    if not video.isOpened():
        raise ValueError("Unable to open video.")
    try:
        success, frame = video.read()
    finally:
        video.release()

    if not success or frame is None:
        raise ValueError("Could not read a valid frame from the uploaded video.")

    if not cv2.imwrite(preview_path, frame):
        raise IOError("Could not save video preview image.")

    return info


def analyze_capillary_video(video_path, roi, save_to_db=True):
    """Extract time-series BGR and HSV averages from a selected ROI in a video."""
    info = get_video_info(video_path)

    if roi is None or len(roi) != 4:
        raise ValueError("Please select the region of interest first.")

    x, y, width, height = map(int, roi)
    if x < 0 or y < 0 or width <= 0 or height <= 0:
        raise ValueError("Invalid selected region.")

    if x + width > info["width"] or y + height > info["height"]:
        raise ValueError("Selected region is outside the video frame.")

    if width < 4 or height < 4:
        raise ValueError("Selected region is too small (minimum 4x4 pixels).")

    video = cv2.VideoCapture(video_path)
    if not video.isOpened():
        raise ValueError("Unable to open video for analysis.")

    results = []
    frame_index = 0
    sample_interval = max(1, int(info["fps"] / 5))

    try:
        while True:
            success, frame = video.read()
            if not success or frame is None:
                break

            if frame_index % sample_interval == 0:
                region = frame[y:y + height, x:x + width]
                if region.size == 0:
                    raise ValueError("Selected region is empty.")

                hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
                b, g, r = np.mean(region, axis=(0, 1))
                h, s, v = np.mean(hsv, axis=(0, 1))

                results.append({
                    "time_seconds": round(frame_index / info["fps"], 3),
                    "B": round(float(b), 2),
                    "G": round(float(g), 2),
                    "R": round(float(r), 2),
                    "H": round(float(h), 2),
                    "S": round(float(s), 2),
                    "V": round(float(v), 2),
                })

            frame_index += 1
    finally:
        video.release()

    if not results:
        raise ValueError("No video frames were analysed.")

    if info["frame_count"] <= 0:
        info["frame_count"] = frame_index
    if info["duration_seconds"] <= 0:
        info["duration_seconds"] = round(frame_index / info["fps"], 2)

    with open(CSV_PATH, "w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["time_seconds", "B", "G", "R", "H", "S", "V"],
        )
        writer.writeheader()
        writer.writerows(results)

    summary = {}
    for ch in ("B", "G", "R", "H", "S", "V"):
        vals = [row[ch] for row in results]
        summary[ch] = {
            "mean": round(float(np.mean(vals)), 2),
            "min": round(float(np.min(vals)), 2),
            "max": round(float(np.max(vals)), 2),
            "range": round(float(np.max(vals) - np.min(vals)), 2),
        }

    if save_to_db:
        save_capillary_analysis(
            video_filename=os.path.basename(video_path),
            fps=info["fps"],
            duration_seconds=info["duration_seconds"],
            frames_analysed=len(results),
            mean_b=summary["B"]["mean"],
            mean_g=summary["G"]["mean"],
            mean_r=summary["R"]["mean"],
            mean_h=summary["H"]["mean"],
            mean_s=summary["S"]["mean"],
            mean_v=summary["V"]["mean"],
            roi=(x, y, width, height),
        )

    return {
        "video_info": info,
        "frames_analysed": len(results),
        "results": results,
        "summary": summary,
        "csv_path": CSV_PATH,
    }
