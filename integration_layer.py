"""
Integration Layer for Smart Greenhouse System
Connects simulation, AI learning, and visualization components
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from sqlalchemy.orm import Session
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import asyncio
import json
from pydantic import BaseModel

# Import our new components
from advanced_simulation import (
    AdvancedGreenhouseSimulator, EnvironmentalState, 
    SimulationParameters, advanced_simulator
)
from ai_learning import GreenhouseAILearner, ai_learner
from visualization_api import GreenhouseVisualizer, greenhouse_visualizer

# Import existing components
from database import (
    get_db, SensorReading, SimulationSession, DeviceAction,
    Crop, GreenhouseDevice, WeatherData
)
from ai_engine import AIGreenhouseEngine

# Pydantic models for API requests/responses
class SimulationRequest(BaseModel):
    crop_type: str
    duration_hours: int = 24
    initial_conditions: Dict[str, float]
    device_settings: Dict[str, float] = {}
    weather_data: Optional[Dict[str, float]] = None

class AITrainingRequest(BaseModel):
    retrain_models: bool = True
    data_range_days: int = 30

class OptimizationRequest(BaseModel):
    crop_type: str
    current_conditions: Dict[str, float]
    available_devices: List[str]
    optimization_goal: str = "yield"  # "yield", "energy", "growth_rate"

class VisualizationRequest(BaseModel):
    chart_type: str
    data_range_hours: int = 24
    parameters: Dict[str, Any] = {}

# Create router for integration endpoints
integration_router = APIRouter(prefix="/api/integration", tags=["integration"])

class GreenhouseIntegrationManager:
    """
    Main integration manager that coordinates all components
    """
    
    def __init__(self):
        self.simulator = advanced_simulator
        self.ai_learner = ai_learner
        self.visualizer = greenhouse_visualizer
        self.ai_engine = AIGreenhouseEngine()
        
        # Cache for frequently accessed data
        self._sensor_data_cache = {}
        self._cache_timestamp = None
        self._cache_duration = timedelta(minutes=5)
    
    async def run_advanced_simulation(self, 
                                    request: SimulationRequest,
                                    db: Session) -> Dict[str, Any]:
        """
        Run advanced simulation with AI-enhanced parameters
        """
        try:
            # Create initial environmental state
            initial_state = EnvironmentalState(
                temperature=request.initial_conditions.get('temperature', 20.0),
                humidity=request.initial_conditions.get('humidity', 60.0),
                light_intensity=request.initial_conditions.get('light_intensity', 50.0),
                co2_level=request.initial_conditions.get('co2_level', 400.0),
                soil_moisture=request.initial_conditions.get('soil_moisture', 50.0),
                ph_level=request.initial_conditions.get('ph_level', 6.5),
                wind_speed=request.initial_conditions.get('wind_speed', 2.0),
                timestamp=datetime.now()
            )
            
            # Convert device settings to actions
            device_actions = []
            for device_type, intensity in request.device_settings.items():
                device_actions.append({
                    "device_type": device_type,
                    "intensity": intensity,
                    "action": "adjust_intensity"
                })
            
            # Run simulation
            simulation_states = self.simulator.simulate_environmental_dynamics(
                initial_state=initial_state,
                device_actions=device_actions,
                weather_data=request.weather_data,
                duration_hours=request.duration_hours
            )
            
            # Calculate growth predictions
            growth_prediction = self.simulator.predict_yield(
                crop_type=request.crop_type,
                environmental_history=simulation_states,
                growth_period_days=request.duration_hours // 24 or 1
            )
            
            # Optimize device settings if requested
            if request.device_settings:
                available_devices = list(request.device_settings.keys())
                optimal_settings = self.simulator.optimize_device_settings(
                    crop_type=request.crop_type,
                    current_state=simulation_states[-1],
                    target_conditions={},
                    available_devices=available_devices
                )
            else:
                optimal_settings = {}
            
            # Store simulation session in database
            session = SimulationSession(
                crop_type=request.crop_type,
                start_time=datetime.now(),
                end_time=datetime.now() + timedelta(hours=request.duration_hours),
                parameters=json.dumps(request.dict()),
                final_yield=growth_prediction.get('predicted_yield', 0),
                growth_rate=growth_prediction.get('avg_daily_growth_rate', 0),
                success_score=growth_prediction.get('confidence', 0)
            )
            db.add(session)
            db.commit()
            
            # Store sensor readings from simulation
            for i, state in enumerate(simulation_states[::6]):  # Every 6 hours
                reading = SensorReading(
                    session_id=session.id,
                    timestamp=state.timestamp,
                    temperature=state.temperature,
                    humidity=state.humidity,
                    light_intensity=state.light_intensity,
                    co2_level=state.co2_level,
                    soil_moisture=state.soil_moisture,
                    ph_level=state.ph_level
                )
                db.add(reading)
            
            db.commit()
            
            return {
                "session_id": session.id,
                "simulation_states": [
                    {
                        "timestamp": state.timestamp.isoformat(),
                        "temperature": state.temperature,
                        "humidity": state.humidity,
                        "light_intensity": state.light_intensity,
                        "co2_level": state.co2_level,
                        "soil_moisture": state.soil_moisture,
                        "ph_level": state.ph_level
                    }
                    for state in simulation_states
                ],
                "growth_prediction": growth_prediction,
                "optimal_settings": optimal_settings,
                "recommendations": growth_prediction.get('recommendations', [])
            }
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Simulation failed: {str(e)}")
    
    async def train_ai_models(self, 
                            request: AITrainingRequest,
                            db: Session) -> Dict[str, Any]:
        """
        Train AI models with latest data
        """
        try:
            # Get training data from database
            cutoff_date = datetime.now() - timedelta(days=request.data_range_days)
            
            # Fetch sensor readings
            sensor_readings = db.query(SensorReading).filter(
                SensorReading.timestamp >= cutoff_date
            ).all()
            
            # Fetch simulation sessions
            simulation_sessions = db.query(SimulationSession).filter(
                SimulationSession.start_time >= cutoff_date
            ).all()
            
            if not sensor_readings or not simulation_sessions:
                return {"error": "Insufficient training data"}
            
            # Prepare training data
            training_data = self.ai_learner.prepare_training_data(
                sensor_readings, simulation_sessions
            )
            
            results = {}
            
            if request.retrain_models:
                # Train yield predictor
                yield_results = self.ai_learner.train_yield_predictor(training_data)
                results['yield_predictor'] = yield_results
                
                # Train growth rate predictor
                growth_results = self.ai_learner.train_growth_rate_predictor(training_data)
                results['growth_rate_predictor'] = growth_results
                
                # Train environmental optimizer
                optimizer_results = self.ai_learner.train_environmental_optimizer(training_data)
                results['environmental_optimizer'] = optimizer_results
                
                # Train anomaly detector
                anomaly_results = self.ai_learner.train_anomaly_detector(training_data)
                results['anomaly_detector'] = anomaly_results
            
            # Generate learning insights
            insights = self.ai_learner.get_learning_insights(training_data)
            results['insights'] = insights
            
            return {
                "training_completed": True,
                "data_points": len(training_data),
                "training_results": results,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"AI training failed: {str(e)}")
    
    async def optimize_conditions(self, 
                                request: OptimizationRequest,
                                db: Session) -> Dict[str, Any]:
        """
        Use AI to optimize greenhouse conditions
        """
        try:
            # Get AI predictions
            yield_prediction = self.ai_learner.predict_yield(request.current_conditions)
            growth_prediction = self.ai_learner.predict_growth_rate(request.current_conditions)
            optimal_conditions = self.ai_learner.get_optimal_conditions(request.crop_type)
            anomaly_detection = self.ai_learner.detect_anomalies(request.current_conditions)
            
            # Use advanced simulator for optimization
            current_state = EnvironmentalState(
                temperature=request.current_conditions.get('temperature', 20.0),
                humidity=request.current_conditions.get('humidity', 60.0),
                light_intensity=request.current_conditions.get('light_intensity', 50.0),
                co2_level=request.current_conditions.get('co2_level', 400.0),
                soil_moisture=request.current_conditions.get('soil_moisture', 50.0),
                ph_level=request.current_conditions.get('ph_level', 6.5),
                wind_speed=request.current_conditions.get('wind_speed', 2.0),
                timestamp=datetime.now()
            )
            
            # Optimize device settings
            optimal_device_settings = self.simulator.optimize_device_settings(
                crop_type=request.crop_type,
                current_state=current_state,
                target_conditions=optimal_conditions.get('optimal_conditions', {}),
                available_devices=request.available_devices
            )
            
            # Generate comprehensive recommendations
            recommendations = []
            
            # Add AI-based recommendations
            if 'recommendations' in optimal_conditions:
                recommendations.extend(optimal_conditions['recommendations'])
            
            # Add anomaly warnings
            if anomaly_detection.get('is_anomaly', False):
                recommendations.append(f"⚠️ {anomaly_detection.get('message', 'Anomaly detected')}")
            
            # Add device-specific recommendations
            for device, setting in optimal_device_settings.items():
                if setting > 70:
                    recommendations.append(f"🔧 Set {device} to high intensity ({setting:.1f}%)")
                elif setting < 30:
                    recommendations.append(f"🔧 Set {device} to low intensity ({setting:.1f}%)")
            
            return {
                "optimization_goal": request.optimization_goal,
                "current_predictions": {
                    "yield": yield_prediction,
                    "growth_rate": growth_prediction
                },
                "optimal_conditions": optimal_conditions,
                "optimal_device_settings": optimal_device_settings,
                "anomaly_detection": anomaly_detection,
                "recommendations": recommendations,
                "confidence_score": (
                    yield_prediction.get('confidence', 0.5) + 
                    optimal_conditions.get('confidence', 0.5)
                ) / 2
            }
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Optimization failed: {str(e)}")
    
    async def generate_visualization(self, 
                                   request: VisualizationRequest,
                                   db: Session) -> Dict[str, Any]:
        """
        Generate advanced visualizations
        """
        try:
            # Get data based on time range
            cutoff_time = datetime.now() - timedelta(hours=request.data_range_hours)
            
            # Fetch sensor data
            sensor_data = db.query(SensorReading).filter(
                SensorReading.timestamp >= cutoff_time
            ).all()
            
            # Convert to list of dictionaries
            sensor_data_list = [
                {
                    "timestamp": reading.timestamp.isoformat(),
                    "temperature": reading.temperature,
                    "humidity": reading.humidity,
                    "light_intensity": reading.light_intensity,
                    "co2_level": reading.co2_level,
                    "soil_moisture": reading.soil_moisture,
                    "ph_level": reading.ph_level
                }
                for reading in sensor_data
            ]
            
            chart_base64 = None
            
            # Generate requested chart type
            if request.chart_type == "environmental_dashboard":
                chart_base64 = self.visualizer.create_environmental_dashboard(
                    sensor_data_list, f"{request.data_range_hours}h"
                )
            
            elif request.chart_type == "growth_prediction":
                # Get latest AI predictions
                if sensor_data_list:
                    latest_conditions = {
                        "temperature": sensor_data_list[-1]["temperature"],
                        "humidity": sensor_data_list[-1]["humidity"],
                        "light_intensity": sensor_data_list[-1]["light_intensity"],
                        "co2_level": sensor_data_list[-1]["co2_level"]
                    }
                    prediction_data = self.ai_learner.predict_yield(latest_conditions)
                    chart_base64 = self.visualizer.create_growth_prediction_chart(
                        prediction_data, sensor_data_list
                    )
            
            elif request.chart_type == "ai_insights":
                # Get AI insights
                training_data = self.ai_learner.prepare_training_data(
                    sensor_data, 
                    db.query(SimulationSession).filter(
                        SimulationSession.start_time >= cutoff_time
                    ).all()
                )
                insights = self.ai_learner.get_learning_insights(training_data)
                feature_importance = request.parameters.get('feature_importance', {})
                chart_base64 = self.visualizer.create_ai_insights_visualization(
                    insights, feature_importance
                )
            
            elif request.chart_type == "optimization_heatmap":
                optimal_conditions = self.ai_learner.get_optimal_conditions()
                chart_base64 = self.visualizer.create_optimization_heatmap(
                    optimal_conditions, request.parameters.get('parameter_ranges', {})
                )
            
            elif request.chart_type == "real_time_monitoring":
                if sensor_data_list:
                    current_data = {
                        "temperature": sensor_data_list[-1]["temperature"],
                        "humidity": sensor_data_list[-1]["humidity"],
                        "light_intensity": sensor_data_list[-1]["light_intensity"],
                        "co2_level": sensor_data_list[-1]["co2_level"],
                        "soil_moisture": sensor_data_list[-1]["soil_moisture"],
                        "ph_level": sensor_data_list[-1]["ph_level"]
                    }
                    chart_base64 = self.visualizer.create_real_time_monitoring_chart(
                        current_data, request.parameters.get('alerts', [])
                    )
            
            if chart_base64 is None:
                return {"error": f"Unsupported chart type: {request.chart_type}"}
            
            return {
                "chart_type": request.chart_type,
                "chart_data": chart_base64,
                "data_points": len(sensor_data_list),
                "generated_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Visualization failed: {str(e)}")
    
    def get_cached_sensor_data(self, db: Session, hours: int = 24) -> List[Dict]:
        """Get cached sensor data or fetch from database"""
        now = datetime.now()
        
        # Check if cache is valid
        if (self._cache_timestamp and 
            now - self._cache_timestamp < self._cache_duration and
            f"sensor_data_{hours}h" in self._sensor_data_cache):
            return self._sensor_data_cache[f"sensor_data_{hours}h"]
        
        # Fetch fresh data
        cutoff_time = now - timedelta(hours=hours)
        sensor_readings = db.query(SensorReading).filter(
            SensorReading.timestamp >= cutoff_time
        ).order_by(SensorReading.timestamp.desc()).limit(1000).all()
        
        sensor_data = [
            {
                "timestamp": reading.timestamp.isoformat(),
                "temperature": reading.temperature,
                "humidity": reading.humidity,
                "light_intensity": reading.light_intensity,
                "co2_level": reading.co2_level,
                "soil_moisture": reading.soil_moisture,
                "ph_level": reading.ph_level
            }
            for reading in sensor_readings
        ]
        
        # Update cache
        self._sensor_data_cache[f"sensor_data_{hours}h"] = sensor_data
        self._cache_timestamp = now
        
        return sensor_data

# Global integration manager
integration_manager = GreenhouseIntegrationManager()

# API Endpoints
@integration_router.post("/simulate")
async def run_simulation(
    request: SimulationRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Run advanced greenhouse simulation"""
    return await integration_manager.run_advanced_simulation(request, db)

@integration_router.post("/train-ai")
async def train_ai_models(
    request: AITrainingRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """Train AI models with latest data"""
    return await integration_manager.train_ai_models(request, db)

@integration_router.post("/optimize")
async def optimize_conditions(
    request: OptimizationRequest,
    db: Session = Depends(get_db)
):
    """Optimize greenhouse conditions using AI"""
    return await integration_manager.optimize_conditions(request, db)

@integration_router.post("/visualize")
async def generate_visualization(
    request: VisualizationRequest,
    db: Session = Depends(get_db)
):
    """Generate advanced visualizations"""
    return await integration_manager.generate_visualization(request, db)

@integration_router.get("/status")
async def get_integration_status():
    """Get status of all integration components"""
    return {
        "simulation_engine": "active",
        "ai_learner": "active" if integration_manager.ai_learner.yield_predictor else "not_trained",
        "visualizer": "active",
        "cache_status": "active" if integration_manager._cache_timestamp else "empty",
        "timestamp": datetime.now().isoformat()
    }

@integration_router.get("/ai-insights")
async def get_ai_insights(
    data_range_days: int = 7,
    db: Session = Depends(get_db)
):
    """Get AI learning insights and model performance"""
    try:
        cutoff_date = datetime.now() - timedelta(days=data_range_days)
        
        sensor_readings = db.query(SensorReading).filter(
            SensorReading.timestamp >= cutoff_date
        ).all()
        
        simulation_sessions = db.query(SimulationSession).filter(
            SimulationSession.start_time >= cutoff_date
        ).all()
        
        if not sensor_readings:
            return {"error": "No sensor data available"}
        
        training_data = integration_manager.ai_learner.prepare_training_data(
            sensor_readings, simulation_sessions
        )
        
        insights = integration_manager.ai_learner.get_learning_insights(training_data)
        
        return {
            "insights": insights,
            "data_points": len(training_data),
            "model_metrics": integration_manager.ai_learner.model_metrics,
            "generated_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get AI insights: {str(e)}")

@integration_router.get("/quick-recommendations")
async def get_quick_recommendations(
    crop_type: str = "tomato",
    db: Session = Depends(get_db)
):
    """Get quick AI-powered recommendations based on current conditions"""
    try:
        # Get latest sensor data
        latest_reading = db.query(SensorReading).order_by(
            SensorReading.timestamp.desc()
        ).first()
        
        if not latest_reading:
            return {"error": "No recent sensor data available"}
        
        current_conditions = {
            "temperature": latest_reading.temperature or 20.0,
            "humidity": latest_reading.humidity or 60.0,
            "light_intensity": latest_reading.light_intensity or 50.0,
            "co2_level": latest_reading.co2_level or 400.0,
            "soil_moisture": latest_reading.soil_moisture or 50.0,
            "ph_level": latest_reading.ph_level or 6.5
        }
        
        # Get AI predictions and recommendations
        yield_prediction = integration_manager.ai_learner.predict_yield(current_conditions)
        growth_prediction = integration_manager.ai_learner.predict_growth_rate(current_conditions)
        optimal_conditions = integration_manager.ai_learner.get_optimal_conditions(crop_type)
        anomaly_detection = integration_manager.ai_learner.detect_anomalies(current_conditions)
        
        return {
            "current_conditions": current_conditions,
            "predictions": {
                "yield": yield_prediction,
                "growth_rate": growth_prediction
            },
            "optimal_conditions": optimal_conditions,
            "anomaly_status": anomaly_detection,
            "timestamp": latest_reading.timestamp.isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get recommendations: {str(e)}")