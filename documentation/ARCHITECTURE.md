# BioPrint-AI Software Architecture & Module Reference

## 1. System Overview

BioPrint-AI is a modular Flask + OpenCV + PySerial + SQLite web application designed as an academic healthcare monitoring prototype.

```text
+-----------------------+       USB Serial (9600)       +-------------------------+
|  DOIT ESP32 DEVKIT V1 | ----------------------------> |  backend/live_sensor.py |
|  MAX30102 + DS18B20   |   DATA,<bpm>,<temp_c>         |  (Single-Owner Thread)  |
+-----------------------+                               +------------+------------+
                                                                     |
                                                                     v
+-----------------------+     HTTP / JSON Polling       +-------------------------+
|  Browser Dashboard    | <---------------------------> |  backend/app.py (5001)  |
|  HTML / CSS / Canvas  |   /live, /api/live-sensor     |  Flask Routes & Views   |
+-----------------------+                               +--+----------+--------+--+
                                                           |          |        |
            +----------------------------------------------+          |        +-------------------+
            v                                                         v                            v
+-------------------------+                             +-------------------------+    +-------------------------+
| backend/image_processing|                             | backend/capillary_      |    | backend/database.py     |
| OpenCV BGR/HSV + ROI    |                             | analysis.py (OpenCV)    |    | SQLite (bioprint.db)    |
+-------------------------+                             +-------------------------+    +-------------------------+
            |
            v
+-------------------------+
| backend/ml_model.py     |
| Guarded SVM Pipeline    |
+-------------------------+
```

---

## 2. Module Descriptions

- **`backend/app.py`**: Main Flask server (`127.0.0.1:5001`). Serves all web routes, REST endpoints (`/api/live-sensor`, `/api/live-sensor/save`, `/health`), upload validation, and ensures the background serial thread is only spawned once in the active serving process (`WERKZEUG_RUN_MAIN` guard).
- **`backend/live_sensor.py`**: Thread-safe singleton `LiveSensorManager` and `parse_sensor_line()`. Owns `/dev/cu.usbserial-0001` exclusively, parses `DATA,HEART_RATE_BPM,TEMPERATURE_C`, rejects invalid `0 BPM` and `-127.0 °C` sentinel readings, maintains a 60-sample rolling history, and automatically reconnects if the ESP32 is unplugged/replugged.
- **`backend/image_processing.py`**: Crops the user-selected nail ROI, checks basic image quality metrics (resolution, luminance, Laplacian sharpness), computes mean BGR and HSV features, writes `nail_cropped.jpg` and appends to `dataset/processed_images/nail_features.csv` + SQLite `nail_features`.
- **`backend/capillary_analysis.py`**: Validates MP4/MOV/AVI video streams, extracts preview frames, samples BGR/HSV intensities across time within the selected ROI, generates `capillary_features.csv`, and logs timestamped summaries to SQLite `capillary_analyses`.
- **`backend/database.py`**: SQLite persistence (`backend/bioprint.db`) with backward-compatible tables: `nail_features` (preserved), `capillary_analyses`, and `sensor_records`.
- **`backend/ml_model.py`**: Guarded scikit-learn SVM pipeline (`StandardScaler` + `SVC`). Inspects `nail_training.csv` for missing values and verified labels (`get_ml_status()`), refuses to train on blank or single-class labels, and exposes honest status reporting.
- **`backend/sensor_processing.py`**: Generates deterministic simulated CSV files (`heart_rate_demo.csv`, `spo2_demo.csv`, `temperature_demo.csv`) for the clearly labelled demonstration pages.
- **`hardware/bioprint_esp32/bioprint_esp32.ino`**: Non-blocking, Guru-Meditation-hardened ESP32 Arduino firmware for MAX30102 + DS18B20.
- **`backend/templates/` & `backend/static/`**: Responsive teal/white/dark-blue healthcare UI templates and offline HTML5 Canvas charts.

---

## 3. Known Limitations

1. **Academic Prototype Only**: Not clinically validated; must not be used for medical diagnosis or treatment.
2. **SpO2 Live Measurement Disabled**: Uncalibrated DIY MAX30102 Red/IR SpO2 is omitted to avoid fabricated/inaccurate oxygen saturation values and ESP32 stack overflow panics. `/live` shows `Live SpO2: Not Available` and `/spo2` displays clearly labelled simulated demo data.
3. **DS18B20 Temperature**: Reports physical sensor contact temperature (`°C`), not core body temperature.
4. **Machine Learning Model Not Trained**: `dataset/processed_images/nail_training.csv` currently has 8 rows with empty `label` fields. Model training stays disabled until verified project labels are added.
5. **Physical Hardware Not Present During Software Verification**: USB serial parsing, reconnect handling, and `/api/live-sensor` were verified with synthetic serial test data and disconnected-port state; live physical USB verification must be run with the DOIT ESP32 board plugged into `/dev/cu.usbserial-0001`.
