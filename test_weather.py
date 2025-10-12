#!/usr/bin/env python3
"""
Test script to verify weather simulation improvements
"""
import asyncio
import requests
import json
from datetime import datetime

def test_weather_endpoint():
    """Test the improved weather endpoint"""
    print("🌤️ Testing Weather Simulation Improvements")
    print("=" * 50)
    
    try:
        # Test current weather endpoint
        print("\n1. Testing /weather/current endpoint...")
        response = requests.get("http://localhost:8000/weather/current")
        
        if response.status_code == 200:
            weather_data = response.json()
            print("✅ Weather endpoint working!")
            print(f"📍 Location: {weather_data.get('location', 'Unknown')}")
            print(f"🌡️ Temperature: {weather_data.get('temperature', 0):.1f}°C")
            print(f"💧 Humidity: {weather_data.get('humidity', 0):.1f}%")
            print(f"💨 Wind Speed: {weather_data.get('wind_speed', 0):.1f} km/h")
            print(f"📊 Pressure: {weather_data.get('pressure', 0):.1f} hPa")
            print(f"🌤️ Condition: {weather_data.get('weather_condition', 'Unknown')}")
            print(f"📡 Source: {weather_data.get('source', 'Unknown')}")
            print(f"⏰ Timestamp: {weather_data.get('timestamp', 'Unknown')}")
            
            # Check if using real weather data
            source = weather_data.get('source', '')
            if 'WeatherAPI' in source or 'SAWS' in source:
                print("🎉 SUCCESS: Using real weather data!")
            elif 'Fallback' in source or 'Simulated' in source:
                print("⚠️ INFO: Using simulated weather data (API unavailable)")
            else:
                print("❓ UNKNOWN: Weather data source unclear")
                
        else:
            print(f"❌ Weather endpoint failed: {response.status_code}")
            print(f"Response: {response.text}")
            
    except Exception as e:
        print(f"❌ Error testing weather endpoint: {e}")
    
    print("\n" + "=" * 50)
    print("🏁 Weather simulation test completed!")

if __name__ == "__main__":
    test_weather_endpoint()