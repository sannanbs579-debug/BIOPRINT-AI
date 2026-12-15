# BioPrint-AI

**AI-Powered Healthcare Monitoring and Analysis System Using Nail Image Analysis, Capillary Video Analysis, and IoT Sensor Integration**

BioPrint-AI is a local Flask academic engineering prototype integrating computer-vision feature extraction (OpenCV), live ESP32 IoT hardware telemetry (MAX30102 + DS18B20 via PySerial), SQLite analysis records, and guarded machine-learning inspection.

> **Disclaimer:** BioPrint-AI is an educational engineering prototype. It is **not** a medical device, does not provide clinical diagnoses, and clearly distinguishes live ESP32 sensor telemetry from simulated demonstration datasets.

---

## 1. Project Structure

```text
Bioprint-Ai/
├── backend/
│   ├── app.py                     # Main Flask web application & REST API (port 5001)
│   ├── live_sensor.py             # Thread-safe single-owner ESP32 PySerial reader
│   ├── image_processing.py        # OpenCV nail ROI cropping & BGR/HSV feature extraction
│   ├── capillary_analysis.py      # OpenCV capillary video frame sampling & CSV export
│   ├── database.py                # SQLite persistence (nail, capillary & sensor snapshots)
│   ├── ml_model.py                # Guarded SVM trainer & dataset validation inspector
│   ├── sensor_processing.py       # Simulated demo CSV generator
│   ├── sensor_reader.py           # Standalone CLI serial test script
│   ├── requirements.txt           # Python dependencies
│   ├── bioprint.db                # SQLite database (preserved existing records)
│   ├── templates/                 # Responsive Jinja2 HTML templates
│   └── static/css/style.css       # Teal/white/dark-blue healthcare UI stylesheet
├── hardware/
│   └── bioprint_esp32/
│       └── bioprint_esp32.ino     # Non-blocking ESP32 firmware (MAX30102 + DS18B20)
├── dataset/
│   ├── nail_images/               # Uploaded nail photographs
│   ├── capillary_videos/          # Uploaded finger videos (MP4/MOV/AVI)
│   └── processed_images/          # Cropped outputs, feature CSVs & demo CSVs
├── documentation/
│   ├── HARDWARE_WIRING.md         # ESP32 + MAX30102 + DS18B20 wiring & stability guide
│   ├── ARCHITECTURE.md            # System architecture, modules & limitations
│   └── TESTING_REPORT.md          # Automated & manual verification report
├── models/                        # Saved ML model directory (empty until labelled training)
├── sensor_reader.py               # Root-level serial test script
└── README.md
```

---

## 2. Installation & Setup (macOS)

From the project root (`/Users/misbabanu/Bioprint-Ai`):

```bash
source venv/bin/activate
pip install -r backend/requirements.txt
```

If demo CSVs are ever missing, regenerate them with:

```bash
python3 backend/sensor_processing.py
```

---

## 3. Running the Application

Start the Flask server using the project virtual environment:

```bash
source /Users/misbabanu/Bioprint-Ai/venv/bin/activate
python3 backend/app.py
```

Open **`http://127.0.0.1:5001`** in your browser. Press `Control+C` to stop.

- Optional environment variables:
  - `BIOPRINT_SERIAL_PORT` (default: `/dev/cu.usbserial-0001`)
  - `BIOPRINT_BAUD_RATE` (default: `9600`)
  - `BIOPRINT_DEBUG` (default: `1`; reloader-safe so only one thread opens the serial port)

---

## 4. Hardware Setup & ESP32 Firmware

- **Firmware**: Flash [`hardware/bioprint_esp32/bioprint_esp32.ino`](hardware/bioprint_esp32/bioprint_esp32.ino) to your **DOIT ESP32 DEVKIT V1** using Arduino IDE.
- **Wiring**: See [`documentation/HARDWARE_WIRING.md`](documentation/HARDWARE_WIRING.md) for MAX30102 (GPIO 21/22) and DS18B20 (GPIO 4 + 4.7 kΩ pull-up) connections.
- **Live Monitoring**: Plug the ESP32 into USB (`/dev/cu.usbserial-0001`) and open **`http://127.0.0.1:5001/live`**.
  - When `DATA,0,<temp>` is received, the dashboard displays *"Place your finger properly on the MAX30102 sensor."* instead of showing `0 BPM`.
  - Temperature is clearly labelled **DS18B20 Sensor Temperature**.
  - **Live SpO2** displays `Not Available` because uncalibrated DIY Red/IR SpO2 is disabled.
  - If the ESP32 is unplugged, Flask stays online and reports `ESP32 Disconnected` with automatic reconnect attempts.

---

## 5. Key Routes

| Route | Description |
|---|---|
| `/` | Main healthcare dashboard |
| `/live` | Live ESP32 sensor monitoring & auto-updating trends |
| `/api/live-sensor` | JSON telemetry API (`connected`, `finger_detected`, `heart_rate`, `temperature`, `updated`, `error`) |
| `/heart-rate`, `/spo2`, `/temperature` | Clearly labelled simulated demonstration pages |
| `/records` | SQLite patient/analysis records (nail features, capillary history, sensor snapshots) |
| `/capillary-graph` | Time-series RGB intensity plot from `capillary_features.csv` |
| `/ml-status` | Honest ML dataset & model training status |
| `/health` | Application & ESP32 connection JSON health check |

---

## 6. Machine Learning Status

- `dataset/processed_images/nail_features.csv` and `nail_training.csv` currently contain **8 rows with blank labels**.
- No model has been trained (`models/` has no trained `.joblib` file), and `/ml-status` reports **Model Not Trained**.
- Once verified labels are added to `dataset/processed_images/nail_training.csv`, train with:
  ```bash
  python3 backend/ml_model.py --train
  ```

---

## 7. Final Demonstration Order

1. Start `python3 backend/app.py` and open `http://127.0.0.1:5001`.
2. Open **Live ESP32 Sensors (`/live`)** — demonstrate disconnected status gracefully, then plug in the ESP32 and place a finger on MAX30102 + DS18B20 to show live BPM, DS18B20 temperature, and real-time graphs; optionally save a snapshot to records.
3. Return to **Dashboard** → upload a nail image → select nail ROI → inspect BGR/HSV features & cropped ROI.
4. Upload a capillary video (MP4/MOV/AVI) → select finger ROI → run analysis → inspect `/capillary-graph`.
5. Open **Patient Records (`/records`)** to show persisted nail, capillary, and live sensor records.
6. Open **ML Model Status (`/ml-status`)** and the **Demo pages** (`/heart-rate`, `/spo2`, `/temperature`) to explain honest ML gating and demo vs hardware separation.
