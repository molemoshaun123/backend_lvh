import asyncio
import random
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
from database import (
    get_db, Crop, GreenhouseDevice, WeatherData, SimulationSession, 
    SensorReading, DeviceAction
)
import json

class AIGreenhouseEngine:
    """
    AI-powered greenhouse simulation engine that acts like a super-smart farmer.
    Monitors sensors, analyzes conditions, and automatically adjusts devices.
    """
    
    def __init__(self):
        self.is_running = False
        self.simulation_sessions: Dict[int, bool] = {}
        
    async def start_simulation(self, session_id: int, db: Session) -> bool:
        """Start AI simulation for a specific session"""
        try:
            session = db.query(SimulationSession).filter(SimulationSession.id == session_id).first()
            if not session:
                return False
                
            self.simulation_sessions[session_id] = True
            
            # Start the AI monitoring loop
            asyncio.create_task(self._ai_monitoring_loop(session_id, db))
            
            print(f"🤖 AI Engine started for session {session_id} - {session.session_name}")
            return True
            
        except Exception as e:
            print(f"❌ Error starting AI simulation: {e}")
            return False
    
    async def stop_simulation(self, session_id: int, db: Session) -> bool:
        """Stop AI simulation for a specific session"""
        try:
            if session_id in self.simulation_sessions:
                self.simulation_sessions[session_id] = False
                
            # Update session end time
            session = db.query(SimulationSession).filter(SimulationSession.id == session_id).first()
            if session:
                session.end_time = datetime.utcnow()
                session.is_active = False
                db.commit()
                
            print(f"🛑 AI Engine stopped for session {session_id}")
            return True
            
        except Exception as e:
            print(f"❌ Error stopping AI simulation: {e}")
            return False
    
    async def _ai_monitoring_loop(self, session_id: int, db: Session):
        """Main AI monitoring loop - the brain of the smart farmer"""
        while self.simulation_sessions.get(session_id, False):
            try:
                # Get session and crop data
                session = db.query(SimulationSession).filter(SimulationSession.id == session_id).first()
                if not session or not session.is_active:
                    break
                
                crop = session.crop
                
                # 1. Read current sensor data
                current_conditions = await self._read_sensors(session_id, db)
                
                # 2. Get target weather conditions for the season
                target_conditions = await self._get_target_conditions(crop, session.target_season, db)
                
                # 3. AI Decision Making - analyze and decide actions
                ai_decisions = await self._ai_analyze_and_decide(
                    current_conditions, target_conditions, crop, session_id, db
                )
                
                # 4. Execute device actions based on AI decisions
                await self._execute_device_actions(ai_decisions, session_id, db)
                
                # 5. Log AI recommendations
                await self._log_ai_recommendations(session_id, ai_decisions, db)
                
                # Wait before next monitoring cycle (simulate real-time monitoring)
                await asyncio.sleep(10)  # Check every 10 seconds
                
            except Exception as e:
                print(f"❌ Error in AI monitoring loop: {e}")
                await asyncio.sleep(5)
    
    async def _read_sensors(self, session_id: int, db: Session) -> Dict:
        """Simulate reading sensors and get current greenhouse conditions"""
        # In a real system, this would read from actual IoT sensors
        # For simulation, we'll generate realistic sensor data
        
        # Get latest sensor readings or generate new ones
        latest_temp = db.query(SensorReading).filter(
            SensorReading.session_id == session_id,
            SensorReading.sensor_type == "temperature"
        ).order_by(SensorReading.timestamp.desc()).first()
        
        latest_humidity = db.query(SensorReading).filter(
            SensorReading.session_id == session_id,
            SensorReading.sensor_type == "humidity"
        ).order_by(SensorReading.timestamp.desc()).first()
        
        # Generate realistic sensor readings with some variation
        base_temp = latest_temp.value if latest_temp else 22.0
        base_humidity = latest_humidity.value if latest_humidity else 65.0
        
        current_temp = base_temp + random.uniform(-2, 2)
        current_humidity = base_humidity + random.uniform(-5, 5)
        current_light = random.uniform(8, 16)  # Light hours
        soil_moisture = random.uniform(40, 80)  # Percentage
        
        # Store new sensor readings
        sensor_readings = [
            SensorReading(session_id=session_id, sensor_type="temperature", 
                         value=current_temp, unit="°C", location="Zone A"),
            SensorReading(session_id=session_id, sensor_type="humidity", 
                         value=current_humidity, unit="%", location="Zone A"),
            SensorReading(session_id=session_id, sensor_type="light", 
                         value=current_light, unit="hours", location="Zone A"),
            SensorReading(session_id=session_id, sensor_type="soil_moisture", 
                         value=soil_moisture, unit="%", location="Zone A")
        ]
        
        db.add_all(sensor_readings)
        db.commit()
        
        return {
            "temperature": current_temp,
            "humidity": current_humidity,
            "light_hours": current_light,
            "soil_moisture": soil_moisture
        }
    
    async def _get_target_conditions(self, crop: Crop, season: str, db: Session) -> Dict:
        """Get target environmental conditions based on crop needs and real weather data"""
        from saws_api import get_current_weather_for_location
        import os
        
        # Try to get real weather data first if enabled
        enable_real_weather = os.getenv("ENABLE_REAL_WEATHER", "true").lower() == "true"
        location = os.getenv("DEFAULT_LOCATION", "johannesburg")
        
        weather_data = None
        
        if enable_real_weather:
            try:
                # Attempt to fetch real weather data
                real_weather = await get_current_weather_for_location(location)
                if real_weather and real_weather.get("source") != "Fallback_Simulation":
                    # Store real weather data in database
                    weather_data = WeatherData(
                        location=real_weather["location"],
                        temperature=real_weather["temperature"],
                        humidity=real_weather["humidity"],
                        wind_speed=real_weather["wind_speed"],
                        pressure=real_weather.get("pressure"),
                        season=season,
                        weather_condition=real_weather["weather_condition"],
                        source=real_weather["source"]
                    )
                    db.add(weather_data)
                    db.commit()
                    print(f"✅ Using real weather data: {real_weather['temperature']:.1f}°C, {real_weather['humidity']:.1f}% humidity")
            except Exception as e:
                print(f"⚠️ Failed to fetch real weather data: {e}")
        
        # Fallback to database or simulated data
        if not weather_data:
            # Get recent weather data for the season from database
            weather_data = db.query(WeatherData).filter(
                WeatherData.season == season
            ).order_by(WeatherData.timestamp.desc()).first()
            
            if not weather_data:
                # Generate simulated weather data as last resort
                seasonal_temps = {
                    "Summer": (25, 35),
                    "Winter": (10, 20),
                    "Spring": (18, 28),
                    "Autumn": (15, 25)
                }
                
                temp_range = seasonal_temps.get(season, (20, 25))
                weather_data = WeatherData(
                    location=f"{location.title()}, SA",
                    temperature=random.uniform(*temp_range),
                    humidity=random.uniform(40, 80),
                    wind_speed=random.uniform(5, 20),
                    season=season,
                    weather_condition="Clear",
                    source="Simulated_Fallback"
                )
                db.add(weather_data)
                db.commit()
                print(f"⚠️ Using simulated weather data: {weather_data.temperature:.1f}°C")
        
        # Combine crop ideal conditions with weather data
        return {
            "target_temp_min": float(crop.ideal_temp_min),
            "target_temp_max": float(crop.ideal_temp_max),
            "target_humidity_min": float(crop.ideal_humidity_min),
            "target_humidity_max": float(crop.ideal_humidity_max),
            "target_light_hours": float(crop.ideal_light_hours),
            "seasonal_temp": weather_data.temperature,
            "seasonal_humidity": weather_data.humidity,
            "wind_speed": weather_data.wind_speed,
            "weather_source": weather_data.source
        }
    
    async def _ai_analyze_and_decide(self, current: Dict, target: Dict, 
                                   crop: Crop, session_id: int, db: Session) -> List[Dict]:
        """
        AI Brain: Analyze current vs target conditions and make smart decisions
        This is where the AI acts like a super-smart farmer
        """
        decisions = []
        
        # Temperature Analysis
        if current["temperature"] < target["target_temp_min"]:
            # Too cold - need heating
            heating_needed = target["target_temp_min"] - current["temperature"]
            heater_intensity = min(100, heating_needed * 20)  # Scale to percentage
            
            decisions.append({
                "device_type": "heater",
                "action": "adjust_intensity",
                "intensity": heater_intensity,
                "reason": f"Temperature {current['temperature']:.1f}°C is below optimal range for {crop.name}. Increasing heating to {heater_intensity:.0f}%"
            })
            
        elif current["temperature"] > target["target_temp_max"]:
            # Too hot - need cooling
            cooling_needed = current["temperature"] - target["target_temp_max"]
            ac_intensity = min(100, cooling_needed * 15)
            fan_speed = min(100, cooling_needed * 25)
            
            decisions.append({
                "device_type": "AC",
                "action": "adjust_intensity", 
                "intensity": ac_intensity,
                "reason": f"Temperature {current['temperature']:.1f}°C is above optimal range. Activating AC at {ac_intensity:.0f}%"
            })
            
            decisions.append({
                "device_type": "fan",
                "action": "adjust_intensity",
                "intensity": fan_speed,
                "reason": f"Increasing air circulation to help cooling. Fan speed: {fan_speed:.0f}%"
            })
        
        # Humidity Analysis
        if current["humidity"] < target["target_humidity_min"]:
            # Too dry - need misting
            humidity_deficit = target["target_humidity_min"] - current["humidity"]
            mist_intensity = min(100, humidity_deficit * 2)
            
            decisions.append({
                "device_type": "sprinkler",
                "action": "adjust_intensity",
                "intensity": mist_intensity,
                "reason": f"Humidity {current['humidity']:.1f}% is too low for {crop.name}. Activating misting system at {mist_intensity:.0f}%"
            })
            
        elif current["humidity"] > target["target_humidity_max"]:
            # Too humid - increase ventilation
            humidity_excess = current["humidity"] - target["target_humidity_max"]
            fan_speed = min(100, humidity_excess * 3)
            
            decisions.append({
                "device_type": "fan",
                "action": "adjust_intensity",
                "intensity": fan_speed,
                "reason": f"Humidity {current['humidity']:.1f}% is too high. Increasing ventilation to {fan_speed:.0f}%"
            })
        
        # Light Analysis
        if current["light_hours"] < target["target_light_hours"]:
            # Need more light
            light_deficit = target["target_light_hours"] - current["light_hours"]
            led_intensity = min(100, (light_deficit / target["target_light_hours"]) * 100)
            
            decisions.append({
                "device_type": "LED",
                "action": "adjust_intensity",
                "intensity": led_intensity,
                "reason": f"Light exposure {current['light_hours']:.1f}h is below {crop.name} requirement of {target['target_light_hours']:.1f}h. Increasing LED to {led_intensity:.0f}%"
            })
        
        # Soil Moisture Analysis
        if current["soil_moisture"] < 50:
            # Soil too dry - need watering
            water_intensity = min(100, (50 - current["soil_moisture"]) * 2)
            
            decisions.append({
                "device_type": "sprinkler",
                "action": "water_plants",
                "intensity": water_intensity,
                "reason": f"Soil moisture {current['soil_moisture']:.1f}% is low. Activating irrigation at {water_intensity:.0f}%"
            })
        
        return decisions
    
    async def _execute_device_actions(self, decisions: List[Dict], session_id: int, db: Session):
        """Execute the AI decisions by controlling greenhouse devices"""
        for decision in decisions:
            try:
                # Find appropriate device
                device = db.query(GreenhouseDevice).filter(
                    GreenhouseDevice.device_type == decision["device_type"],
                    GreenhouseDevice.is_active == True
                ).first()
                
                if device:
                    # Store previous setting
                    previous_setting = device.current_setting
                    
                    # Update device setting
                    device.current_setting = decision["intensity"]
                    device.updated_at = datetime.utcnow()
                    
                    # Log the action
                    action = DeviceAction(
                        session_id=session_id,
                        device_id=device.id,
                        action_type=decision["action"],
                        previous_setting=previous_setting,
                        new_setting=decision["intensity"],
                        reason=decision["reason"]
                    )
                    
                    db.add(action)
                    db.commit()
                    
                    print(f"🤖 AI Action: {device.device_name} -> {decision['intensity']:.0f}% | {decision['reason']}")
                    
            except Exception as e:
                print(f"❌ Error executing device action: {e}")
    
    async def _log_ai_recommendations(self, session_id: int, decisions: List[Dict], db: Session):
        """Log AI recommendations to the simulation session"""
        try:
            session = db.query(SimulationSession).filter(SimulationSession.id == session_id).first()
            if session:
                # Update AI recommendations
                current_recommendations = session.ai_recommendations or []
                
                new_recommendation = {
                    "timestamp": datetime.utcnow().isoformat(),
                    "decisions_count": len(decisions),
                    "actions": [d["reason"] for d in decisions]
                }
                
                current_recommendations.append(new_recommendation)
                
                # Keep only last 10 recommendations
                if len(current_recommendations) > 10:
                    current_recommendations = current_recommendations[-10:]
                
                session.ai_recommendations = current_recommendations
                db.commit()
                
        except Exception as e:
            print(f"❌ Error logging AI recommendations: {e}")

# Global AI engine instance
ai_engine = AIGreenhouseEngine()