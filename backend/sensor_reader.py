import serial
import time

PORT = "/dev/cu.usbserial-0001"
BAUD_RATE = 9600

try:
    esp32 = serial.Serial(PORT, BAUD_RATE, timeout=1)
    time.sleep(2)

    print("BIOPRINT-AI SENSOR CONNECTION STARTED")

    while True:
        line = esp32.readline().decode("utf-8", errors="ignore").strip()

        if line:
            print(line)

except serial.SerialException as error:
    print("Could not connect to ESP32:", error)

except KeyboardInterrupt:
    print("\nSensor reading stopped.")

finally:
    if "esp32" in locals() and esp32.is_open:
        esp32.close()



