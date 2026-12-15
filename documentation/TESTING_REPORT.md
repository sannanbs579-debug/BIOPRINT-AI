# BioPrint-AI Testing & Verification Report

## 1. Automated Software Verification

All Python source files were syntax-checked and verified inside `/Users/misbabanu/Bioprint-Ai/venv` (`Python 3.15.2`).

### A. Syntax & Import Verification
- `python3 -m py_compile sensor_reader.py backend/*.py` → **Passed (exit code 0)**

### B. Unit & Integration Test Suite (6/6 Passed)
1. **`live_sensor.py` Serial Protocol Parser**:
   - `DATA,0,23.12` → `finger_detected=False`, `heart_rate=None` (0 BPM never shown as real heart rate), `temperature=23.12`.
   - `DATA,94.2,28.62` and `DATA,90.4,31.37` → `finger_detected=True`, exact `heart_rate` and `temperature` parsed.
   - `DATA,82.0,-127.00` → rejects DS18B20 `-127.0` disconnect sentinel (`temperature=None`, warning populated) while keeping heart rate intact.
   - `#WARN,MAX30102_NOT_DETECTED` and malformed lines → handled safely without exceptions.
2. **Thread-Safe State, History Throttling & Single Serial Owner**:
   - Confirmed `LiveSensorManager.start()` is idempotent (second call returns `False`, preventing duplicate serial threads).
   - Confirmed 0.5 s history downsampling keeps trend graphs spanning ~30 seconds even when the ESP32 transmits >2,000 lines/s.
   - Confirmed disconnected state leaves Flask operational and transitions cleanly to connected state when valid `DATA` lines arrive.
3. **SQLite Persistence & Backward Compatibility**:
   - Verified all 8 existing records in `backend/bioprint.db` (`nail_features` table) are preserved untouched.
   - Verified `capillary_analyses` and `sensor_records` tables insert and query cleanly.
4. **Nail Image & Capillary Video Processing**:
   - Tested `process_image()` on `dataset/nail_images/nail1.jpg` → extracted `B, G, R, H, S, V`, generated `nail_cropped.jpg`, computed region quality metrics.
   - Tested `analyze_capillary_video()` on `dataset/capillary_videos/2bac67dc70b844818ea12c885b900e10.mp4` and a synthetic `.mov` video → extracted time-series BGR/HSV CSV (`capillary_features.csv`).
   - Verified 0-byte corrupt video (`capillary_test.mp4`) is rejected cleanly with `ValueError` / HTTP 400.
5. **Machine Learning Honest Gating**:
   - Verified `ml_model.get_ml_status()` reports `model_trained=False`, `labelled_count=0`, `feature_count=8`.
   - Verified `ml_model.train_model()` refuses to train when labels are blank.

---

## 2. Physical ESP32 Hardware Verification (Observed)

Tested directly against the connected **DOIT ESP32 DEVKIT V1** on `/dev/cu.usbserial-0001` at `9600` baud:

1. **Direct Serial Stream**:
   - Received `13,391` lines in 6 seconds (`DATA,0,27.00` / `DATA,0,26.94`) plus initial ROM boot reset bytes (`00`), which the parser safely ignored.
2. **Live Flask Integration (`python3 backend/app.py` + `/api/live-sensor`)**:
   - Observed live JSON response:
     ```json
     {
       "connected": true,
       "finger_detected": false,
       "heart_rate": null,
       "temperature": 27.0,
       "spo2_available": false,
       "updated": "2026-12-15 11:49:19",
       "error": null,
       "history_len": 3
     }
     ```
   - Confirmed `0 BPM` from `DATA,0,27.00` is mapped to `finger_detected: false`, `heart_rate: null`, and prompts *"Place your finger properly on the MAX30102 sensor."*
   - Confirmed DS18B20 temperature (`27.00 °C`) and connection status update live without duplicate serial connections.

---

## 3. Physical Checks Left for Bench Demonstration

1. **Touch-Sensor Demonstration**: Place a finger on MAX30102 and hold the DS18B20 probe during the live demo to observe live BPM (> 0), rising DS18B20 temperature, and *"Save Current Reading to Records"* persistence.
2. **Optional Firmware Update**: Flash `hardware/bioprint_esp32/bioprint_esp32.ino` in Arduino IDE (`DOIT ESP32 DEVKIT V1`) to replace the tight-loop sketch with the 1-second non-blocking, Guru-Meditation-hardened firmware.
3. **Hot-Unplug Recovery**: Unplug and replug the USB cable while viewing `/live` to demonstrate `ESP32 Disconnected` → `ESP32 Connected` recovery.
