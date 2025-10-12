"""
AI Learning Module for Smart Greenhouse
Uses scikit-learn for predictive analytics and machine learning
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any, Union
import joblib
import json
from pathlib import Path

# Scikit-learn imports
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.preprocessing import StandardScaler, MinMaxScaler
from sklearn.model_selection import train_test_split, cross_val_score, GridSearchCV
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_error
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.neural_network import MLPRegressor

# Import our simulation components
from advanced_simulation import EnvironmentalState, CropGrowthModel, advanced_simulator
from database import SensorReading, SimulationSession, get_db

class GreenhouseAILearner:
    """
    AI Learning system for greenhouse optimization using scikit-learn
    """
    
    def __init__(self, model_save_path: str = "models"):
        self.model_save_path = Path(model_save_path)
        self.model_save_path.mkdir(exist_ok=True)
        
        # Initialize models
        self.yield_predictor = None
        self.growth_rate_predictor = None
        self.environmental_optimizer = None
        self.anomaly_detector = None
        self.energy_predictor = None
        
        # Scalers for data preprocessing
        self.feature_scaler = StandardScaler()
        self.target_scaler = MinMaxScaler()
        
        # Model performance metrics
        self.model_metrics = {}
        
        # Load existing models if available
        self._load_models()
    
    def prepare_training_data(self, 
                            sensor_readings: List[SensorReading],
                            simulation_sessions: List[SimulationSession]) -> pd.DataFrame:
        """
        Prepare training data from sensor readings and simulation sessions
        """
        data_records = []
        
        for session in simulation_sessions:
            # Get sensor readings for this session
            session_readings = [
                r for r in sensor_readings 
                if session.start_time <= r.timestamp <= (session.end_time or datetime.now())
            ]
            
            if not session_readings:
                continue
            
            # Aggregate sensor data
            temp_values = [r.temperature for r in session_readings if r.temperature is not None]
            humidity_values = [r.humidity for r in session_readings if r.humidity is not None]
            light_values = [r.light_intensity for r in session_readings if r.light_intensity is not None]
            co2_values = [r.co2_level for r in session_readings if r.co2_level is not None]
            soil_values = [r.soil_moisture for r in session_readings if r.soil_moisture is not None]
            ph_values = [r.ph_level for r in session_readings if r.ph_level is not None]
            
            if not all([temp_values, humidity_values, light_values]):
                continue
            
            # Calculate statistical features
            record = {
                # Basic environmental features
                'avg_temperature': np.mean(temp_values),
                'min_temperature': np.min(temp_values),
                'max_temperature': np.max(temp_values),
                'std_temperature': np.std(temp_values),
                
                'avg_humidity': np.mean(humidity_values),
                'min_humidity': np.min(humidity_values),
                'max_humidity': np.max(humidity_values),
                'std_humidity': np.std(humidity_values),
                
                'avg_light_intensity': np.mean(light_values),
                'min_light_intensity': np.min(light_values),
                'max_light_intensity': np.max(light_values),
                'std_light_intensity': np.std(light_values),
                
                'avg_co2_level': np.mean(co2_values) if co2_values else 400,
                'avg_soil_moisture': np.mean(soil_values) if soil_values else 50,
                'avg_ph_level': np.mean(ph_values) if ph_values else 6.5,
                
                # Derived features
                'temperature_range': np.max(temp_values) - np.min(temp_values),
                'humidity_range': np.max(humidity_values) - np.min(humidity_values),
                'light_range': np.max(light_values) - np.min(light_values),
                
                # Time-based features
                'session_duration_hours': (
                    (session.end_time or datetime.now()) - session.start_time
                ).total_seconds() / 3600,
                'season': self._get_season(session.start_time),
                'hour_of_day': session.start_time.hour,
                'day_of_week': session.start_time.weekday(),
                
                # Stability features
                'temp_stability': 1 / (1 + np.std(temp_values)),
                'humidity_stability': 1 / (1 + np.std(humidity_values)),
                'overall_stability': 1 / (1 + np.mean([
                    np.std(temp_values), np.std(humidity_values), np.std(light_values)
                ])),
                
                # Target variables
                'crop_type': session.crop_type or 'unknown',
                'final_yield': session.final_yield or 0,
                'energy_consumption': session.energy_consumption or 0,
                'growth_rate': session.growth_rate or 0,
                'success_score': session.success_score or 0
            }
            
            data_records.append(record)
        
        return pd.DataFrame(data_records)
    
    def _get_season(self, date: datetime) -> int:
        """Get season as numeric value (0-3)"""
        month = date.month
        if month in [12, 1, 2]:
            return 0  # Winter
        elif month in [3, 4, 5]:
            return 1  # Spring
        elif month in [6, 7, 8]:
            return 2  # Summer
        else:
            return 3  # Fall
    
    def train_yield_predictor(self, training_data: pd.DataFrame) -> Dict[str, Any]:
        """
        Train a model to predict crop yield based on environmental conditions
        """
        # Prepare features and targets
        feature_columns = [
            'avg_temperature', 'avg_humidity', 'avg_light_intensity', 'avg_co2_level',
            'avg_soil_moisture', 'avg_ph_level', 'temperature_range', 'humidity_range',
            'light_range', 'session_duration_hours', 'season', 'temp_stability',
            'humidity_stability', 'overall_stability'
        ]
        
        # Filter data with valid yield values
        valid_data = training_data[training_data['final_yield'] > 0].copy()
        
        if len(valid_data) < 10:
            return {"error": "Insufficient training data for yield prediction"}
        
        X = valid_data[feature_columns].fillna(0)
        y = valid_data['final_yield']
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )
        
        # Scale features
        X_train_scaled = self.feature_scaler.fit_transform(X_train)
        X_test_scaled = self.feature_scaler.transform(X_test)
        
        # Try multiple models and select the best
        models = {
            'random_forest': RandomForestRegressor(n_estimators=100, random_state=42),
            'gradient_boosting': GradientBoostingRegressor(n_estimators=100, random_state=42),
            'neural_network': MLPRegressor(hidden_layer_sizes=(100, 50), max_iter=1000, random_state=42),
            'ridge': Ridge(alpha=1.0)
        }
        
        best_model = None
        best_score = -np.inf
        model_results = {}
        
        for name, model in models.items():
            try:
                # Train model
                if name in ['neural_network', 'ridge']:
                    model.fit(X_train_scaled, y_train)
                    y_pred = model.predict(X_test_scaled)
                else:
                    model.fit(X_train, y_train)
                    y_pred = model.predict(X_test)
                
                # Evaluate
                r2 = r2_score(y_test, y_pred)
                mse = mean_squared_error(y_test, y_pred)
                mae = mean_absolute_error(y_test, y_pred)
                
                model_results[name] = {
                    'r2_score': r2,
                    'mse': mse,
                    'mae': mae,
                    'rmse': np.sqrt(mse)
                }
                
                if r2 > best_score:
                    best_score = r2
                    best_model = model
                    self.yield_predictor = model
                    
            except Exception as e:
                model_results[name] = {'error': str(e)}
        
        # Save the best model
        if best_model is not None:
            joblib.dump(best_model, self.model_save_path / 'yield_predictor.pkl')
            joblib.dump(self.feature_scaler, self.model_save_path / 'feature_scaler.pkl')
        
        self.model_metrics['yield_predictor'] = model_results
        
        return {
            'best_model': type(best_model).__name__ if best_model else None,
            'best_r2_score': best_score,
            'model_results': model_results,
            'feature_importance': self._get_feature_importance(best_model, feature_columns)
        }
    
    def train_growth_rate_predictor(self, training_data: pd.DataFrame) -> Dict[str, Any]:
        """
        Train a model to predict growth rate based on current conditions
        """
        feature_columns = [
            'avg_temperature', 'avg_humidity', 'avg_light_intensity', 'avg_co2_level',
            'avg_soil_moisture', 'avg_ph_level', 'season', 'hour_of_day'
        ]
        
        valid_data = training_data[training_data['growth_rate'] > 0].copy()
        
        if len(valid_data) < 10:
            return {"error": "Insufficient training data for growth rate prediction"}
        
        X = valid_data[feature_columns].fillna(0)
        y = valid_data['growth_rate']
        
        # Use Random Forest for growth rate prediction
        model = RandomForestRegressor(n_estimators=100, random_state=42)
        
        # Cross-validation
        cv_scores = cross_val_score(model, X, y, cv=5, scoring='r2')
        
        # Train on full dataset
        model.fit(X, y)
        self.growth_rate_predictor = model
        
        # Save model
        joblib.dump(model, self.model_save_path / 'growth_rate_predictor.pkl')
        
        return {
            'cv_r2_mean': np.mean(cv_scores),
            'cv_r2_std': np.std(cv_scores),
            'feature_importance': dict(zip(feature_columns, model.feature_importances_))
        }
    
    def train_environmental_optimizer(self, training_data: pd.DataFrame) -> Dict[str, Any]:
        """
        Train a model to find optimal environmental conditions for maximum yield
        """
        # Use clustering to identify optimal condition patterns
        feature_columns = [
            'avg_temperature', 'avg_humidity', 'avg_light_intensity', 'avg_co2_level',
            'avg_soil_moisture', 'avg_ph_level'
        ]
        
        # Filter high-yield samples
        high_yield_data = training_data[
            training_data['final_yield'] > training_data['final_yield'].quantile(0.75)
        ].copy()
        
        if len(high_yield_data) < 5:
            return {"error": "Insufficient high-yield data for optimization"}
        
        X = high_yield_data[feature_columns].fillna(0)
        
        # Scale features
        X_scaled = StandardScaler().fit_transform(X)
        
        # Cluster high-yield conditions
        n_clusters = min(5, len(high_yield_data) // 2)
        kmeans = KMeans(n_clusters=n_clusters, random_state=42)
        clusters = kmeans.fit_predict(X_scaled)
        
        # Find the cluster with highest average yield
        cluster_yields = {}
        for i in range(n_clusters):
            cluster_mask = clusters == i
            cluster_yields[i] = high_yield_data[cluster_mask]['final_yield'].mean()
        
        best_cluster = max(cluster_yields, key=cluster_yields.get)
        optimal_conditions = kmeans.cluster_centers_[best_cluster]
        
        # Convert back to original scale
        scaler = StandardScaler().fit(X)
        optimal_conditions_original = scaler.inverse_transform([optimal_conditions])[0]
        
        self.environmental_optimizer = {
            'kmeans_model': kmeans,
            'scaler': scaler,
            'optimal_conditions': dict(zip(feature_columns, optimal_conditions_original)),
            'cluster_yields': cluster_yields
        }
        
        # Save model
        joblib.dump(self.environmental_optimizer, self.model_save_path / 'environmental_optimizer.pkl')
        
        return {
            'n_clusters': n_clusters,
            'optimal_conditions': self.environmental_optimizer['optimal_conditions'],
            'cluster_yields': cluster_yields
        }
    
    def train_anomaly_detector(self, training_data: pd.DataFrame) -> Dict[str, Any]:
        """
        Train an anomaly detection model to identify unusual environmental conditions
        """
        from sklearn.ensemble import IsolationForest
        from sklearn.svm import OneClassSVM
        
        feature_columns = [
            'avg_temperature', 'avg_humidity', 'avg_light_intensity', 'avg_co2_level',
            'temperature_range', 'humidity_range', 'temp_stability', 'humidity_stability'
        ]
        
        X = training_data[feature_columns].fillna(0)
        
        # Scale features
        X_scaled = StandardScaler().fit_transform(X)
        
        # Train Isolation Forest
        isolation_forest = IsolationForest(contamination=0.1, random_state=42)
        isolation_forest.fit(X_scaled)
        
        # Evaluate on training data
        anomaly_scores = isolation_forest.decision_function(X_scaled)
        anomaly_predictions = isolation_forest.predict(X_scaled)
        
        self.anomaly_detector = {
            'model': isolation_forest,
            'scaler': StandardScaler().fit(X),
            'feature_columns': feature_columns
        }
        
        # Save model
        joblib.dump(self.anomaly_detector, self.model_save_path / 'anomaly_detector.pkl')
        
        return {
            'anomaly_rate': (anomaly_predictions == -1).mean(),
            'mean_anomaly_score': np.mean(anomaly_scores),
            'feature_columns': feature_columns
        }
    
    def predict_yield(self, environmental_conditions: Dict[str, float]) -> Dict[str, Any]:
        """
        Predict crop yield based on environmental conditions
        """
        if self.yield_predictor is None:
            return {"error": "Yield predictor not trained"}
        
        # Prepare features
        features = np.array([[
            environmental_conditions.get('avg_temperature', 20),
            environmental_conditions.get('avg_humidity', 60),
            environmental_conditions.get('avg_light_intensity', 50),
            environmental_conditions.get('avg_co2_level', 400),
            environmental_conditions.get('avg_soil_moisture', 50),
            environmental_conditions.get('avg_ph_level', 6.5),
            environmental_conditions.get('temperature_range', 5),
            environmental_conditions.get('humidity_range', 10),
            environmental_conditions.get('light_range', 20),
            environmental_conditions.get('session_duration_hours', 720),
            environmental_conditions.get('season', 1),
            environmental_conditions.get('temp_stability', 0.8),
            environmental_conditions.get('humidity_stability', 0.8),
            environmental_conditions.get('overall_stability', 0.8)
        ]])
        
        # Scale features if needed
        if hasattr(self.yield_predictor, 'predict'):
            if type(self.yield_predictor).__name__ in ['MLPRegressor', 'Ridge']:
                features = self.feature_scaler.transform(features)
        
        # Make prediction
        try:
            prediction = self.yield_predictor.predict(features)[0]
            
            # Calculate confidence based on model performance
            confidence = self.model_metrics.get('yield_predictor', {}).get(
                type(self.yield_predictor).__name__.lower(), {}
            ).get('r2_score', 0.5)
            
            return {
                'predicted_yield': max(0, prediction),
                'confidence': confidence,
                'model_used': type(self.yield_predictor).__name__
            }
        except Exception as e:
            return {"error": f"Prediction failed: {str(e)}"}
    
    def predict_growth_rate(self, current_conditions: Dict[str, float]) -> Dict[str, Any]:
        """
        Predict current growth rate based on environmental conditions
        """
        if self.growth_rate_predictor is None:
            return {"error": "Growth rate predictor not trained"}
        
        features = np.array([[
            current_conditions.get('temperature', 20),
            current_conditions.get('humidity', 60),
            current_conditions.get('light_intensity', 50),
            current_conditions.get('co2_level', 400),
            current_conditions.get('soil_moisture', 50),
            current_conditions.get('ph_level', 6.5),
            current_conditions.get('season', 1),
            current_conditions.get('hour_of_day', 12)
        ]])
        
        try:
            prediction = self.growth_rate_predictor.predict(features)[0]
            return {
                'predicted_growth_rate': max(0, prediction),
                'optimal_growth_rate': 0.05,  # 5% per day
                'efficiency_percentage': min(100, (prediction / 0.05) * 100)
            }
        except Exception as e:
            return {"error": f"Growth rate prediction failed: {str(e)}"}
    
    def get_optimal_conditions(self, crop_type: str = None) -> Dict[str, Any]:
        """
        Get optimal environmental conditions based on learned patterns
        """
        if self.environmental_optimizer is None:
            return {"error": "Environmental optimizer not trained"}
        
        optimal_conditions = self.environmental_optimizer['optimal_conditions']
        
        return {
            'optimal_conditions': optimal_conditions,
            'recommendations': [
                f"🌡️ Maintain temperature around {optimal_conditions['avg_temperature']:.1f}°C",
                f"💧 Keep humidity at {optimal_conditions['avg_humidity']:.1f}%",
                f"💡 Provide light intensity of {optimal_conditions['avg_light_intensity']:.1f}%",
                f"🌱 Maintain CO2 levels at {optimal_conditions['avg_co2_level']:.0f} ppm",
                f"🌿 Keep soil moisture at {optimal_conditions['avg_soil_moisture']:.1f}%",
                f"⚗️ Maintain pH level at {optimal_conditions['avg_ph_level']:.1f}"
            ]
        }
    
    def detect_anomalies(self, current_conditions: Dict[str, float]) -> Dict[str, Any]:
        """
        Detect if current conditions are anomalous
        """
        if self.anomaly_detector is None:
            return {"error": "Anomaly detector not trained"}
        
        feature_columns = self.anomaly_detector['feature_columns']
        features = np.array([[
            current_conditions.get('avg_temperature', 20),
            current_conditions.get('avg_humidity', 60),
            current_conditions.get('avg_light_intensity', 50),
            current_conditions.get('avg_co2_level', 400),
            current_conditions.get('temperature_range', 5),
            current_conditions.get('humidity_range', 10),
            current_conditions.get('temp_stability', 0.8),
            current_conditions.get('humidity_stability', 0.8)
        ]])
        
        # Scale features
        features_scaled = self.anomaly_detector['scaler'].transform(features)
        
        # Detect anomaly
        anomaly_score = self.anomaly_detector['model'].decision_function(features_scaled)[0]
        is_anomaly = self.anomaly_detector['model'].predict(features_scaled)[0] == -1
        
        return {
            'is_anomaly': bool(is_anomaly),
            'anomaly_score': float(anomaly_score),
            'severity': 'high' if anomaly_score < -0.5 else 'medium' if anomaly_score < 0 else 'low',
            'message': 'Unusual environmental conditions detected!' if is_anomaly else 'Conditions are normal'
        }
    
    def _get_feature_importance(self, model, feature_names: List[str]) -> Dict[str, float]:
        """Get feature importance from trained model"""
        if hasattr(model, 'feature_importances_'):
            return dict(zip(feature_names, model.feature_importances_))
        elif hasattr(model, 'coef_'):
            return dict(zip(feature_names, np.abs(model.coef_)))
        else:
            return {}
    
    def _load_models(self):
        """Load existing trained models"""
        try:
            if (self.model_save_path / 'yield_predictor.pkl').exists():
                self.yield_predictor = joblib.load(self.model_save_path / 'yield_predictor.pkl')
            
            if (self.model_save_path / 'feature_scaler.pkl').exists():
                self.feature_scaler = joblib.load(self.model_save_path / 'feature_scaler.pkl')
            
            if (self.model_save_path / 'growth_rate_predictor.pkl').exists():
                self.growth_rate_predictor = joblib.load(self.model_save_path / 'growth_rate_predictor.pkl')
            
            if (self.model_save_path / 'environmental_optimizer.pkl').exists():
                self.environmental_optimizer = joblib.load(self.model_save_path / 'environmental_optimizer.pkl')
            
            if (self.model_save_path / 'anomaly_detector.pkl').exists():
                self.anomaly_detector = joblib.load(self.model_save_path / 'anomaly_detector.pkl')
                
        except Exception as e:
            print(f"Warning: Could not load some models: {e}")
    
    def get_learning_insights(self, training_data: pd.DataFrame) -> Dict[str, Any]:
        """
        Generate insights from the training data using various ML techniques
        """
        insights = {}
        
        # Correlation analysis
        numeric_columns = training_data.select_dtypes(include=[np.number]).columns
        correlation_matrix = training_data[numeric_columns].corr()
        
        # Find strongest correlations with yield
        if 'final_yield' in correlation_matrix.columns:
            yield_correlations = correlation_matrix['final_yield'].abs().sort_values(ascending=False)
            insights['yield_correlations'] = yield_correlations.head(10).to_dict()
        
        # Principal Component Analysis
        if len(numeric_columns) > 3:
            try:
                pca = PCA(n_components=3)
                pca_features = ['avg_temperature', 'avg_humidity', 'avg_light_intensity', 'avg_co2_level']
                available_features = [f for f in pca_features if f in training_data.columns]
                
                if len(available_features) >= 3:
                    X_pca = training_data[available_features].fillna(0)
                    pca_result = pca.fit_transform(StandardScaler().fit_transform(X_pca))
                    
                    insights['pca_explained_variance'] = pca.explained_variance_ratio_.tolist()
                    insights['pca_components'] = {
                        f'PC{i+1}': dict(zip(available_features, pca.components_[i]))
                        for i in range(len(pca.components_))
                    }
            except Exception as e:
                insights['pca_error'] = str(e)
        
        # Statistical insights
        insights['data_summary'] = {
            'total_records': len(training_data),
            'avg_yield': training_data['final_yield'].mean() if 'final_yield' in training_data.columns else 0,
            'yield_std': training_data['final_yield'].std() if 'final_yield' in training_data.columns else 0,
            'success_rate': (training_data['success_score'] > 0.7).mean() if 'success_score' in training_data.columns else 0
        }
        
        return insights

# Global AI learner instance
ai_learner = GreenhouseAILearner()