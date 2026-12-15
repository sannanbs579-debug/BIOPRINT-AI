
import pandas as pd
import numpy as np
import os


# =====================================
# BIOPRINT-AI SENSOR DATA PROCESSING
# =====================================

def process_sensor_data(file_path):

    if not os.path.exists(file_path):
        print("Sensor data file not found!")
        return None

    try:
        data = pd.read_csv(file_path)

        if data.empty:
            print("Sensor data is empty!")
            return None

        numeric_data = data.select_dtypes(include=[np.number])

        if numeric_data.empty:
            print("No numerical sensor readings found!")
            return None

        features = {}

        for column in numeric_data.columns:
            values = numeric_data[column].dropna()

            if len(values) == 0:
                continue

            features[column + "_mean"] = values.mean()
            features[column + "_min"] = values.min()
            features[column + "_max"] = values.max()
            features[column + "_std"] = values.std()

        print("Sensor feature extraction completed!")

        return features

    except Exception as e:
        print("Sensor processing error:", e)
        return None


def get_output_folder():

    base_dir = os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))
    )

    output_folder = os.path.join(
        base_dir, "dataset", "processed_images"
    )

    os.makedirs(output_folder, exist_ok=True)

    return output_folder


# =====================================
# HEART RATE DEMO DATA
# =====================================

def generate_heart_rate_demo():

    np.random.seed(42)

    data = pd.DataFrame({
        "Reading": range(1, 21),
        "Heart_Rate_BPM": np.random.randint(65, 101, 20)
    })

    file_path = os.path.join(
        get_output_folder(), "heart_rate_demo.csv"
    )

    data.to_csv(file_path, index=False)

    print("\nHeart rate demo data saved:", file_path)

    return data


# =====================================
# SPO2 DEMO DATA
# =====================================

def generate_spo2_demo():

    np.random.seed(43)

    data = pd.DataFrame({
        "Reading": range(1, 21),
        "SpO2_Percent": np.random.randint(95, 101, 20)
    })

    file_path = os.path.join(
        get_output_folder(), "spo2_demo.csv"
    )

    data.to_csv(file_path, index=False)

    print("\nSpO2 demo data saved:", file_path)

    return data


# =====================================
# TEMPERATURE DEMO DATA
# =====================================

def generate_temperature_demo():

    np.random.seed(44)

    temperature = np.round(
        np.random.uniform(36.0, 37.5, 20), 1
    )

    data = pd.DataFrame({
        "Reading": range(1, 21),
        "Temperature_C": temperature
    })

    file_path = os.path.join(
        get_output_folder(), "temperature_demo.csv"
    )

    data.to_csv(file_path, index=False)

    print("\nTemperature demo data saved:", file_path)

    return data


# =====================================
# MAIN PROGRAM
# =====================================

if __name__ == "__main__":

    print("================================")
    print("       BIOPRINT AI SYSTEM")
    print("================================")

    print("\nGENERATING HEART RATE DATA")
    heart_data = generate_heart_rate_demo()
    print(heart_data)

    print("\nGENERATING SPO2 DATA")
    spo2_data = generate_spo2_demo()
    print(spo2_data)

    print("\nGENERATING TEMPERATURE DATA")
    temperature_data = generate_temperature_demo()
    print(temperature_data)

    print("\n================================")
    print("SENSOR PROCESSING COMPLETED")
    print("================================")

    print("\nIMPORTANT:")
    print("All readings are simulated demo values.")
    print("They are NOT real patient measurements.")
