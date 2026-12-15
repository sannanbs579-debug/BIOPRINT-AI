"""Thread-safe ESP32 USB serial reader for BioPrint-AI.

Reads real-time heart rate (MAX30102) and sensor temperature (DS18B20)
lines transmitted by the ESP32 over USB serial in the format:

    DATA,HEART_RATE_BPM,TEMPERATURE_C

Example lines:
    DATA,0,23.12
    DATA,94.2,28.62
    DATA,90.4,31.37

A single background thread owns the serial port so Flask debug reloader or
concurrent HTTP requests never open duplicate connections.
"""

from collections import deque
from datetime import datetime
import math
import os
import threading
import time

try:
    import serial
    from serial import SerialException
except ImportError:  # pragma: no cover - pyserial is listed in requirements.txt
    serial = None

    class SerialException(Exception):
        """Fallback exception when pyserial is unavailable."""


DEFAULT_SERIAL_PORT = os.environ.get(
    "BIOPRINT_SERIAL_PORT", "/dev/cu.usbserial-0001"
)
DEFAULT_BAUD_RATE = int(os.environ.get("BIOPRINT_BAUD_RATE", "9600"))

MIN_VALID_BPM = 30.0
MAX_VALID_BPM = 220.0
MIN_VALID_TEMP_C = -55.0
MAX_VALID_TEMP_C = 125.0
DS18B20_DISCONNECTED_C = -127.0
STALE_DATA_SECONDS = 8.0


def _current_timestamp():
    """Return local ISO-8601 timestamp rounded to seconds."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _parse_optional_float(token):
    """Parse finite float from token, returning None for empty/NA/invalid."""
    text = (token or "").strip()
    if not text or text.upper() in {"NA", "N/A", "NONE", "NULL", "NAN"}:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    return value


def parse_sensor_line(line):
    """Parse one serial line from the ESP32.

    Supports:
    - ``DATA,<bpm>,<temp_c>``
    - ``DATA,<bpm>,<temp_c>,<spo2>`` (optional future calibrated field)
    - ``#WARN,...`` / ``WARN,...`` / ``#STATUS,...`` diagnostic messages

    Returns a dict describing the parsed event, or ``None`` for blank/ignored
    lines.
    """
    if line is None:
        return None
    raw = str(line).strip()
    if not raw:
        return None

    upper = raw.upper()
    if upper.startswith("#WARN,") or upper.startswith("WARN,"):
        msg = raw.split(",", 1)[1].strip() if "," in raw else raw
        return {"kind": "status", "warning": msg, "raw": raw}

    if upper.startswith("#STATUS,") or upper.startswith("STATUS,"):
        msg = raw.split(",", 1)[1].strip() if "," in raw else raw
        return {"kind": "status", "info": msg, "raw": raw}

    if not upper.startswith("DATA,"):
        return None

    parts = [part.strip() for part in raw.split(",")]
    if len(parts) < 3:
        return {
            "kind": "invalid",
            "error": f"Malformed DATA record: {raw}",
            "raw": raw,
        }

    bpm_raw = _parse_optional_float(parts[1])
    temp_raw = _parse_optional_float(parts[2])

    if bpm_raw is None and temp_raw is None:
        return {
            "kind": "invalid",
            "error": f"Non-numeric DATA record: {raw}",
            "raw": raw,
        }

    # Validate heart rate: 0 means no finger / no valid beat detected.
    finger_detected = False
    heart_rate = None
    if bpm_raw is not None and MIN_VALID_BPM <= bpm_raw <= MAX_VALID_BPM:
        finger_detected = True
        heart_rate = round(bpm_raw, 1)

    # Validate DS18B20 temperature (ignore -127.0 disconnect sentinel).
    temperature = None
    sensor_warning = None
    if temp_raw is not None:
        if math.isclose(temp_raw, DS18B20_DISCONNECTED_C, abs_tol=0.1):
            sensor_warning = "DS18B20 temperature sensor disconnected (-127 C)."
        elif MIN_VALID_TEMP_C <= temp_raw <= MAX_VALID_TEMP_C:
            temperature = round(temp_raw, 2)
        else:
            sensor_warning = f"Out-of-range DS18B20 temperature: {temp_raw}"

    # Optional 4th field: only accept valid SpO2 percentage if provided.
    spo2 = None
    if len(parts) >= 4:
        spo2_raw = _parse_optional_float(parts[3])
        if spo2_raw is not None and finger_detected and 70.0 <= spo2_raw <= 100.0:
            spo2 = round(spo2_raw, 1)

    return {
        "kind": "data",
        "finger_detected": finger_detected,
        "heart_rate": heart_rate,
        "temperature": temperature,
        "spo2": spo2,
        "warning": sensor_warning,
        "raw": raw,
    }


class LiveSensorManager:
    """Single-owner background serial reader and thread-safe state store."""

    def __init__(
        self,
        port=DEFAULT_SERIAL_PORT,
        baud_rate=DEFAULT_BAUD_RATE,
        history_size=60,
        reconnect_delay=3.0,
        history_interval=0.5,
    ):
        self.port = port
        self.baud_rate = baud_rate
        self.reconnect_delay = reconnect_delay
        self.history_interval = history_interval

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread = None
        self._serial_conn = None

        self._history = deque(maxlen=history_size)
        self._last_history_monotonic = None
        self._state = {
            "connected": False,
            "finger_detected": False,
            "heart_rate": None,
            "temperature": None,
            "spo2": None,
            "spo2_available": False,
            "updated": None,
            "error": f"ESP32 not connected on {port}. Waiting for device...",
            "warning": None,
            "raw_line": None,
            "last_rx_monotonic": None,
        }

    def start(self):
        """Start the single background reader thread if not already running."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return False
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._reader_loop,
                name="BioPrintLiveSensorReader",
                daemon=True,
            )
            self._thread.start()
            return True

    def stop(self, timeout=2.0):
        """Stop the background reader thread and close any open serial port."""
        self._stop_event.set()
        with self._lock:
            conn = self._serial_conn
            self._serial_conn = None
            thread = self._thread
        if conn is not None:
            try:
                if conn.is_open:
                    conn.close()
            except Exception:
                pass
        if thread is not None and thread.is_alive():
            thread.join(timeout=timeout)
        with self._lock:
            self._state["connected"] = False

    def is_running(self):
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def ingest_line(self, line):
        """Parse and apply one incoming serial line to shared state."""
        parsed = parse_sensor_line(line)
        if parsed is None:
            return None

        now_str = _current_timestamp()
        now_mono = time.monotonic()

        with self._lock:
            self._state["raw_line"] = parsed.get("raw")

            if parsed["kind"] == "status":
                if "warning" in parsed:
                    self._state["warning"] = parsed["warning"]
                return parsed

            if parsed["kind"] == "invalid":
                self._state["warning"] = parsed["error"]
                return parsed

            # Valid DATA record
            prev_finger = self._state["finger_detected"]
            self._state["connected"] = True
            self._state["finger_detected"] = parsed["finger_detected"]
            self._state["heart_rate"] = parsed["heart_rate"]
            if parsed["temperature"] is not None:
                self._state["temperature"] = parsed["temperature"]
            self._state["spo2"] = parsed["spo2"]
            self._state["spo2_available"] = parsed["spo2"] is not None
            self._state["updated"] = now_str
            self._state["last_rx_monotonic"] = now_mono
            self._state["error"] = None
            self._state["warning"] = parsed.get("warning")

            should_append_history = (
                self._last_history_monotonic is None
                or (now_mono - self._last_history_monotonic) >= self.history_interval
                or parsed["finger_detected"] != prev_finger
            )
            if should_append_history:
                self._last_history_monotonic = now_mono
                self._history.append({
                    "timestamp": now_str,
                    "label": now_str.split(" ")[-1],
                    "finger_detected": parsed["finger_detected"],
                    "heart_rate": parsed["heart_rate"],
                    "temperature": self._state["temperature"],
                    "spo2": parsed["spo2"],
                })
            return parsed

    def get_snapshot(self, include_history=True):
        """Return a thread-safe JSON-ready snapshot of live sensor state."""
        with self._lock:
            connected = self._state["connected"]
            last_rx = self._state["last_rx_monotonic"]
            stale = (
                connected
                and last_rx is not None
                and (time.monotonic() - last_rx) > STALE_DATA_SECONDS
            )

            error = self._state["error"]
            warning = self._state["warning"]
            if stale and not error:
                warning = (
                    warning
                    or "No recent serial packets received in the last few seconds."
                )

            if not connected:
                finger_msg = (
                    "Connect the ESP32 to USB port "
                    f"{self.port} to view live readings."
                )
            elif not self._state["finger_detected"]:
                finger_msg = "Place your finger properly on the MAX30102 sensor."
            else:
                finger_msg = "Finger detected on MAX30102 sensor."

            snapshot = {
                "connected": connected,
                "finger_detected": self._state["finger_detected"] if connected else False,
                "heart_rate": self._state["heart_rate"] if connected else None,
                "temperature": self._state["temperature"] if connected else None,
                "spo2": self._state["spo2"] if connected else None,
                "spo2_available": bool(connected and self._state["spo2_available"]),
                "updated": self._state["updated"],
                "error": error,
                "warning": warning,
                "finger_message": finger_msg,
                "port": self.port,
                "baud_rate": self.baud_rate,
            }
            if include_history:
                snapshot["history"] = list(self._history)
            return snapshot

    def _set_disconnected(self, error_message):
        with self._lock:
            self._state["connected"] = False
            self._state["finger_detected"] = False
            self._state["heart_rate"] = None
            self._state["spo2"] = None
            self._state["spo2_available"] = False
            self._state["error"] = error_message

    def _reader_loop(self):
        """Continuously connect, read lines, and recover cleanly on disconnects."""
        if serial is None:
            self._set_disconnected("PySerial is not installed in the Python environment.")
            return

        while not self._stop_event.is_set():
            conn = None
            try:
                conn = serial.Serial(
                    self.port,
                    self.baud_rate,
                    timeout=1,
                )
                with self._lock:
                    self._serial_conn = conn
                # Allow ESP32 serial reset settle without holding lock
                for _ in range(10):
                    if self._stop_event.is_set():
                        break
                    time.sleep(0.15)

                with self._lock:
                    self._state["connected"] = True
                    self._state["error"] = None

                while not self._stop_event.is_set():
                    raw_bytes = conn.readline()
                    if not raw_bytes:
                        continue
                    line = raw_bytes.decode("utf-8", errors="ignore").strip()
                    if line:
                        self.ingest_line(line)

            except SerialException as exc:
                self._set_disconnected(
                    f"ESP32 disconnected or unavailable on {self.port}: {exc}"
                )
            except OSError as exc:
                self._set_disconnected(
                    f"Serial I/O error on {self.port}: {exc}"
                )
            except Exception as exc:  # Defensive catch so thread never dies silently
                self._set_disconnected(f"Unexpected sensor reader error: {exc}")
            finally:
                with self._lock:
                    self._serial_conn = None
                if conn is not None:
                    try:
                        if conn.is_open:
                            conn.close()
                    except Exception:
                        pass

            # Wait before attempting reconnection
            self._stop_event.wait(self.reconnect_delay)


_manager_lock = threading.Lock()
_manager_instance = None


def get_sensor_manager():
    """Return the singleton LiveSensorManager instance."""
    global _manager_instance
    with _manager_lock:
        if _manager_instance is None:
            _manager_instance = LiveSensorManager()
        return _manager_instance
