# BioPrint-AI — Complete Saved Data & System Analysis Report

**Generated:** `2026-12-15 18:35` (local verification session)  
**Repository:** `/Users/misbabanu/Bioprint-Ai` (`main` @ commit `207fff4`)  
**GitHub:** https://github.com/sannanbs579-debug/BIOPRINT-AI  
**Production Deployment:** https://bioprint-ai.vercel.app  
**Local Runtime:** `http://127.0.0.1:5001`

---

## 1. Saved Data Artifacts & Export Manifest

All transient RAM sensor telemetry, database records, processed CSVs, media deduplication hashes, and cross-channel statistical calculations have been exported cleanly into persistent files inside `output/`:

| File | Size | Contents |
| :--- | :--- | :--- |
| `output/esp32_live_session_2026-12-15.csv` | `4,362 B` | Complete 60-sample live ESP32 serial telemetry session (`2026-12-15 13:27:42` to `13:28:43`) rescued from Flask in-memory history before restart (`33` finger-off baseline samples + `27` finger-on MAX30102 + DS18B20 samples). |
| `output/project_data_snapshot.json` | `46,526 B` | Master machine-readable archive containing all SQLite tables (`nail_features`, `capillary_analyses`, `sensor_records`), all 7 processed/demo CSVs, SHA-256 media manifest, full ESP32 session history, and statistical correlation matrices. |
| `output/project_metrics_summary.csv` | `1,921 B` | Normalized tabular summary (`mean`, `std`, `min`, `median`, `max`) across nail features, capillary video time-series, live ESP32 hardware sensors, and simulated demo datasets. |
| `documentation/COMPLETE_PROJECT_ANALYSIS.md` | — | This end-to-end engineering, statistical, hardware, ML, security, and deployment audit. |

---

## 2. Architecture & Codebase Inventory

- **Observed Code Volume:** `7,384` total source lines across active application modules (`backend/*.py`, `app.py`, `sensor_reader.py`), ESP32 firmware (`hardware/bioprint_esp32/bioprint_esp32.ino`, `181` lines), frontend templates (`1,722` lines across 11 Jinja2 templates), styling (`494` lines in `backend/static/css/style.css` mirrored to `public/static/css/style.css`), legacy snapshot (`backend/app_before_live_sensors.py`, `2,506` lines), and documentation.
- **Verification Executed (Session Check):**
  - `py_compile`: **10 / 10** active Python modules compiled with exit code `0`.
  - Flask `app.test_client()`: **10 / 10** primary GET routes (`/`, `/live`, `/api/live-sensor`, `/heart-rate`, `/spo2`, `/temperature`, `/capillary-graph`, `/records`, `/ml-status`, `/health`) returned **HTTP 200**.
  - Running local process check: Active serving process detected on `127.0.0.1:5001` (`PID 83075`); `/dev/cu.usbserial-0001` currently unplugged (`esp32_connected: false`), failing gracefully without crashing Flask.

---

## 3. Hardware Telemetry Analysis (DOIT ESP32 DEVKIT V1 + MAX30102 + DS18B20)

### 3.1 Rescued Live Session (`2026-12-15 13:27:42` → `13:28:43`)
During bench testing, `60` real serial telemetry frames were buffered in `LiveSensorManager._history` (`maxlen=60`), while `sensor_records` in `backend/bioprint.db` remained at **`0` rows** (because database writes on `/api/live-sensor/save` are opt-in on user click). Saving `output/esp32_live_session_2026-12-15.csv` preserved every point of that session:

| Phase | Time Window | Samples (`n`) | Finger Detected | Heart Rate (BPM) | DS18B20 Temp (°C) | SpO2 Status |
| :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| **Baseline / No Contact** | `13:27:42` – `13:28:15` | `33` | `False` | `null` (0 BPM rejected) | `28.81` – `28.94` (mean `28.87`) | `Not Available` |
| **Finger Contact** | `13:28:16` – `13:28:43` | `27` | `True` | `80.5` – `93.7` (mean `87.44`, median `92.80`, SD `6.38`) | `28.87` → `28.94` (`+0.07 °C` at `13:28:43`) | `Not Available` |
| **Full 61s Session** | `13:27:42` – `13:28:43` | `60` | `27/60` (`45%`) | `27` valid readings | mean `28.87 ± 0.015 °C` | Disabled by design |

### 3.2 Firmware Signal & Quantization Behavior (`bioprint_esp32.ino`)
1. **Discrete BPM Plateaus Observed (`93.7` ×7 → `92.8` ×7 → `89.3` ×1 → `80.5` ×12):**
   - Root cause verified in `hardware/bioprint_esp32/bioprint_esp32.ino` (lines `134–146`): `rates[rateSpot++] = (byte)bpm;` casts floating-point instantaneous BPM to an 8-bit integer before summing across the 4-beat `RATE_SIZE` buffer, while the main loop emits `beatAvg` every `1000 ms` regardless of whether a new beat crossed `checkForBeat(irValue)`.
   - **Recommendation:** Upgrade `rates[]` from `byte` to `float` for smoother sub-BPM resolution without quantization plateaus.
2. **Guru Meditation Prevention Verified:**
   - I2C `Wire.setTimeOut(50)` at `100 kHz`, non-blocking DS18B20 conversion (`setWaitForConversion(false)`, `850 ms`), non-halting MAX30102 retry every `5000 ms`, fixed stack `char lineBuf[48]`, `delay(10)` FreeRTOS watchdog yield, and intentional omission of memory-heavy `spo2_algorithm.h` explain zero crashes during streaming tests (`13,391` lines observed in prior high-rate stream + steady 1 Hz firmware).

---

## 4. Nail Image Dataset & Colorimetric Analysis

### 4.1 Media Hygiene & SHA-256 Deduplication (`dataset/nail_images/`)
Across `9` stored files (`~3.7 MB` total), cryptographic hashing reveals **6 duplicate uploads (`66.7%` redundancy)** collapsing to **3 unique physical source images**:

| Unique Group (SHA-256 Prefix) | Copies (`n`) | Filenames | Size (each) | Resolution | Laplacian Sharpness | Full-Image Mean BGR / HSV |
| :--- | :---: | :--- | :---: | :---: | :---: | :--- |
| **`ecead5634f8f`** | `4` | `nail1.jpg`, `WhatsApp_Image_2026-11-08_at_19.53.55.jpeg`, `d9ab1a16...jpeg`, `fe09e4d4...jpeg` | `762,655 B` | `2252×4000` | `38.3` (softer focus) | B `151.39`, G `152.90`, R `159.62` \| H `49.92`, S `23.52`, V `161.26` |
| **`f39fc75c56a9`** | `3` | `117cd278...jpeg`, `2b628e0d...jpeg`, `9e77ebfa...jpeg` | `187,779 B` | `960×1280` | `396.9` (crispiest focus) | B `89.61`, G `106.81`, R `159.66` \| H `42.03`, S `105.94`, V `159.94` |
| **`51a8226126df`** | `2` | `5f1d2a74...jpeg`, `ef98eab8...jpeg` | `116,764 B` | `1280×960` | `77.0` | B `118.31`, G `133.44`, R `166.37` \| H `38.87`, S `92.57`, V `169.34` |

### 4.2 Extracted Nail ROI Features (`bioprint.db` `nail_features` & `nail_features.csv`, `n = 10`)
All `10` rows in SQLite `nail_features` match `nail_features.csv` `1:1`, with `label = NULL` on all rows:

| Channel | Mean | Std Dev | Min | Median | Max | Analytical Interpretation |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **B (Blue)** | `138.56` | `2.60` | `134.16` | `138.50` | `143.09` | Tightest variance across all 10 ROIs (`CV = 1.88%`). |
| **G (Green)** | `146.33` | `19.84` | `121.84` | `146.07` | `171.59` | Separates cool (`121.8–132.5`) vs warm (`159.6–171.6`) ROIs. |
| **R (Red)** | `195.19` | `35.16` | `158.99` | `196.94` | `229.50` | **Exact collinearity with V (`r = 1.0000`)** since `R >= G, B`. |
| **H (Hue, 0–179)** | `67.01` | `63.63` | `7.93` | `58.83` | `170.05` | **Bimodal wraparound artifact** at OpenCV `0/180` boundary. |
| **S (Saturation)** | `78.34` | `22.99` | `49.78` | `83.77` | `102.86` | Nearly doubles between Cluster A (`57.15`) and Cluster B (`99.52`). |
| **V (Value)** | `195.19` | `35.16` | `158.99` | `196.94` | `229.50` | Identical to `R` (`V = max(B, G, R) = R`). |

**Key Computer Vision Findings:**
1. **Bimodal Split:** Rows `1–4, 10` (`Cluster A`, `n=5`) show lower Red (`161.89` mean), lower Saturation (`57.15` mean), and high OpenCV Hue (`107.20–170.05`, mean `125.17`), whereas rows `5–9` (`Cluster B`, `n=5`) show warm bright ROIs (`R=228.48`, `S=99.52`, `H=8.86`).
2. **Hue Wraparound Distortion:** In OpenCV (`H in [0, 179]`), vascular pink/red nail pixels straddle both `0–15` and `165–179`. Linear `np.mean(hsv, axis=(0, 1))` produces an artificial ~116-unit jump (`8.86` vs `125.17`) for visually adjacent reddish tones. **Circular mean (`atan2`) and CIE `L*a*b*` (`a*` redness channel)** are recommended before clinical feature modeling.
3. **Redundancy (`R == V`):** Pearson `corr(R, V) = 1.0000`, `corr(R, S) = +0.980`, `corr(G, R) = +0.971`. Effectively, only 4–5 independent dimensions carry distinct variance right now.

---

## 5. Capillary Video Analysis (`dataset/capillary_videos/` & `capillary_features.csv`)

### 5.1 Video Inventory & Integrity
Out of `9` files (`~13.3 MB`), there are **2 unique valid videos**, **6 duplicate copies**, and **1 corrupt 0-byte test fixture**:
- **Primary Analysed Video (`03e63d0c20e1`, 7 identical files):** `464×832` portrait, `59.93 FPS`, `508` frames, `8.48 s` (`1,812,316 B`), analysed as `0a9ffbcbd6994fa0ae759c23b7a41d3c.mp4` (`capillary_analyses` ID `1`, ROI `186,337,92×105`, `47` frames sampled at ~5.45 Hz).
- **Secondary Valid Video (`a86fbb1cab6f`, unanalysed in DB):** `2bac67dc70b844818ea12c885b900e10.mp4`, `464×832`, `59.98 FPS`, `354` frames, `5.90 s` (`1,250,155 B`). Preview JPEG exists (`2bac67dc...mp4.jpg`), dry-run center `100×100` check across `33` sampled frames yielded tighter dynamics (`B` `141.83±1.98`, `G` `157.42±2.90`, `R` `204.02±2.62`, `H` `10.82±4.99`, `S` `78.47±1.75`).
- **Corrupt Fixture (`e3b0c44298fc`):** `capillary_test.mp4` (`0 B`, `moov atom not found`) — confirms upload/analysis validation guards reject invalid streams with HTTP `400`.

### 5.2 Time-Series Signal Analysis (`capillary_features.csv`, `n = 47` frames over `8.48 s`)
The capillary video ROI captures a distinct optical transient between `1.0 s` and `4.9 s` followed by baseline stabilization:

| Signal Window | Frames | Blue (`B`) Mean | Green (`G`) Mean | Red (`R`) Mean | Saturation (`S`) Mean | Observed Behavior |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Baseline (`0.0 – 1.0 s`)** | `6` | `150.68` | `158.29` | `183.69` | `43.63` | Steady initial perfusion lighting (`B` max `152.03` @ `0.734 s`). |
| **Transient (`1.1 – 4.8 s`)** | `21` | `133.83` | `145.14` | `185.26` | `69.35` | Blue/Green drop sharply (`B` trough `113.48` @ `4.772 s`), `S` peaks at `83.51` (`2.570 s`), `R` peaks `195.69` (`4.589 s`) then dips `164.20` (`4.772 s`). |
| **Recovery (`4.95 – 8.44 s`)** | `20` | `147.17` | `153.55` | `177.70` | `41.08` | Smooth recovery back toward baseline (`B` returns to `150.43`, `S` settles to `37.94`). |

- **Time-Series Correlations:** `corr(B, G) = +0.9566`, `corr(B, S) = -0.8961`, `corr(H, S) = -0.8980`, `corr(R, G) = +0.0432`, `corr(R, V) = +1.0000`. Because Blue absorbs/scatters strongly under compression & shadow shift while Red stays elevated, `S` acts as an inverse amplification indicator of transient ROI colour shift (`r = -0.8961` vs `B`).

---

## 6. Simulated Demo Datasets & Machine Learning Readiness

### 6.1 Demo Datasets (`dataset/processed_images/`)
Generated deterministically via `backend/sensor_processing.py` (`np.random.seed(42/43/44)`, `n = 20` rows each), isolated exclusively to `/heart-rate`, `/spo2`, and `/temperature`:
- `heart_rate_demo.csv`: mean `82.50 BPM`, SD `10.15`, range `66.0 – 100.0`
- `spo2_demo.csv`: mean `97.10%`, SD `1.37`, range `95.0 – 100.0` (kept demo-only; live SpO2 unavailable)
- `temperature_demo.csv`: mean `36.81 °C`, SD `0.42`, range `36.2 – 37.4`

### 6.2 Machine Learning Gate Audit (`backend/ml_model.py`)
- **Current Status:** `Model Not Trained` (`models/` contains `0` files).
- **Training CSV Audit:** `nail_training.csv` contains **`8` rows**, **`0` labelled** (`ready_for_training: False`). Minimum gate requires `>= 8` rows, `>= 2` classes, `>= 2` samples per class, and `0` missing/non-finite features.
- **CSV Synchronization Drift Detected:** `nail_features.csv` and SQLite `nail_features` currently hold **`10` rows** (including two rows added on `2026-12-15`), whereas `nail_training.csv` and `nail_training_template.csv` remain at the earlier **`8` rows**.
- **Pipeline Correctness:** `StandardScaler` is correctly encapsulated inside `sklearn.pipeline.make_pipeline(..., SVC(kernel="rbf", class_weight="balanced"))` *after* `train_test_split(..., stratify=labels)`, avoiding preprocessing data leakage.

---

## 7. Security, Architecture & Actionable Improvement Roadmap

### Implemented Security & Reliability Controls
1. Parameterized SQLite queries across all CRUD functions in `backend/database.py` (no string-interpolated SQL).
2. Strict filename sanitization (`secure_filename`), path traversal blocking (`os.path.basename != filename`), MIME extension allowlists, `100 MB` upload cap, and post-upload OpenCV stream validation with immediate orphan cleanup.
3. Single-serial-port ownership (`LiveSensorManager` singleton + `WERKZEUG_RUN_MAIN` child-process guard + `threading.Lock()`), preventing port contention on `/dev/cu.usbserial-0001`.
4. Honest medical disclaimers and strict visual isolation between live hardware, experimental imaging, and simulated demo pages.

### Prioritized Engineering Recommendations
1. **[P0 — Firmware Precision] Replace `(byte)bpm` cast in `bioprint_esp32.ino` with `float rates[RATE_SIZE]`**: eliminates step-wise integer truncation plateaus (`93.7 → 92.8 → 80.5`) and supports cleaner beat-by-beat smoothing.
2. **[P1 — Concurrency & History Persistence] Unique per-job output assets (`nail_cropped_<uuid>.jpg`, `capillary_<id>.csv`)**: prevents subsequent analyses from overwriting `nail_cropped.jpg` and `/capillary-graph`'s `capillary_features.csv`; also add optional periodic/on-disconnect batch saving to `sensor_records` so live sessions survive restarts automatically.
3. **[P1 — Colorimetry Accuracy] Add circular Hue mean + CIE `L*a*b*` (`a*`) features**: resolves the OpenCV `0/180` red-hue wraparound split (`8.86` vs `125.17`) and eliminates `R == V` collinearity.
4. **[P1 — Repository & Dataset Hygiene] Remove redundant duplicates & sync training template**: deduplicating repeated images/videos (`78%` payload redundancy), removing `0`-byte `capillary_test.mp4`, legacy `BioPrint-AI-Submission.zip`, empty `frontend/` stub, and syncing rows `9–10` into `nail_training_template.csv` will halve repo size and streamline model labelling.
5. **[P2 — Security & Cloud Hardening] Restrict CORS origin & add cloud DB**: narrow `Access-Control-Allow-Origin` from `*` to `https://bioprint-ai.vercel.app` on local bridge routes, and attach managed Postgres (e.g., Vercel Marketplace Neon Postgres) if cross-session persistence beyond Vercel `/tmp` ephemerality is required.
