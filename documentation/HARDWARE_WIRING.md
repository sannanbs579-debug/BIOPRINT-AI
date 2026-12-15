# BioPrint-AI Hardware Wiring & ESP32 Stability Guide

## 1. Hardware Bill of Materials

- **Microcontroller**: DOIT ESP32 DEVKIT V1
- **Pulse / Heart-Rate Sensor**: MAX30102 Breakout Module (I2C)
- **Temperature Sensor**: DS18B20 Waterproof Probe (OneWire)
- **Resistor**: 4.7 kΩ pull-up resistor (between DS18B20 DATA and 3.3V, unless built into module)
- **Connection**: USB data cable to macOS (`/dev/cu.usbserial-0001` at `9600` baud)

---

## 2. Pin Wiring Table

### MAX30102 → DOIT ESP32 DEVKIT V1

| MAX30102 Pin | ESP32 Pin | Notes |
|---|---|---|
| `VIN` | `3.3V` | Do not connect to 5V |
| `GND` | `GND` | Shared common ground |
| `SDA` | `GPIO 21` | I2C Data |
| `SCL` | `GPIO 22` | I2C Clock |

### DS18B20 → DOIT ESP32 DEVKIT V1

| DS18B20 Wire | ESP32 Pin | Notes |
|---|---|---|
| Red (`VCC`) | `3.3V` | Power |
| Black (`GND`) | `GND` | Shared common ground |
| Yellow (`DATA`) | `GPIO 4` | Requires 4.7 kΩ pull-up resistor to `3.3V` |

---

## 3. Arduino Libraries Required

Install via Arduino Library Manager:
1. **SparkFun MAX3010x Pulse and Proximity Sensor Library**
2. **OneWire** (by Paul Stoffregen)
3. **DallasTemperature** (by Miles Burton)

Board selection in Arduino IDE: **DOIT ESP32 DEVKIT V1** (9600 baud serial monitor).

---

## 4. Serial Output Protocol

The ESP32 transmits comma-separated telemetry lines at `9600` baud:

```text
DATA,HEART_RATE_BPM,TEMPERATURE_C
```

Examples from hardware testing:
```text
DATA,0,23.12
DATA,94.2,28.62
DATA,90.4,31.37
```

- `DATA,0,...` means no valid heartbeat / finger not properly placed on MAX30102. The web dashboard never displays `0 BPM` as a heart rate; it prompts *"Place your finger properly on the MAX30102 sensor."*
- `TEMPERATURE_C` is labelled **DS18B20 Sensor Temperature** (physical probe reading, not clinically validated core body temperature).

---

## 5. Guru Meditation & MAX30102 Failure Prevention

Common causes of ESP32 Guru Meditation panics and MAX30102 detection failures on this hardware setup, and how `hardware/bioprint_esp32/bioprint_esp32.ino` resolves them:

1. **I2C Bus Hang / Watchdog Reset**: Fixed by calling `Wire.begin(21, 22)`, lowering clock to `100000` Hz (`100 kHz`), and enabling `Wire.setTimeOut(50)` so loose jumper wires do not lock the I2C peripheral.
2. **Halting `while(1)` on Sensor Error**: Removed infinite lockups when `particleSensor.begin()` fails. The firmware emits `#WARN,MAX30102_NOT_DETECTED`, retries MAX30102 every 5 seconds, and keeps DS18B20 temperature streaming continuously.
3. **Blocking `requestTemperatures()`**: Switched DallasTemperature to non-blocking `setWaitForConversion(false)` so the 750 ms conversion window never stalls beat detection.
4. **Stack Canary / Heap Panics**: Avoided Arduino `String` allocations and omitted uncalibrated `spo2_algorithm.h` 100-sample `uint32_t` stack buffers.
5. **Division-by-Zero / Spurious Deltas**: Beat intervals outside `250 ms – 2500 ms` are ignored before computing `60.0 / (delta / 1000.0)`.
