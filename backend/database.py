import csv
import math
import os
import shutil
import sqlite3

# Project paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))

BUNDLED_DATABASE_PATH = os.path.join(BASE_DIR, "backend", "bioprint.db")
DATABASE_PATH = (
    "/tmp/bioprint/bioprint.db" if IS_VERCEL else BUNDLED_DATABASE_PATH
)

CSV_PATH = os.path.join(
    BASE_DIR,
    "dataset",
    "processed_images",
    "nail_features.csv",
)


def _ensure_writable_db_path(target):
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if (
        IS_VERCEL
        and target == DATABASE_PATH
        and not os.path.exists(target)
        and os.path.isfile(BUNDLED_DATABASE_PATH)
    ):
        shutil.copy2(BUNDLED_DATABASE_PATH, target)


def connect_database(db_path=None):
    """Connect to the BioPrint-AI SQLite database."""
    target = db_path or DATABASE_PATH
    _ensure_writable_db_path(target)
    return sqlite3.connect(target, timeout=10)


def initialize_database(db_path=None):
    """Create database tables safely without modifying existing records."""
    connection = connect_database(db_path)
    try:
        cursor = connection.cursor()

        # Existing nail features table (preserved as-is for backward compatibility)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS nail_features (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                B REAL NOT NULL,
                G REAL NOT NULL,
                R REAL NOT NULL,
                H REAL NOT NULL,
                S REAL NOT NULL,
                V REAL NOT NULL,
                label TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(B, G, R, H, S, V)
            )
        """)

        # Backward-compatible capillary video analysis history table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS capillary_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_filename TEXT NOT NULL,
                fps REAL NOT NULL,
                duration_seconds REAL NOT NULL,
                frames_analysed INTEGER NOT NULL,
                mean_b REAL NOT NULL,
                mean_g REAL NOT NULL,
                mean_r REAL NOT NULL,
                mean_h REAL NOT NULL,
                mean_s REAL NOT NULL,
                mean_v REAL NOT NULL,
                roi_x INTEGER NOT NULL,
                roi_y INTEGER NOT NULL,
                roi_w INTEGER NOT NULL,
                roi_h INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Backward-compatible live hardware sensor snapshot table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sensor_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                heart_rate REAL,
                finger_detected INTEGER NOT NULL DEFAULT 0,
                temperature_c REAL,
                spo2 REAL,
                source TEXT NOT NULL DEFAULT 'ESP32_LIVE',
                notes TEXT,
                recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.commit()
    finally:
        connection.close()


def _validate_finite_floats(values):
    cleaned = []
    for val in values:
        num = float(val)
        if not math.isfinite(num):
            raise ValueError("Feature values must be finite numbers.")
        cleaned.append(num)
    return cleaned


def save_features(b, g, r, h, s, v, label=None, db_path=None):
    """Save one nail image's BGR/HSV features in the database."""
    values = _validate_finite_floats([b, g, r, h, s, v])
    clean_label = label.strip() if isinstance(label, str) and label.strip() else None

    initialize_database(db_path)
    connection = connect_database(db_path)
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT OR IGNORE INTO nail_features
            (B, G, R, H, S, V, label)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (*values, clean_label),
        )
        connection.commit()
        return cursor.rowcount > 0
    finally:
        connection.close()


def save_capillary_analysis(
    video_filename,
    fps,
    duration_seconds,
    frames_analysed,
    mean_b,
    mean_g,
    mean_r,
    mean_h,
    mean_s,
    mean_v,
    roi,
    db_path=None,
):
    """Save a summary record for a completed capillary video analysis."""
    if not video_filename or not isinstance(video_filename, str):
        raise ValueError("video_filename is required.")
    roi_x, roi_y, roi_w, roi_h = map(int, roi)
    numeric = _validate_finite_floats(
        [fps, duration_seconds, mean_b, mean_g, mean_r, mean_h, mean_s, mean_v]
    )

    initialize_database(db_path)
    connection = connect_database(db_path)
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO capillary_analyses (
                video_filename, fps, duration_seconds, frames_analysed,
                mean_b, mean_g, mean_r, mean_h, mean_s, mean_v,
                roi_x, roi_y, roi_w, roi_h
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                os.path.basename(video_filename),
                numeric[0],
                numeric[1],
                int(frames_analysed),
                numeric[2],
                numeric[3],
                numeric[4],
                numeric[5],
                numeric[6],
                numeric[7],
                roi_x,
                roi_y,
                roi_w,
                roi_h,
            ),
        )
        connection.commit()
        return cursor.lastrowid
    finally:
        connection.close()


def save_sensor_record(
    heart_rate=None,
    finger_detected=False,
    temperature_c=None,
    spo2=None,
    source="ESP32_LIVE",
    notes=None,
    db_path=None,
):
    """Save a timestamped live ESP32 sensor snapshot."""
    if heart_rate is not None:
        heart_rate = round(float(heart_rate), 1)
        if not math.isfinite(heart_rate) or heart_rate <= 0:
            heart_rate = None
    if temperature_c is not None:
        temperature_c = round(float(temperature_c), 2)
        if not math.isfinite(temperature_c):
            temperature_c = None
    if spo2 is not None:
        spo2 = round(float(spo2), 1)
        if not math.isfinite(spo2):
            spo2 = None
    if heart_rate is None and temperature_c is None and spo2 is None:
        raise ValueError("Cannot save an empty sensor snapshot.")

    clean_source = (source or "ESP32_LIVE").strip()[:40]
    clean_notes = notes.strip()[:250] if isinstance(notes, str) and notes.strip() else None

    initialize_database(db_path)
    connection = connect_database(db_path)
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO sensor_records
            (heart_rate, finger_detected, temperature_c, spo2, source, notes)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                heart_rate,
                1 if finger_detected else 0,
                temperature_c,
                spo2,
                clean_source,
                clean_notes,
            ),
        )
        connection.commit()
        return cursor.lastrowid
    finally:
        connection.close()


def import_csv(db_path=None):
    """Import feature records from the CSV file."""
    if not os.path.exists(CSV_PATH):
        print("CSV file not found:", CSV_PATH)
        return

    with open(CSV_PATH, "r", newline="") as file:
        reader = csv.DictReader(file)
        required = ["B", "G", "R", "H", "S", "V"]

        if not reader.fieldnames or not all(
            column in reader.fieldnames for column in required
        ):
            print("CSV is missing required columns.")
            return

        count = 0
        for row in reader:
            try:
                values = [float(row[column]) for column in required]
                save_features(*values, db_path=db_path)
                count += 1
            except (ValueError, TypeError):
                print("Skipping invalid CSV row:", row)

    print("CSV import completed. Rows checked:", count)


def get_all_records(db_path=None):
    """Retrieve all saved nail feature records."""
    initialize_database(db_path)
    connection = connect_database(db_path)
    try:
        cursor = connection.cursor()
        cursor.execute("""
            SELECT * FROM nail_features
            ORDER BY id
        """)
        return cursor.fetchall()
    finally:
        connection.close()


def get_capillary_analyses(db_path=None):
    """Retrieve saved capillary video analysis history."""
    initialize_database(db_path)
    connection = connect_database(db_path)
    try:
        cursor = connection.cursor()
        cursor.execute("""
            SELECT id, video_filename, fps, duration_seconds, frames_analysed,
                   mean_b, mean_g, mean_r, mean_h, mean_s, mean_v,
                   roi_x, roi_y, roi_w, roi_h, created_at
            FROM capillary_analyses
            ORDER BY id DESC
        """)
        return cursor.fetchall()
    finally:
        connection.close()


def get_sensor_records(db_path=None):
    """Retrieve saved timestamped hardware sensor snapshots."""
    initialize_database(db_path)
    connection = connect_database(db_path)
    try:
        cursor = connection.cursor()
        cursor.execute("""
            SELECT id, heart_rate, finger_detected, temperature_c, spo2,
                   source, notes, recorded_at
            FROM sensor_records
            ORDER BY id DESC
        """)
        return cursor.fetchall()
    finally:
        connection.close()


if __name__ == "__main__":
    initialize_database()
    print("\nImporting nail image features...")
    import_csv()
    records = get_all_records()
    print("\nTotal database records:", len(records))
    print("\nBioPrint-AI database module completed!")
