import serial
import time

PORT = "/dev/cu.usbserial-0001"

try:
    esp32 = serial.Serial(PORT, 9600, timeout=1)
    time.sleep(2)
    print("BIOPRINT-AI CONNECTED TO ESP32")

    while True:
        line = esp32.readline().decode("utf-8", errors="ignore").strip()
        if line:
            print(line)

except Exception as error:
    print("Error:", error)

finally:
    if "esp32" in locals() and esp32.is_open:
        esp32.close()