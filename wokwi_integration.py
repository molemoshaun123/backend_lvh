from selenium import webdriver
from selenium.webdriver.common.by import By
import time
import os
import re
import json
import requests
from datetime import datetime

# Configuration
WOKWI_PROJECT_URL = "https://wokwi.com/projects/435022933128297473"
API_ENDPOINT = "http://localhost:8000/api/wokwi/sensor-data"
OUTPUT_DIR = "wokwi_terminal_data"
DEVICE_ID = "wokwi_greenhouse_sim"

# Create output directory
os.makedirs(OUTPUT_DIR, exist_ok=True)
output_file = os.path.join(OUTPUT_DIR, "terminal_output.txt")
json_file = os.path.join(OUTPUT_DIR, "sensor_data.json")

def send_to_api(sensor_type, value, unit):
    """Send sensor data to the backend API"""
    try:
        data = {
            "device_id": DEVICE_ID,
            "sensor_type": sensor_type,
            "value": float(value),
            "unit": unit,
            "timestamp": datetime.now().isoformat(),
            "source": "wokwi_simulation"
        }
        
        response = requests.post(API_ENDPOINT, json=data, timeout=5)
        if response.status_code == 200:
            print(f"✓ Sent {sensor_type}: {value}{unit} to API")
        else:
            print(f"✗ API Error: {response.status_code}")
            
    except requests.exceptions.RequestException as e:
        print(f"✗ Network Error: {e}")
    except Exception as e:
        print(f"✗ Error sending to API: {e}")

def parse_and_store_data(line):
    """Parse sensor data from terminal line and store it"""
    try:
        # Parse different sensor types
        led_match = re.search(r"LED Intensity: (\d+\.?\d*)%", line)
        temp_match = re.search(r"Temperature: (\d+\.?\d*)°C", line)
        brightness_match = re.search(r"Brightness: (\d+\.?\d*)%", line)
        humidity_match = re.search(r"Humidity: (\d+\.?\d*)%", line)
        soil_match = re.search(r"Soil Moisture: (\d+\.?\d*)%", line)
        
        timestamp = datetime.now().isoformat()
        
        # Store data locally and send to API
        sensor_data = []
        
        if led_match:
            value = led_match.group(1)
            sensor_data.append({
                "timestamp": timestamp,
                "sensor_type": "led_intensity",
                "value": float(value),
                "unit": "%"
            })
            send_to_api("led_intensity", value, "%")
            
        if temp_match:
            value = temp_match.group(1)
            sensor_data.append({
                "timestamp": timestamp,
                "sensor_type": "temperature",
                "value": float(value),
                "unit": "°C"
            })
            send_to_api("temperature", value, "°C")
            
        if brightness_match:
            value = brightness_match.group(1)
            sensor_data.append({
                "timestamp": timestamp,
                "sensor_type": "brightness",
                "value": float(value),
                "unit": "%"
            })
            send_to_api("brightness", value, "%")
            
        if humidity_match:
            value = humidity_match.group(1)
            sensor_data.append({
                "timestamp": timestamp,
                "sensor_type": "humidity",
                "value": float(value),
                "unit": "%"
            })
            send_to_api("humidity", value, "%")
            
        if soil_match:
            value = soil_match.group(1)
            sensor_data.append({
                "timestamp": timestamp,
                "sensor_type": "soil_moisture",
                "value": float(value),
                "unit": "%"
            })
            send_to_api("soil_moisture", value, "%")
        
        # Save to JSON file
        if sensor_data:
            try:
                # Load existing data
                existing_data = []
                if os.path.exists(json_file):
                    with open(json_file, "r", encoding="utf-8") as f:
                        existing_data = json.load(f)
                
                # Append new data
                existing_data.extend(sensor_data)
                
                # Save updated data
                with open(json_file, "w", encoding="utf-8") as f:
                    json.dump(existing_data, f, indent=2)
                    
            except Exception as e:
                print(f"✗ Error saving JSON: {e}")
        
        return sensor_data
        
    except Exception as e:
        print(f"✗ Error parsing data: {e}")
        return []

# Start Chrome WebDriver
print("🚀 Starting Wokwi IoT Data Monitor...")
print(f"📡 Connecting to: {WOKWI_PROJECT_URL}")
print(f"🔗 API Endpoint: {API_ENDPOINT}")

try:
    driver = webdriver.Chrome()
    driver.get(WOKWI_PROJECT_URL)
    
    # Wait for simulation to load
    print("⏳ Waiting for simulation to load...")
    time.sleep(10)
    
    # Track previous lines to only append new data
    previous_text = ""
    data_count = 0
    
    print("📊 Starting data collection...")
    print("Press Ctrl+C to stop")
    print("-" * 50)
    
    while True:
        try:
            # Find terminal element
            terminal = driver.find_element(By.CLASS_NAME, "xterm-rows")
            current_text = terminal.text
            
            # Only process new lines
            new_lines = current_text.replace(previous_text, "")
            if new_lines.strip():
                for line in new_lines.splitlines():
                    line = line.strip()
                    if any(keyword in line for keyword in ["LED Intensity", "Temperature", "Brightness", "Humidity", "Soil Moisture"]):
                        # Parse and store data
                        parsed_data = parse_and_store_data(line)
                        
                        if parsed_data:
                            data_count += len(parsed_data)
                            
                            # Save to text file
                            with open(output_file, "a", encoding="utf-8") as f:
                                f.write(f"{datetime.now().isoformat()} - {line}\n")
                            
                            print(f"📈 {line} (Total: {data_count} readings)")
            
            previous_text = current_text
            time.sleep(2)  # Check every 2 seconds
            
        except Exception as e:
            print(f"✗ Error during monitoring: {e}")
            time.sleep(5)  # Wait before retrying
            
except KeyboardInterrupt:
    print("\n🛑 Stopped by user")
    print(f"📊 Total data points collected: {data_count}")
    
except Exception as e:
    print(f"✗ Fatal Error: {e}")
    
finally:
    try:
        driver.quit()
        print("🔒 Browser closed")
    except:
        pass

print("✅ Wokwi integration completed")

# MERGE - Integration with Smart Greenhouse System Complete