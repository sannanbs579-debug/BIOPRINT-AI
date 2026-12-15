import atexit
import csv
import os
import shutil
import sys
import time
import uuid

import cv2
from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from werkzeug.utils import secure_filename

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from capillary_analysis import analyze_capillary_video, extract_preview_frame, get_video_info
from database import (
    get_all_records,
    get_capillary_analyses,
    get_sensor_records,
    initialize_database,
    save_sensor_record,
)
from image_processing import process_image
from live_sensor import get_sensor_manager
from ml_model import get_ml_status

# =====================================
# BIOPRINT-AI CONFIGURATION
# =====================================

BASE_DIR = os.path.dirname(BACKEND_DIR)
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))

BUNDLED_UPLOAD_FOLDER = os.path.join(BASE_DIR, "dataset", "nail_images")
BUNDLED_OUTPUT_FOLDER = os.path.join(BASE_DIR, "dataset", "processed_images")
BUNDLED_CAPILLARY_FOLDER = os.path.join(BASE_DIR, "dataset", "capillary_videos")

if IS_VERCEL:
    UPLOAD_FOLDER = "/tmp/bioprint/nail_images"
    OUTPUT_FOLDER = "/tmp/bioprint/processed_images"
    CAPILLARY_FOLDER = "/tmp/bioprint/capillary_videos"
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    os.makedirs(CAPILLARY_FOLDER, exist_ok=True)
    for _src_dir, _dst_dir in (
        (BUNDLED_OUTPUT_FOLDER, OUTPUT_FOLDER),
        (BUNDLED_UPLOAD_FOLDER, UPLOAD_FOLDER),
    ):
        if os.path.isdir(_src_dir):
            for _name in os.listdir(_src_dir):
                _src_file = os.path.join(_src_dir, _name)
                _dst_file = os.path.join(_dst_dir, _name)
                if os.path.isfile(_src_file) and not os.path.exists(_dst_file):
                    shutil.copy2(_src_file, _dst_file)
else:
    UPLOAD_FOLDER = BUNDLED_UPLOAD_FOLDER
    OUTPUT_FOLDER = BUNDLED_OUTPUT_FOLDER
    CAPILLARY_FOLDER = BUNDLED_CAPILLARY_FOLDER
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    os.makedirs(CAPILLARY_FOLDER, exist_ok=True)

app = Flask(
    __name__,
    template_folder=os.path.join(BACKEND_DIR, "templates"),
    static_folder=os.path.join(BACKEND_DIR, "static"),
)
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024

ALLOWED_IMAGES = {"jpg", "jpeg", "png"}
ALLOWED_VIDEOS = {"mp4", "mov", "avi"}

# Ensure database schema exists on import without modifying existing rows.
initialize_database()


def allowed_file(filename, extensions):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in extensions


def render_error(title, message, status_code=400, active_page=""):
    return (
        render_template(
            "error.html",
            title=title,
            message=message,
            active_page=active_page,
        ),
        status_code,
    )


def _load_demo_csv(filename, value_column):
    csv_path = os.path.join(OUTPUT_FOLDER, filename)
    if not os.path.isfile(csv_path):
        return None, (
            f"Demo CSV '{filename}' not found. Run: python3 backend/sensor_processing.py",
            404,
        )

    rows = []
    try:
        with open(csv_path, "r", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                rows.append({
                    "reading": int(row["Reading"]),
                    "value": float(row[value_column]),
                })
    except (ValueError, KeyError, OSError) as exc:
        return None, (f"Could not read demo data ({filename}): {exc}", 400)

    if not rows:
        return None, ("No readings available in demo CSV.", 404)

    return rows, None


@app.context_processor
def inject_sensor_summary():
    manager = get_sensor_manager()
    return {"sensor_summary": manager.get_snapshot(include_history=False)}


# =====================================
# DASHBOARD & LIVE HARDWARE MONITORING
# =====================================


@app.route("/")
def home():
    records = get_all_records() or []
    ml_summary = get_ml_status()
    return render_template(
        "index.html",
        active_page="dashboard",
        record_count=len(records),
        ml_summary=ml_summary,
    )


@app.route("/live")
def live_monitoring():
    manager = get_sensor_manager()
    return render_template(
        "live.html",
        active_page="live",
        initial=manager.get_snapshot(include_history=True),
    )


@app.after_request
def add_sensor_cors_headers(response):
    """Allow Vercel-hosted /live page to read local loopback sensor bridge."""
    if request.path.startswith("/api/live-sensor") or request.path == "/health":
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Private-Network"] = "true"
    return response


@app.route("/api/live-sensor", methods=["GET", "OPTIONS"])
def api_live_sensor():
    if request.method == "OPTIONS":
        return ("", 204)
    manager = get_sensor_manager()
    return jsonify(manager.get_snapshot(include_history=True))


@app.route("/api/live-sensor/save", methods=["POST", "OPTIONS"])
def api_save_live_sensor():
    if request.method == "OPTIONS":
        return ("", 204)

    payload = request.get_json(silent=True)
    if isinstance(payload, dict) and payload.get("source") == "WEB_SERIAL":
        hr = payload.get("heart_rate")
        temp = payload.get("temperature")
        finger = bool(payload.get("finger_detected"))
        if hr is None and temp is None:
            return jsonify({"error": "No valid Web Serial readings to save."}), 400
        try:
            record_id = save_sensor_record(
                heart_rate=hr,
                finger_detected=finger,
                temperature_c=temp,
                spo2=payload.get("spo2"),
                source="WEB_SERIAL",
            )
            return jsonify({
                "saved": True,
                "id": record_id,
                "message": f"Saved Web Serial snapshot #{record_id} to Patient Records.",
            })
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400

    manager = get_sensor_manager()
    snapshot = manager.get_snapshot(include_history=False)

    if not snapshot["connected"]:
        return (
            jsonify({"error": "ESP32 is not connected. Cannot save live reading."}),
            400,
        )

    if snapshot["heart_rate"] is None and snapshot["temperature"] is None:
        return (
            jsonify({"error": "No valid sensor readings received yet to save."}),
            400,
        )

    try:
        record_id = save_sensor_record(
            heart_rate=snapshot["heart_rate"],
            finger_detected=snapshot["finger_detected"],
            temperature_c=snapshot["temperature"],
            spo2=snapshot["spo2"],
            source="ESP32_LIVE",
        )
        return jsonify({
            "saved": True,
            "id": record_id,
            "message": f"Saved live hardware snapshot #{record_id} to Patient Records.",
        })
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


# =====================================
# DEMO SENSOR MONITORING ROUTES
# =====================================


@app.route("/heart-rate")
def heart_rate():
    rows, error_resp = _load_demo_csv("heart_rate_demo.csv", "Heart_Rate_BPM")
    if error_resp:
        return render_error("Heart Rate Demo Unavailable", error_resp[0], error_resp[1], "heart_rate")

    values = [item["value"] for item in rows]
    return render_template(
        "sensor_demo.html",
        active_page="heart_rate",
        page_title="Heart Rate (Demo)",
        page_heading="❤️ Heart Rate Monitoring (Demo)",
        csv_name="heart_rate_demo.csv",
        unit="BPM",
        average_val=round(sum(values) / len(values), 1),
        min_val=round(min(values), 1),
        max_val=round(max(values), 1),
        rows=rows,
        chart_title="Simulated Heart Rate Trend",
        table_title="Simulated Heart Rate Readings",
        value_header="Heart Rate (BPM)",
        line_color="#dc2626",
        fill_color="rgba(220, 38, 38, 0.18)",
        decimals=0,
        show_live_spo2_unavailable=False,
    )


@app.route("/spo2")
def spo2():
    rows, error_resp = _load_demo_csv("spo2_demo.csv", "SpO2_Percent")
    if error_resp:
        return render_error("SpO2 Demo Unavailable", error_resp[0], error_resp[1], "spo2")

    values = [item["value"] for item in rows]
    return render_template(
        "sensor_demo.html",
        active_page="spo2",
        page_title="SpO2 Monitoring (Demo)",
        page_heading="🫁 SpO2 Monitoring (Demo)",
        csv_name="spo2_demo.csv",
        unit="%",
        average_val=round(sum(values) / len(values), 1),
        min_val=round(min(values), 1),
        max_val=round(max(values), 1),
        rows=rows,
        chart_title="Simulated SpO2 Trend",
        table_title="Simulated SpO2 Readings",
        value_header="SpO2 (%)",
        line_color="#2563eb",
        fill_color="rgba(37, 99, 235, 0.18)",
        decimals=1,
        show_live_spo2_unavailable=True,
    )


@app.route("/temperature")
def temperature():
    rows, error_resp = _load_demo_csv("temperature_demo.csv", "Temperature_C")
    if error_resp:
        return render_error("Temperature Demo Unavailable", error_resp[0], error_resp[1], "temperature")

    values = [item["value"] for item in rows]
    return render_template(
        "sensor_demo.html",
        active_page="temperature",
        page_title="Temperature Monitoring (Demo)",
        page_heading="🌡️ Temperature Monitoring (Demo)",
        csv_name="temperature_demo.csv",
        unit="°C",
        average_val=round(sum(values) / len(values), 1),
        min_val=round(min(values), 1),
        max_val=round(max(values), 1),
        rows=rows,
        chart_title="Simulated Temperature Trend",
        table_title="Simulated Temperature Readings",
        value_header="Temperature (°C)",
        line_color="#16a34a",
        fill_color="rgba(22, 163, 74, 0.20)",
        decimals=1,
        show_live_spo2_unavailable=False,
    )


# =====================================
# NAIL IMAGE UPLOAD & ANALYSIS
# =====================================


@app.route("/upload", methods=["POST"])
def upload():
    if "nail_image" not in request.files:
        return render_error("Upload Error", "No nail image file was provided.", 400, "nail")

    file = request.files["nail_image"]
    if not file.filename:
        return render_error("Upload Error", "Please choose an image file before uploading.", 400, "nail")

    if not allowed_file(file.filename, ALLOWED_IMAGES):
        return render_error(
            "Invalid Image Format",
            "Allowed formats are JPG, JPEG, and PNG.",
            400,
            "nail",
        )

    original_name = secure_filename(file.filename)
    if "." not in original_name:
        return render_error("Invalid Filename", "Uploaded filename has no valid extension.", 400, "nail")

    extension = original_name.rsplit(".", 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{extension}"
    saved_path = os.path.join(UPLOAD_FOLDER, filename)
    file.save(saved_path)

    # Verify the uploaded file is a readable image.
    img = cv2.imread(saved_path)
    if img is None or img.size == 0:
        if os.path.isfile(saved_path):
            os.remove(saved_path)
        return render_error(
            "Corrupt or Unreadable Image",
            "OpenCV could not decode the uploaded file as a valid image.",
            400,
            "nail",
        )

    return redirect(url_for("select_nail", filename=filename))


@app.route("/uploaded/<filename>")
def uploaded_file(filename):
    if os.path.basename(filename) != filename:
        return render_error("Invalid Filename", "Invalid file path requested.", 400)
    return send_from_directory(UPLOAD_FOLDER, filename)


@app.route("/select/<filename>")
def select_nail(filename):
    if os.path.basename(filename) != filename:
        return render_error("Invalid Filename", "Invalid file path requested.", 400, "nail")

    image_path = os.path.join(UPLOAD_FOLDER, filename)
    if not os.path.isfile(image_path):
        return render_error("Image Not Found", "The requested nail image does not exist.", 404, "nail")

    return render_template("nail_select.html", active_page="nail", filename=filename)


@app.route("/analyse", methods=["POST"])
def analyse():
    filename = request.form.get("filename", "")
    if not filename or os.path.basename(filename) != filename:
        return render_error("Invalid Filename", "Invalid image filename submitted.", 400, "nail")

    image_path = os.path.join(UPLOAD_FOLDER, filename)
    if not os.path.isfile(image_path):
        return render_error("Image Not Found", "Uploaded nail image was not found.", 404, "nail")

    try:
        x = int(request.form.get("x", ""))
        y = int(request.form.get("y", ""))
        width = int(request.form.get("width", ""))
        height = int(request.form.get("height", ""))

        features = process_image(image_path, (x, y, width, height))
        return render_template(
            "nail_result.html",
            active_page="nail",
            features=features,
            cache_buster=int(time.time() * 1000),
        )
    except (ValueError, OSError) as exc:
        return render_error("Image Analysis Error", str(exc), 400, "nail")


@app.route("/processed/<filename>")
def processed_file(filename):
    if os.path.basename(filename) != filename:
        return render_error("Invalid Filename", "Invalid processed file path.", 400)
    return send_from_directory(OUTPUT_FOLDER, filename)


# =====================================
# CAPILLARY VIDEO UPLOAD & ANALYSIS
# =====================================


@app.route("/capillary-upload", methods=["POST"])
def capillary_upload():
    if "capillary_video" not in request.files:
        return render_error("Upload Error", "No capillary video file was provided.", 400, "capillary")

    file = request.files["capillary_video"]
    if not file.filename:
        return render_error("Upload Error", "Please select a video file before uploading.", 400, "capillary")

    if not allowed_file(file.filename, ALLOWED_VIDEOS):
        return render_error(
            "Invalid Video Format",
            "Allowed video formats are MP4, MOV, and AVI.",
            400,
            "capillary",
        )

    original_name = secure_filename(file.filename)
    if "." not in original_name:
        return render_error("Invalid Filename", "Uploaded video filename has no valid extension.", 400, "capillary")

    extension = original_name.rsplit(".", 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{extension}"
    video_path = os.path.join(CAPILLARY_FOLDER, filename)
    file.save(video_path)

    # Validate the video immediately so corrupt/0-byte uploads are rejected cleanly.
    try:
        get_video_info(video_path)
    except (ValueError, OSError) as exc:
        if os.path.isfile(video_path):
            os.remove(video_path)
        return render_error("Corrupt or Unsupported Video", str(exc), 400, "capillary")

    return redirect(url_for("capillary_select", filename=filename))


@app.route("/capillary-select/<filename>")
def capillary_select(filename):
    if os.path.basename(filename) != filename:
        return render_error("Invalid Filename", "Invalid video filename.", 400, "capillary")

    video_path = os.path.join(CAPILLARY_FOLDER, filename)
    if not os.path.isfile(video_path):
        return render_error("Video Not Found", "The requested video file does not exist.", 404, "capillary")

    preview_filename = filename + ".jpg"
    preview_path = os.path.join(OUTPUT_FOLDER, preview_filename)
    try:
        extract_preview_frame(video_path, preview_path)
    except (ValueError, OSError) as exc:
        return render_error("Video Preview Error", str(exc), 400, "capillary")

    return render_template(
        "capillary_select.html",
        active_page="capillary",
        filename=filename,
        preview_filename=preview_filename,
    )


@app.route("/capillary-preview/<filename>")
def capillary_preview(filename):
    if os.path.basename(filename) != filename:
        return render_error("Invalid Filename", "Invalid preview filename.", 400)
    return send_from_directory(OUTPUT_FOLDER, filename)


@app.route("/capillary-analyse", methods=["POST"])
def capillary_analyse():
    filename = request.form.get("filename", "")
    if not filename or os.path.basename(filename) != filename:
        return render_error("Invalid Filename", "Invalid video filename submitted.", 400, "capillary")

    video_path = os.path.join(CAPILLARY_FOLDER, filename)
    if not os.path.isfile(video_path):
        return render_error("Video Not Found", "Uploaded video was not found.", 404, "capillary")

    try:
        x = int(request.form.get("x", ""))
        y = int(request.form.get("y", ""))
        width = int(request.form.get("width", ""))
        height = int(request.form.get("height", ""))

        result = analyze_capillary_video(video_path, (x, y, width, height))
        return render_template(
            "capillary_result.html",
            active_page="capillary",
            result=result,
        )
    except (ValueError, OSError) as exc:
        return render_error("Capillary Analysis Error", str(exc), 400, "capillary")


@app.route("/capillary-graph")
def capillary_graph():
    csv_path = os.path.join(OUTPUT_FOLDER, "capillary_features.csv")
    if not os.path.isfile(csv_path):
        return render_error(
            "No Capillary Data",
            "No capillary analysis data found. Upload and analyse a video first.",
            404,
            "capillary_graph",
        )

    graph_data = []
    try:
        with open(csv_path, "r", newline="") as handle:
            reader = csv.DictReader(handle)
            required_columns = {"time_seconds", "B", "G", "R"}
            if not required_columns.issubset(set(reader.fieldnames or [])):
                return render_error(
                    "Invalid Capillary CSV",
                    "The capillary CSV does not contain required time_seconds, B, G, R columns.",
                    400,
                    "capillary_graph",
                )
            for row in reader:
                graph_data.append({
                    "time": float(row["time_seconds"]),
                    "B": float(row["B"]),
                    "G": float(row["G"]),
                    "R": float(row["R"]),
                })
    except (ValueError, KeyError, OSError) as exc:
        return render_error("Capillary Graph Error", f"Could not read graph data: {exc}", 400, "capillary_graph")

    if not graph_data:
        return render_error("No Graph Data", "capillary_features.csv contains no data rows.", 404, "capillary_graph")

    return render_template(
        "capillary_graph.html",
        active_page="capillary_graph",
        graph_data=graph_data,
    )


# =====================================
# PATIENT RECORDS, ML STATUS & HEALTH
# =====================================


@app.route("/records")
def database_records():
    records = get_all_records() or []
    capillary_records = get_capillary_analyses() or []
    sensor_records = get_sensor_records() or []
    labelled_count = sum(1 for record in records if len(record) > 7 and record[7])
    unlabelled_count = len(records) - labelled_count

    return render_template(
        "records.html",
        active_page="records",
        records=records,
        labelled_count=labelled_count,
        unlabelled_count=unlabelled_count,
        capillary_records=capillary_records,
        sensor_records=sensor_records,
    )


@app.route("/ml-status")
def ml_status():
    status = get_ml_status()
    return render_template(
        "ml_status.html",
        active_page="ml_status",
        status=status,
    )


@app.route("/favicon.ico")
def favicon():
    return ("", 204)


@app.route("/health")
def health():
    snapshot = get_sensor_manager().get_snapshot(include_history=False)
    return {
        "project": "BioPrint-AI",
        "status": "running",
        "esp32_connected": snapshot["connected"],
        "serial_port": snapshot["port"],
    }


def start_sensor_background_worker():
    """Start the single-owner serial reader thread in the active serving process."""
    manager = get_sensor_manager()
    started = manager.start()
    if started:
        atexit.register(manager.stop)


if __name__ == "__main__":
    print("================================")
    print("       BIOPRINT-AI SYSTEM")
    print("================================")
    print("BioPrint-AI web application starting...")
    print("Open http://127.0.0.1:5001 in your browser")
    print("================================")

    debug_mode = os.environ.get("BIOPRINT_DEBUG", "1") == "1"
    # When Flask debug reloader is enabled, only the child process (WERKZEUG_RUN_MAIN='true')
    # should open the serial port so two threads never fight over /dev/cu.usbserial-0001.
    if not debug_mode or os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        start_sensor_background_worker()

    app.run(
        host="127.0.0.1",
        port=5001,
        debug=debug_mode,
    )
