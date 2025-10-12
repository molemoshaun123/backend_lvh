"""
Advanced Greenhouse Simulation Engine with AI Learning Capabilities
Integrates with the existing AI engine to provide sophisticated environmental modeling
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from scipy import optimize
import json
import asyncio
from sqlalchemy.orm import Session

# Import existing database models
from database import (
    Crop, GreenhouseDevice, WeatherData, SimulationSession, 
    SensorReading, DeviceAction, get_db
)

@dataclass
class EnvironmentalState:
    """Represents the current state of the greenhouse environment"""
    temperature: float
    humidity: float
    light_intensity: float
    co2_level: float
    soil_moisture: float
    ph_level: float
    wind_speed: float
    timestamp: datetime

@dataclass
class CropGrowthModel:
    """Mathematical model for crop growth based on environmental factors"""
    crop_type: str
    optimal_temp_range: Tuple[float, float]
    optimal_humidity_range: Tuple[float, float]
    optimal_light_hours: float
    optimal_co2_level: float
    optimal_ph_range: Tuple[float, float]
    growth_rate_base: float
    stress_tolerance: Dict[str, float]

@dataclass
class SimulationParameters:
    """Parameters for running advanced simulations"""
    time_step: int = 3600  # seconds (1 hour)
    simulation_duration: int = 86400 * 30  # 30 days in seconds
    weather_variability: float = 0.1
    device_efficiency: float = 0.85
    energy_cost_per_kwh: float = 0.12

class AdvancedGreenhouseSimulator:
    """
    Advanced simulation engine that models complex greenhouse dynamics
    """
    
    def __init__(self):
        self.crop_models = self._initialize_crop_models()
        self.simulation_history: List[EnvironmentalState] = []
        self.energy_consumption_log: List[Dict] = []
        self.growth_predictions: Dict[str, List[float]] = {}
        
    def _initialize_crop_models(self) -> Dict[str, CropGrowthModel]:
        """Initialize mathematical models for different crop types"""
        return {
            "tomato": CropGrowthModel(
                crop_type="tomato",
                optimal_temp_range=(18.0, 24.0),
                optimal_humidity_range=(60.0, 70.0),
                optimal_light_hours=14.0,
                optimal_co2_level=1000.0,
                optimal_ph_range=(6.0, 6.8),
                growth_rate_base=0.05,  # 5% per day under optimal conditions
                stress_tolerance={
                    "temperature": 0.8,
                    "humidity": 0.7,
                    "light": 0.6,
                    "co2": 0.5,
                    "ph": 0.9
                }
            ),
            "lettuce": CropGrowthModel(
                crop_type="lettuce",
                optimal_temp_range=(15.0, 20.0),
                optimal_humidity_range=(50.0, 60.0),
                optimal_light_hours=12.0,
                optimal_co2_level=800.0,
                optimal_ph_range=(6.0, 7.0),
                growth_rate_base=0.08,
                stress_tolerance={
                    "temperature": 0.6,
                    "humidity": 0.8,
                    "light": 0.7,
                    "co2": 0.4,
                    "ph": 0.8
                }
            ),
            "cucumber": CropGrowthModel(
                crop_type="cucumber",
                optimal_temp_range=(20.0, 26.0),
                optimal_humidity_range=(70.0, 80.0),
                optimal_light_hours=16.0,
                optimal_co2_level=1200.0,
                optimal_ph_range=(5.8, 6.2),
                growth_rate_base=0.06,
                stress_tolerance={
                    "temperature": 0.7,
                    "humidity": 0.9,
                    "light": 0.8,
                    "co2": 0.6,
                    "ph": 0.7
                }
            )
        }
    
    def calculate_growth_rate(self, crop_model: CropGrowthModel, 
                            env_state: EnvironmentalState) -> float:
        """
        Calculate crop growth rate based on current environmental conditions
        Uses a multi-factor stress model
        """
        # Temperature stress factor
        temp_stress = self._calculate_stress_factor(
            env_state.temperature,
            crop_model.optimal_temp_range,
            crop_model.stress_tolerance["temperature"]
        )
        
        # Humidity stress factor
        humidity_stress = self._calculate_stress_factor(
            env_state.humidity,
            crop_model.optimal_humidity_range,
            crop_model.stress_tolerance["humidity"]
        )
        
        # Light stress factor (assuming 24-hour cycle)
        daily_light_hours = env_state.light_intensity / 100 * 24
        light_stress = self._calculate_light_stress(
            daily_light_hours,
            crop_model.optimal_light_hours,
            crop_model.stress_tolerance["light"]
        )
        
        # CO2 stress factor
        co2_stress = self._calculate_co2_stress(
            env_state.co2_level,
            crop_model.optimal_co2_level,
            crop_model.stress_tolerance["co2"]
        )
        
        # pH stress factor
        ph_stress = self._calculate_stress_factor(
            env_state.ph_level,
            crop_model.optimal_ph_range,
            crop_model.stress_tolerance["ph"]
        )
        
        # Combined stress factor (multiplicative model)
        combined_stress = temp_stress * humidity_stress * light_stress * co2_stress * ph_stress
        
        # Growth rate with stress applied
        growth_rate = crop_model.growth_rate_base * combined_stress
        
        return max(0.0, growth_rate)  # Growth rate cannot be negative
    
    def _calculate_stress_factor(self, current_value: float, 
                               optimal_range: Tuple[float, float],
                               tolerance: float) -> float:
        """Calculate stress factor for a parameter with an optimal range"""
        min_val, max_val = optimal_range
        
        if min_val <= current_value <= max_val:
            return 1.0  # No stress
        
        if current_value < min_val:
            deviation = (min_val - current_value) / min_val
        else:
            deviation = (current_value - max_val) / max_val
        
        # Exponential decay based on tolerance
        stress_factor = np.exp(-deviation / tolerance)
        return max(0.0, stress_factor)
    
    def _calculate_light_stress(self, daily_light_hours: float, 
                              optimal_hours: float, tolerance: float) -> float:
        """Calculate light stress factor"""
        if daily_light_hours >= optimal_hours:
            return 1.0
        
        light_ratio = daily_light_hours / optimal_hours
        stress_factor = light_ratio ** (1 - tolerance)
        return max(0.0, stress_factor)
    
    def _calculate_co2_stress(self, current_co2: float, 
                            optimal_co2: float, tolerance: float) -> float:
        """Calculate CO2 stress factor (CO2 enhancement effect)"""
        if current_co2 >= optimal_co2:
            # CO2 enhancement up to a point
            enhancement = min(1.5, current_co2 / optimal_co2)
            return enhancement
        
        co2_ratio = current_co2 / optimal_co2
        stress_factor = co2_ratio ** (1 - tolerance)
        return max(0.1, stress_factor)  # Minimum 10% growth rate
    
    def simulate_environmental_dynamics(self, 
                                      initial_state: EnvironmentalState,
                                      device_actions: List[Dict],
                                      weather_data: Optional[Dict] = None,
                                      duration_hours: int = 24) -> List[EnvironmentalState]:
        """
        Simulate environmental changes over time considering:
        - Device actions (heating, cooling, irrigation, etc.)
        - Weather influences
        - Natural environmental dynamics
        """
        states = [initial_state]
        current_state = initial_state
        
        for hour in range(1, duration_hours + 1):
            # Apply device effects
            new_state = self._apply_device_effects(current_state, device_actions)
            
            # Apply weather influences
            if weather_data:
                new_state = self._apply_weather_effects(new_state, weather_data, hour)
            
            # Apply natural dynamics (heat loss, moisture evaporation, etc.)
            new_state = self._apply_natural_dynamics(new_state)
            
            # Add some realistic noise
            new_state = self._add_environmental_noise(new_state)
            
            # Update timestamp
            new_state.timestamp = initial_state.timestamp + timedelta(hours=hour)
            
            states.append(new_state)
            current_state = new_state
        
        return states
    
    def _apply_device_effects(self, state: EnvironmentalState, 
                            device_actions: List[Dict]) -> EnvironmentalState:
        """Apply the effects of device actions on environmental state"""
        new_state = EnvironmentalState(**state.__dict__)
        
        for action in device_actions:
            device_type = action.get("device_type", "").lower()
            intensity = action.get("intensity", 0) / 100.0  # Convert percentage to ratio
            
            if device_type == "heater":
                # Heating effect
                temp_increase = intensity * 5.0  # Max 5°C increase per hour
                new_state.temperature += temp_increase
                # Heating reduces humidity
                new_state.humidity = max(20, new_state.humidity - intensity * 10)
                
            elif device_type == "ac" or device_type == "cooler":
                # Cooling effect
                temp_decrease = intensity * 4.0  # Max 4°C decrease per hour
                new_state.temperature -= temp_decrease
                # Cooling can increase humidity
                new_state.humidity = min(95, new_state.humidity + intensity * 5)
                
            elif device_type == "humidifier":
                # Humidity increase
                humidity_increase = intensity * 20.0  # Max 20% increase per hour
                new_state.humidity = min(95, new_state.humidity + humidity_increase)
                
            elif device_type == "dehumidifier":
                # Humidity decrease
                humidity_decrease = intensity * 15.0  # Max 15% decrease per hour
                new_state.humidity = max(20, new_state.humidity - humidity_decrease)
                
            elif device_type == "irrigation":
                # Irrigation affects soil moisture and humidity
                moisture_increase = intensity * 30.0  # Max 30% increase per hour
                new_state.soil_moisture = min(100, new_state.soil_moisture + moisture_increase)
                new_state.humidity = min(95, new_state.humidity + intensity * 8)
                
            elif device_type == "led_lights":
                # LED lights affect light intensity and temperature
                light_increase = intensity * 50.0  # Max 50% increase
                new_state.light_intensity = min(100, new_state.light_intensity + light_increase)
                # LEDs generate some heat
                new_state.temperature += intensity * 2.0
                
            elif device_type == "co2_generator":
                # CO2 generation
                co2_increase = intensity * 500.0  # Max 500 ppm increase per hour
                new_state.co2_level = min(2000, new_state.co2_level + co2_increase)
        
        return new_state
    
    def _apply_weather_effects(self, state: EnvironmentalState, 
                             weather_data: Dict, hour: int) -> EnvironmentalState:
        """Apply external weather influences on greenhouse environment"""
        new_state = EnvironmentalState(**state.__dict__)
        
        external_temp = weather_data.get("temperature", 20.0)
        external_humidity = weather_data.get("humidity", 60.0)
        wind_speed = weather_data.get("wind_speed", 2.0)
        solar_radiation = weather_data.get("solar_radiation", 50.0)
        
        # Temperature influence (greenhouse insulation factor)
        insulation_factor = 0.1  # 10% influence from external temperature
        temp_diff = (external_temp - new_state.temperature) * insulation_factor
        new_state.temperature += temp_diff
        
        # Humidity influence through ventilation
        ventilation_factor = wind_speed * 0.05  # Wind increases air exchange
        humidity_diff = (external_humidity - new_state.humidity) * ventilation_factor
        new_state.humidity += humidity_diff
        
        # Solar radiation affects light intensity and temperature
        if 6 <= hour % 24 <= 18:  # Daytime hours
            solar_factor = solar_radiation / 100.0
            new_state.light_intensity = min(100, new_state.light_intensity + solar_factor * 30)
            new_state.temperature += solar_factor * 3.0
        
        # Wind affects CO2 levels (natural ventilation)
        co2_reduction = wind_speed * 20.0  # Wind reduces CO2 concentration
        new_state.co2_level = max(400, new_state.co2_level - co2_reduction)
        
        return new_state
    
    def _apply_natural_dynamics(self, state: EnvironmentalState) -> EnvironmentalState:
        """Apply natural environmental dynamics"""
        new_state = EnvironmentalState(**state.__dict__)
        
        # Natural heat loss
        heat_loss_rate = 0.02  # 2% per hour
        ambient_temp = 20.0  # Assume 20°C ambient
        temp_diff = new_state.temperature - ambient_temp
        new_state.temperature -= temp_diff * heat_loss_rate
        
        # Moisture evaporation
        evaporation_rate = 0.01 * (new_state.temperature - 15) / 10  # Temperature dependent
        new_state.soil_moisture = max(0, new_state.soil_moisture - evaporation_rate * 100)
        
        # Natural CO2 consumption by plants (if any)
        co2_consumption = 10.0  # 10 ppm per hour base consumption
        new_state.co2_level = max(350, new_state.co2_level - co2_consumption)
        
        # Light intensity decay (if no artificial lighting)
        light_decay = 0.05  # 5% decay per hour
        new_state.light_intensity = max(0, new_state.light_intensity - light_decay * 100)
        
        return new_state
    
    def _add_environmental_noise(self, state: EnvironmentalState) -> EnvironmentalState:
        """Add realistic environmental noise to simulate sensor variations"""
        new_state = EnvironmentalState(**state.__dict__)
        
        # Add small random variations
        new_state.temperature += np.random.normal(0, 0.2)
        new_state.humidity += np.random.normal(0, 1.0)
        new_state.light_intensity += np.random.normal(0, 2.0)
        new_state.co2_level += np.random.normal(0, 20.0)
        new_state.soil_moisture += np.random.normal(0, 1.5)
        new_state.ph_level += np.random.normal(0, 0.1)
        
        # Ensure values stay within realistic bounds
        new_state.temperature = max(-10, min(50, new_state.temperature))
        new_state.humidity = max(0, min(100, new_state.humidity))
        new_state.light_intensity = max(0, min(100, new_state.light_intensity))
        new_state.co2_level = max(300, min(3000, new_state.co2_level))
        new_state.soil_moisture = max(0, min(100, new_state.soil_moisture))
        new_state.ph_level = max(4.0, min(9.0, new_state.ph_level))
        
        return new_state
    
    def optimize_device_settings(self, 
                                crop_type: str,
                                current_state: EnvironmentalState,
                                target_conditions: Dict,
                                available_devices: List[str]) -> Dict[str, float]:
        """
        Use optimization algorithms to find optimal device settings
        """
        if crop_type not in self.crop_models:
            raise ValueError(f"Unknown crop type: {crop_type}")
        
        crop_model = self.crop_models[crop_type]
        
        def objective_function(device_settings):
            """Objective function to minimize (negative growth rate)"""
            # Simulate device effects
            simulated_state = self._apply_device_effects(
                current_state, 
                self._settings_to_actions(device_settings, available_devices)
            )
            
            # Calculate growth rate
            growth_rate = self.calculate_growth_rate(crop_model, simulated_state)
            
            # Add energy cost penalty
            energy_cost = sum(device_settings) * 0.01  # Simple energy cost model
            
            # Return negative growth rate (for minimization) plus energy cost
            return -(growth_rate - energy_cost)
        
        # Define bounds for device settings (0-100% intensity)
        bounds = [(0, 100) for _ in available_devices]
        
        # Initial guess (all devices at 50%)
        initial_guess = [50.0] * len(available_devices)
        
        # Optimize using scipy
        result = optimize.minimize(
            objective_function,
            initial_guess,
            bounds=bounds,
            method='L-BFGS-B'
        )
        
        # Convert result to device settings dictionary
        optimal_settings = {}
        for i, device in enumerate(available_devices):
            optimal_settings[device] = result.x[i]
        
        return optimal_settings
    
    def _settings_to_actions(self, settings: List[float], devices: List[str]) -> List[Dict]:
        """Convert optimization settings to device actions"""
        actions = []
        for i, device in enumerate(devices):
            actions.append({
                "device_type": device,
                "intensity": settings[i],
                "action": "adjust_intensity"
            })
        return actions
    
    def predict_yield(self, 
                     crop_type: str,
                     environmental_history: List[EnvironmentalState],
                     growth_period_days: int = 90) -> Dict[str, Any]:
        """
        Predict crop yield based on environmental history and growth modeling
        """
        if crop_type not in self.crop_models:
            raise ValueError(f"Unknown crop type: {crop_type}")
        
        crop_model = self.crop_models[crop_type]
        
        # Calculate average growth rate over the period
        total_growth = 0.0
        stress_events = 0
        
        for state in environmental_history:
            growth_rate = self.calculate_growth_rate(crop_model, state)
            total_growth += growth_rate
            
            # Count stress events (growth rate < 80% of optimal)
            if growth_rate < crop_model.growth_rate_base * 0.8:
                stress_events += 1
        
        # Average daily growth rate
        avg_daily_growth = total_growth / len(environmental_history) if environmental_history else 0
        
        # Predict final yield (simplified model)
        base_yield = 100.0  # Base yield units
        growth_factor = (avg_daily_growth / crop_model.growth_rate_base) * growth_period_days
        stress_penalty = stress_events * 0.02  # 2% penalty per stress event
        
        predicted_yield = base_yield * growth_factor * (1 - stress_penalty)
        
        # Calculate confidence based on environmental stability
        environmental_variance = self._calculate_environmental_variance(environmental_history)
        confidence = max(0.5, 1.0 - environmental_variance)
        
        return {
            "predicted_yield": max(0, predicted_yield),
            "confidence": confidence,
            "avg_daily_growth_rate": avg_daily_growth,
            "stress_events": stress_events,
            "growth_factor": growth_factor,
            "recommendations": self._generate_yield_recommendations(
                crop_model, environmental_history
            )
        }
    
    def _calculate_environmental_variance(self, history: List[EnvironmentalState]) -> float:
        """Calculate environmental stability variance"""
        if len(history) < 2:
            return 0.0
        
        temps = [state.temperature for state in history]
        humidities = [state.humidity for state in history]
        
        temp_variance = np.var(temps) / 100.0  # Normalize
        humidity_variance = np.var(humidities) / 1000.0  # Normalize
        
        return (temp_variance + humidity_variance) / 2.0
    
    def _generate_yield_recommendations(self, 
                                     crop_model: CropGrowthModel,
                                     history: List[EnvironmentalState]) -> List[str]:
        """Generate recommendations to improve yield"""
        recommendations = []
        
        if not history:
            return ["No environmental data available for analysis"]
        
        # Analyze recent conditions
        recent_states = history[-24:] if len(history) >= 24 else history
        
        avg_temp = np.mean([s.temperature for s in recent_states])
        avg_humidity = np.mean([s.humidity for s in recent_states])
        avg_light = np.mean([s.light_intensity for s in recent_states])
        avg_co2 = np.mean([s.co2_level for s in recent_states])
        
        # Temperature recommendations
        if avg_temp < crop_model.optimal_temp_range[0]:
            recommendations.append(
                f"🌡️ Increase temperature by {crop_model.optimal_temp_range[0] - avg_temp:.1f}°C for optimal growth"
            )
        elif avg_temp > crop_model.optimal_temp_range[1]:
            recommendations.append(
                f"❄️ Decrease temperature by {avg_temp - crop_model.optimal_temp_range[1]:.1f}°C for optimal growth"
            )
        
        # Humidity recommendations
        if avg_humidity < crop_model.optimal_humidity_range[0]:
            recommendations.append(
                f"💧 Increase humidity by {crop_model.optimal_humidity_range[0] - avg_humidity:.1f}% for optimal growth"
            )
        elif avg_humidity > crop_model.optimal_humidity_range[1]:
            recommendations.append(
                f"🌬️ Decrease humidity by {avg_humidity - crop_model.optimal_humidity_range[1]:.1f}% for optimal growth"
            )
        
        # Light recommendations
        daily_light_hours = avg_light / 100 * 24
        if daily_light_hours < crop_model.optimal_light_hours:
            recommendations.append(
                f"💡 Increase daily light exposure by {crop_model.optimal_light_hours - daily_light_hours:.1f} hours"
            )
        
        # CO2 recommendations
        if avg_co2 < crop_model.optimal_co2_level:
            recommendations.append(
                f"🌱 Increase CO2 levels by {crop_model.optimal_co2_level - avg_co2:.0f} ppm for enhanced growth"
            )
        
        return recommendations if recommendations else ["Current conditions are optimal for growth! 🌟"]

# Global instance
advanced_simulator = AdvancedGreenhouseSimulator()