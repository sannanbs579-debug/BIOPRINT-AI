import csv
import os
import shutil
import sys

import cv2
import numpy as np

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from database import initialize_database, save_features

BASE_DIR = os.path.dirname(BACKEND_DIR)
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
BUNDLED_OUTPUT_FOLDER = os.path.join(BASE_DIR, "dataset", "processed_images")
OUTPUT_FOLDER = (
    "/tmp/bioprint/processed_images" if IS_VERCEL else BUNDLED_OUTPUT_FOLDER
)
CSV_PATH = os.path.join(OUTPUT_FOLDER, "nail_features.csv")

os.makedirs(OUTPUT_FOLDER, exist_ok=True)
if IS_VERCEL and not os.path.exists(CSV_PATH):
    bundled_csv = os.path.join(BUNDLED_OUTPUT_FOLDER, "nail_features.csv")
    if os.path.isfile(bundled_csv):
        shutil.copy2(bundled_csv, CSV_PATH)


def assess_region_quality(region):
    """Return basic non-clinical image quality notes for a cropped BGR region."""
    height, width = region.shape[:2]
    gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
    mean_luma = float(np.mean(gray))
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    warnings = []
    if width < 15 or height < 15:
        warnings.append("Selected region is very small; select a larger nail area for more stable averages.")
    if mean_luma < 45:
        warnings.append("Image region appears dark; better lighting may improve colour consistency.")
    elif mean_luma > 235:
        warnings.append("Image region appears overexposed; glare may affect colour readings.")
    if sharpness < 25:
        warnings.append("Image region appears slightly blurry.")

    return {
        "roi_width": int(width),
        "roi_height": int(height),
        "mean_luminance": round(mean_luma, 1),
        "sharpness_score": round(sharpness, 1),
        "warnings": warnings,
    }


def process_image(image_path, roi):
    """Process an uploaded nail image using a selected region.

    Args:
        image_path: Absolute path to the uploaded image file.
        roi: Tuple/list of ``(x, y, width, height)`` in pixel coordinates.

    Returns:
        Dict with rounded ``B``, ``G``, ``R``, ``H``, ``S``, ``V``,
        ``cropped_image`` path, and ``quality`` metadata.
    """
    if not os.path.exists(image_path):
        raise FileNotFoundError("Uploaded image was not found.")

    image = cv2.imread(image_path)
    if image is None:
        raise ValueError("Unable to read the uploaded image. The file may be corrupt.")

    if roi is None or len(roi) != 4:
        raise ValueError("Please select the nail region first.")

    x, y, width, height = map(int, roi)
    image_height, image_width = image.shape[:2]

    if (
        x < 0
        or y < 0
        or width <= 0
        or height <= 0
        or x + width > image_width
        or y + height > image_height
    ):
        raise ValueError("Selected nail region is outside the image bounds.")

    if width < 4 or height < 4:
        raise ValueError("Selected nail region is too small (minimum 4x4 pixels).")

    nail = image[y:y + height, x:x + width]
    if nail.size == 0:
        raise ValueError("Selected nail region is empty.")

    hsv = cv2.cvtColor(nail, cv2.COLOR_BGR2HSV)
    average_bgr = np.mean(nail, axis=(0, 1))
    average_hsv = np.mean(hsv, axis=(0, 1))

    b, g, r = map(float, average_bgr)
    h, s, v = map(float, average_hsv)
    features = [b, g, r, h, s, v]

    output_image = os.path.join(OUTPUT_FOLDER, "nail_cropped.jpg")
    if not cv2.imwrite(output_image, nail):
        raise IOError("Could not save the cropped image.")

    file_exists = os.path.exists(CSV_PATH) and os.path.getsize(CSV_PATH) > 0
    with open(CSV_PATH, "a", newline="") as file:
        writer = csv.writer(file)
        if not file_exists:
            writer.writerow(["B", "G", "R", "H", "S", "V"])
        writer.writerow(features)

    initialize_database()
    save_features(*features)

    quality = assess_region_quality(nail)

    return {
        "B": round(b, 2),
        "G": round(g, 2),
        "R": round(r, 2),
        "H": round(h, 2),
        "S": round(s, 2),
        "V": round(v, 2),
        "cropped_image": output_image,
        "quality": quality,
    }
