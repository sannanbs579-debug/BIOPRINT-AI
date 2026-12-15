/*
 * BioPrint-AI — Stable ESP32 Sensor Firmware
 * Controller : DOIT ESP32 DEVKIT V1
 * Sensors    : MAX30102 (I2C: SDA=GPIO21, SCL=GPIO22)
 *              DS18B20  (OneWire: DATA=GPIO4 with 4.7k pull-up to 3.3V)
 * Serial     : 9600 baud, format: DATA,HEART_RATE_BPM,TEMPERATURE_C
 *
 * Stability & Guru Meditation Prevention Measures:
 * 1. Uses 100 kHz I2C with Wire.setTimeOut(50) to prevent I2C bus lockups.
 * 2. Never halts with while(1) if MAX30102 fails; continues DS18B20 monitoring
 *    and retries MAX30102 initialization every 5 seconds.
 * 3. Uses non-blocking DS18B20 conversion (setWaitForConversion(false)) so
 *    750 ms temperature conversions never block MAX30102 beat detection.
 * 4. Guards against division-by-zero, invalid deltas, and heap String fragmentation.
 * 5. Intentionally omits uncalibrated spo2_algorithm.h large stack buffers, which
 *    commonly cause ESP32 Core 1 stack canary Guru Meditation panics.
 */

#include <Wire.h>
#include "MAX30105.h"
#include "heartRate.h"
#include <OneWire.h>
#include <DallasTemperature.h>

// Pin Definitions (DOIT ESP32 DEVKIT V1)
static const int I2C_SDA_PIN = 21;
static const int I2C_SCL_PIN = 22;
static const int ONE_WIRE_BUS_PIN = 4;

// Sampling & Timing Constants
static const unsigned long SERIAL_BAUD = 9600;
static const unsigned long REPORT_INTERVAL_MS = 1000;
static const unsigned long TEMP_CONVERSION_MS = 850;
static const unsigned long MAX_RETRY_INTERVAL_MS = 5000;
static const long FINGER_IR_THRESHOLD = 50000;

static const uint8_t RATE_SIZE = 4;

MAX30105 particleSensor;
OneWire oneWire(ONE_WIRE_BUS_PIN);
DallasTemperature tempSensors(&oneWire);

bool max30102Ready = false;
bool ds18b20Ready = false;

byte rates[RATE_SIZE] = {0};
byte rateSpot = 0;
long lastBeatMs = 0;
float beatAvg = 0.0f;

float lastValidTempC = DEVICE_DISCONNECTED_C;
bool tempRequested = false;
unsigned long lastTempRequestMs = 0;
unsigned long lastReportMs = 0;
unsigned long lastMaxRetryMs = 0;

bool initMAX30102() {
    if (!particleSensor.begin(Wire, I2C_SPEED_STANDARD)) {
        return false;
    }
    // Moderate LED brightness & averaging for stable signal without overheating
    particleSensor.setup(0x1F, 4, 2, 100, 411, 4096);
    particleSensor.setPulseAmplitudeRed(0x0A);
    particleSensor.setPulseAmplitudeGreen(0);
    return true;
}

void resetHeartRateState() {
    for (uint8_t i = 0; i < RATE_SIZE; i++) {
        rates[i] = 0;
    }
    rateSpot = 0;
    lastBeatMs = 0;
    beatAvg = 0.0f;
}

void setup() {
    Serial.begin(SERIAL_BAUD);
    delay(200);

    // Initialize I2C explicitly with timeout protection against bus hangs
    Wire.begin(I2C_SDA_PIN, I2C_SCL_PIN);
    Wire.setClock(100000);
    Wire.setTimeOut(50);

    // Initialize DS18B20 in non-blocking mode
    tempSensors.begin();
    ds18b20Ready = (tempSensors.getDeviceCount() > 0);
    tempSensors.setResolution(12);
    tempSensors.setWaitForConversion(false);
    tempSensors.requestTemperatures();
    tempRequested = true;
    lastTempRequestMs = millis();

    // Initialize MAX30102 without halting on failure
    max30102Ready = initMAX30102();
    if (!max30102Ready) {
        Serial.println("#WARN,MAX30102_NOT_FOUND_CONTINUING_DS18B20");
    } else {
        Serial.println("#STATUS,MAX30102_AND_DS18B20_READY");
    }

    lastReportMs = millis();
    lastMaxRetryMs = millis();
}

void loop() {
    unsigned long now = millis();

    // 1. Retry MAX30102 initialization periodically if absent/disconnected
    if (!max30102Ready && (now - lastMaxRetryMs >= MAX_RETRY_INTERVAL_MS)) {
        lastMaxRetryMs = now;
        max30102Ready = initMAX30102();
        if (max30102Ready) {
            resetHeartRateState();
            Serial.println("#STATUS,MAX30102_RECOVERED");
        } else {
            Serial.println("#WARN,MAX30102_NOT_DETECTED");
        }
    }

    // 2. Read MAX30102 IR value and detect heartbeats safely
    if (max30102Ready) {
        long irValue = particleSensor.getIR();

        if (irValue < FINGER_IR_THRESHOLD) {
            // Finger removed or poor contact -> zero BPM (dashboard shows prompt)
            resetHeartRateState();
        } else if (checkForBeat(irValue)) {
            long delta = (long)(now - lastBeatMs);
            if (lastBeatMs > 0 && delta > 250 && delta < 2500) {
                float bpm = 60.0f / (delta / 1000.0f);
                if (bpm >= 35.0f && bpm <= 220.0f) {
                    rates[rateSpot++] = (byte)bpm;
                    rateSpot %= RATE_SIZE;

                    int sum = 0;
                    uint8_t validCount = 0;
                    for (uint8_t i = 0; i < RATE_SIZE; i++) {
                        if (rates[i] > 0) {
                            sum += rates[i];
                            validCount++;
                        }
                    }
                    if (validCount > 0) {
                        beatAvg = (float)sum / (float)validCount;
                    }
                }
            }
            lastBeatMs = now;
        }
    }

    // 3. Non-blocking DS18B20 temperature polling
    if (tempRequested && (now - lastTempRequestMs >= TEMP_CONVERSION_MS)) {
        float tempC = tempSensors.getTempCByIndex(0);
        if (tempC != DEVICE_DISCONNECTED_C && tempC >= -55.0f && tempC <= 125.0f) {
            lastValidTempC = tempC;
            ds18b20Ready = true;
        } else {
            ds18b20Ready = false;
        }
        tempSensors.requestTemperatures();
        lastTempRequestMs = now;
    }

    // 4. Emit DATA record every REPORT_INTERVAL_MS using fixed stack buffer
    if (now - lastReportMs >= REPORT_INTERVAL_MS) {
        lastReportMs = now;

        char lineBuf[48];
        if (ds18b20Ready && lastValidTempC != DEVICE_DISCONNECTED_C) {
            snprintf(lineBuf, sizeof(lineBuf), "DATA,%.1f,%.2f", beatAvg, lastValidTempC);
        } else {
            snprintf(lineBuf, sizeof(lineBuf), "DATA,%.1f,-127.00", beatAvg);
        }
        Serial.println(lineBuf);
    }

    delay(10); // Feed FreeRTOS IDLE watchdog cleanly
}
