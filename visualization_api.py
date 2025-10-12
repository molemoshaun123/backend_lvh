"""
Visualization API for Smart Greenhouse
Generates advanced charts and visualizations using matplotlib
"""

import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend for server
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle
import seaborn as sns
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
import io
import base64
from pathlib import Path
import json

# Set style for better-looking plots
plt.style.use('seaborn-v0_8')
sns.set_palette("husl")

class GreenhouseVisualizer:
    """
    Advanced visualization generator for greenhouse data and AI insights
    """
    
    def __init__(self, output_dir: str = "visualizations"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Color schemes for different chart types
        self.colors = {
            'temperature': '#FF6B6B',
            'humidity': '#4ECDC4',
            'light': '#FFE66D',
            'co2': '#95E1D3',
            'soil_moisture': '#A8E6CF',
            'ph': '#FF8B94',
            'yield': '#88D8B0',
            'energy': '#FFAAA5',
            'growth_rate': '#B4F8C8'
        }
        
        # Configure matplotlib for better appearance
        plt.rcParams.update({
            'figure.figsize': (12, 8),
            'font.size': 10,
            'axes.titlesize': 14,
            'axes.labelsize': 12,
            'xtick.labelsize': 10,
            'ytick.labelsize': 10,
            'legend.fontsize': 10,
            'figure.titlesize': 16
        })
    
    def create_environmental_dashboard(self, 
                                    sensor_data: List[Dict],
                                    time_range: str = "24h") -> str:
        """
        Create a comprehensive environmental dashboard
        """
        if not sensor_data:
            return self._create_no_data_chart("No sensor data available")
        
        # Convert to DataFrame
        df = pd.DataFrame(sensor_data)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.sort_values('timestamp')
        
        # Create subplots
        fig, axes = plt.subplots(2, 3, figsize=(18, 12))
        fig.suptitle(f'Greenhouse Environmental Dashboard - Last {time_range}', 
                    fontsize=16, fontweight='bold')
        
        # Temperature plot
        if 'temperature' in df.columns:
            axes[0, 0].plot(df['timestamp'], df['temperature'], 
                          color=self.colors['temperature'], linewidth=2)
            axes[0, 0].set_title('Temperature (°C)')
            axes[0, 0].grid(True, alpha=0.3)
            axes[0, 0].axhline(y=22, color='green', linestyle='--', alpha=0.7, label='Optimal')
            axes[0, 0].legend()
        
        # Humidity plot
        if 'humidity' in df.columns:
            axes[0, 1].plot(df['timestamp'], df['humidity'], 
                          color=self.colors['humidity'], linewidth=2)
            axes[0, 1].set_title('Humidity (%)')
            axes[0, 1].grid(True, alpha=0.3)
            axes[0, 1].axhline(y=65, color='green', linestyle='--', alpha=0.7, label='Optimal')
            axes[0, 1].legend()
        
        # Light intensity plot
        if 'light_intensity' in df.columns:
            axes[0, 2].plot(df['timestamp'], df['light_intensity'], 
                          color=self.colors['light'], linewidth=2)
            axes[0, 2].set_title('Light Intensity (%)')
            axes[0, 2].grid(True, alpha=0.3)
            axes[0, 2].axhline(y=70, color='green', linestyle='--', alpha=0.7, label='Optimal')
            axes[0, 2].legend()
        
        # CO2 levels plot
        if 'co2_level' in df.columns:
            axes[1, 0].plot(df['timestamp'], df['co2_level'], 
                          color=self.colors['co2'], linewidth=2)
            axes[1, 0].set_title('CO2 Levels (ppm)')
            axes[1, 0].grid(True, alpha=0.3)
            axes[1, 0].axhline(y=1000, color='green', linestyle='--', alpha=0.7, label='Optimal')
            axes[1, 0].legend()
        
        # Soil moisture plot
        if 'soil_moisture' in df.columns:
            axes[1, 1].plot(df['timestamp'], df['soil_moisture'], 
                          color=self.colors['soil_moisture'], linewidth=2)
            axes[1, 1].set_title('Soil Moisture (%)')
            axes[1, 1].grid(True, alpha=0.3)
            axes[1, 1].axhline(y=60, color='green', linestyle='--', alpha=0.7, label='Optimal')
            axes[1, 1].legend()
        
        # pH levels plot
        if 'ph_level' in df.columns:
            axes[1, 2].plot(df['timestamp'], df['ph_level'], 
                          color=self.colors['ph'], linewidth=2)
            axes[1, 2].set_title('pH Level')
            axes[1, 2].grid(True, alpha=0.3)
            axes[1, 2].axhline(y=6.5, color='green', linestyle='--', alpha=0.7, label='Optimal')
            axes[1, 2].legend()
        
        # Format x-axis for all subplots
        for ax in axes.flat:
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
            ax.xaxis.set_major_locator(mdates.HourLocator(interval=4))
            plt.setp(ax.xaxis.get_majorticklabels(), rotation=45)
        
        plt.tight_layout()
        return self._save_plot_as_base64(fig)
    
    def create_growth_prediction_chart(self, 
                                     prediction_data: Dict,
                                     historical_data: List[Dict] = None) -> str:
        """
        Create a growth prediction visualization
        """
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8))
        fig.suptitle('Crop Growth Prediction Analysis', fontsize=16, fontweight='bold')
        
        # Growth rate over time (if historical data available)
        if historical_data:
            df = pd.DataFrame(historical_data)
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            
            if 'growth_rate' in df.columns:
                ax1.plot(df['timestamp'], df['growth_rate'], 
                        color=self.colors['growth_rate'], linewidth=2, label='Actual Growth Rate')
                ax1.set_title('Growth Rate Over Time')
                ax1.set_ylabel('Growth Rate (%/day)')
                ax1.grid(True, alpha=0.3)
                ax1.legend()
        else:
            # Show predicted vs optimal growth rate
            categories = ['Current Prediction', 'Optimal Rate', 'Average Rate']
            values = [
                prediction_data.get('predicted_growth_rate', 0) * 100,
                5.0,  # Optimal 5% per day
                3.0   # Average 3% per day
            ]
            colors = [self.colors['growth_rate'], 'green', 'orange']
            
            bars = ax1.bar(categories, values, color=colors, alpha=0.7)
            ax1.set_title('Growth Rate Comparison')
            ax1.set_ylabel('Growth Rate (%/day)')
            ax1.grid(True, alpha=0.3, axis='y')
            
            # Add value labels on bars
            for bar, value in zip(bars, values):
                height = bar.get_height()
                ax1.text(bar.get_x() + bar.get_width()/2., height + 0.1,
                        f'{value:.1f}%', ha='center', va='bottom')
        
        # Yield prediction pie chart
        if 'predicted_yield' in prediction_data:
            predicted_yield = prediction_data['predicted_yield']
            max_possible_yield = 100  # Assume max yield of 100 units
            
            remaining_yield = max(0, max_possible_yield - predicted_yield)
            
            sizes = [predicted_yield, remaining_yield]
            labels = ['Predicted Yield', 'Potential Remaining']
            colors_pie = [self.colors['yield'], '#E8E8E8']
            
            wedges, texts, autotexts = ax2.pie(sizes, labels=labels, colors=colors_pie,
                                             autopct='%1.1f%%', startangle=90)
            ax2.set_title(f'Yield Prediction: {predicted_yield:.1f} units')
            
            # Add confidence indicator
            confidence = prediction_data.get('confidence', 0.5) * 100
            ax2.text(0, -1.3, f'Confidence: {confidence:.1f}%', 
                    ha='center', fontsize=12, fontweight='bold')
        
        plt.tight_layout()
        return self._save_plot_as_base64(fig)
    
    def create_ai_insights_visualization(self, 
                                       insights_data: Dict,
                                       feature_importance: Dict = None) -> str:
        """
        Create AI insights and feature importance visualization
        """
        fig, axes = plt.subplots(2, 2, figsize=(16, 12))
        fig.suptitle('AI Learning Insights', fontsize=16, fontweight='bold')
        
        # Feature importance plot
        if feature_importance:
            features = list(feature_importance.keys())[:10]  # Top 10 features
            importance = [feature_importance[f] for f in features]
            
            # Clean feature names for display
            clean_features = [f.replace('avg_', '').replace('_', ' ').title() for f in features]
            
            bars = axes[0, 0].barh(clean_features, importance, color=self.colors['yield'])
            axes[0, 0].set_title('Feature Importance for Yield Prediction')
            axes[0, 0].set_xlabel('Importance Score')
            axes[0, 0].grid(True, alpha=0.3, axis='x')
            
            # Add value labels
            for i, (bar, value) in enumerate(zip(bars, importance)):
                axes[0, 0].text(value + 0.001, i, f'{value:.3f}', 
                               va='center', fontsize=9)
        
        # Model performance comparison
        if 'model_results' in insights_data:
            model_results = insights_data['model_results']
            models = []
            r2_scores = []
            
            for model_name, metrics in model_results.items():
                if 'r2_score' in metrics:
                    models.append(model_name.replace('_', ' ').title())
                    r2_scores.append(metrics['r2_score'])
            
            if models:
                bars = axes[0, 1].bar(models, r2_scores, color=sns.color_palette("viridis", len(models)))
                axes[0, 1].set_title('Model Performance Comparison (R² Score)')
                axes[0, 1].set_ylabel('R² Score')
                axes[0, 1].set_ylim(0, 1)
                axes[0, 1].grid(True, alpha=0.3, axis='y')
                plt.setp(axes[0, 1].xaxis.get_majorticklabels(), rotation=45)
                
                # Add value labels
                for bar, value in zip(bars, r2_scores):
                    height = bar.get_height()
                    axes[0, 1].text(bar.get_x() + bar.get_width()/2., height + 0.01,
                                   f'{value:.3f}', ha='center', va='bottom')
        
        # Correlation heatmap
        if 'yield_correlations' in insights_data:
            correlations = insights_data['yield_correlations']
            # Remove yield correlation with itself
            correlations = {k: v for k, v in correlations.items() if k != 'final_yield'}
            
            if correlations:
                features = list(correlations.keys())[:8]  # Top 8 correlations
                corr_values = [correlations[f] for f in features]
                
                # Clean feature names
                clean_features = [f.replace('avg_', '').replace('_', ' ').title() for f in features]
                
                # Create color map based on correlation strength
                colors_corr = ['red' if v < 0 else 'green' for v in corr_values]
                
                bars = axes[1, 0].barh(clean_features, corr_values, color=colors_corr, alpha=0.7)
                axes[1, 0].set_title('Correlation with Yield')
                axes[1, 0].set_xlabel('Correlation Coefficient')
                axes[1, 0].grid(True, alpha=0.3, axis='x')
                axes[1, 0].axvline(x=0, color='black', linestyle='-', alpha=0.5)
                
                # Add value labels
                for i, (bar, value) in enumerate(zip(bars, corr_values)):
                    x_pos = value + (0.02 if value >= 0 else -0.02)
                    axes[1, 0].text(x_pos, i, f'{value:.3f}', 
                                   va='center', ha='left' if value >= 0 else 'right', fontsize=9)
        
        # Data summary statistics
        if 'data_summary' in insights_data:
            summary = insights_data['data_summary']
            
            # Create a text-based summary
            axes[1, 1].axis('off')
            summary_text = f"""
Data Summary Statistics

Total Records: {summary.get('total_records', 0):,}
Average Yield: {summary.get('avg_yield', 0):.2f} units
Yield Std Dev: {summary.get('yield_std', 0):.2f}
Success Rate: {summary.get('success_rate', 0)*100:.1f}%

Model Performance:
Best R² Score: {insights_data.get('best_r2_score', 0):.3f}
Best Model: {insights_data.get('best_model', 'N/A')}
            """
            
            axes[1, 1].text(0.1, 0.9, summary_text, transform=axes[1, 1].transAxes,
                           fontsize=12, verticalalignment='top',
                           bbox=dict(boxstyle="round,pad=0.3", facecolor="lightblue", alpha=0.5))
            axes[1, 1].set_title('Summary Statistics')
        
        plt.tight_layout()
        return self._save_plot_as_base64(fig)
    
    def create_optimization_heatmap(self, 
                                  optimization_data: Dict,
                                  parameter_ranges: Dict = None) -> str:
        """
        Create a heatmap showing optimal parameter combinations
        """
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8))
        fig.suptitle('Environmental Optimization Analysis', fontsize=16, fontweight='bold')
        
        # Optimal conditions radar chart
        if 'optimal_conditions' in optimization_data:
            optimal = optimization_data['optimal_conditions']
            
            # Parameters for radar chart
            parameters = ['Temperature', 'Humidity', 'Light', 'CO2', 'Soil Moisture', 'pH']
            values = [
                optimal.get('avg_temperature', 20) / 30 * 100,  # Normalize to 0-100
                optimal.get('avg_humidity', 60),
                optimal.get('avg_light_intensity', 50),
                optimal.get('avg_co2_level', 1000) / 2000 * 100,  # Normalize to 0-100
                optimal.get('avg_soil_moisture', 50),
                optimal.get('avg_ph_level', 6.5) / 10 * 100  # Normalize to 0-100
            ]
            
            # Create radar chart
            angles = np.linspace(0, 2 * np.pi, len(parameters), endpoint=False)
            values += values[:1]  # Complete the circle
            angles = np.concatenate((angles, [angles[0]]))
            
            ax1 = plt.subplot(121, projection='polar')
            ax1.plot(angles, values, 'o-', linewidth=2, color=self.colors['yield'])
            ax1.fill(angles, values, alpha=0.25, color=self.colors['yield'])
            ax1.set_xticks(angles[:-1])
            ax1.set_xticklabels(parameters)
            ax1.set_ylim(0, 100)
            ax1.set_title('Optimal Conditions Profile', pad=20)
            ax1.grid(True)
        
        # Parameter sensitivity heatmap
        if parameter_ranges:
            # Create synthetic sensitivity data
            params = list(parameter_ranges.keys())[:5]  # Limit to 5 parameters
            sensitivity_matrix = np.random.rand(len(params), len(params)) * 0.5 + 0.5
            
            # Make matrix symmetric
            for i in range(len(params)):
                for j in range(i+1, len(params)):
                    sensitivity_matrix[j, i] = sensitivity_matrix[i, j]
            
            # Set diagonal to 1 (parameter with itself)
            np.fill_diagonal(sensitivity_matrix, 1.0)
            
            im = ax2.imshow(sensitivity_matrix, cmap='RdYlGn', aspect='auto', vmin=0, vmax=1)
            ax2.set_xticks(range(len(params)))
            ax2.set_yticks(range(len(params)))
            ax2.set_xticklabels([p.replace('_', ' ').title() for p in params], rotation=45)
            ax2.set_yticklabels([p.replace('_', ' ').title() for p in params])
            ax2.set_title('Parameter Interaction Sensitivity')
            
            # Add colorbar
            cbar = plt.colorbar(im, ax=ax2, shrink=0.8)
            cbar.set_label('Sensitivity Score')
            
            # Add text annotations
            for i in range(len(params)):
                for j in range(len(params)):
                    text = ax2.text(j, i, f'{sensitivity_matrix[i, j]:.2f}',
                                  ha="center", va="center", color="black", fontsize=9)
        
        plt.tight_layout()
        return self._save_plot_as_base64(fig)
    
    def create_anomaly_detection_chart(self, 
                                     anomaly_data: List[Dict],
                                     threshold: float = -0.5) -> str:
        """
        Create anomaly detection visualization
        """
        if not anomaly_data:
            return self._create_no_data_chart("No anomaly data available")
        
        df = pd.DataFrame(anomaly_data)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.sort_values('timestamp')
        
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10))
        fig.suptitle('Anomaly Detection Analysis', fontsize=16, fontweight='bold')
        
        # Anomaly scores over time
        if 'anomaly_score' in df.columns:
            ax1.plot(df['timestamp'], df['anomaly_score'], 
                    color='blue', linewidth=1, alpha=0.7, label='Anomaly Score')
            ax1.axhline(y=threshold, color='red', linestyle='--', 
                       label=f'Threshold ({threshold})')
            
            # Highlight anomalies
            anomalies = df[df['anomaly_score'] < threshold]
            if not anomalies.empty:
                ax1.scatter(anomalies['timestamp'], anomalies['anomaly_score'],
                          color='red', s=50, alpha=0.8, label='Anomalies', zorder=5)
            
            ax1.set_title('Anomaly Scores Over Time')
            ax1.set_ylabel('Anomaly Score')
            ax1.grid(True, alpha=0.3)
            ax1.legend()
        
        # Anomaly distribution
        if 'anomaly_score' in df.columns:
            ax2.hist(df['anomaly_score'], bins=30, alpha=0.7, color='skyblue', edgecolor='black')
            ax2.axvline(x=threshold, color='red', linestyle='--', linewidth=2,
                       label=f'Threshold ({threshold})')
            ax2.set_title('Distribution of Anomaly Scores')
            ax2.set_xlabel('Anomaly Score')
            ax2.set_ylabel('Frequency')
            ax2.grid(True, alpha=0.3)
            ax2.legend()
        
        plt.tight_layout()
        return self._save_plot_as_base64(fig)
    
    def create_energy_efficiency_chart(self, 
                                     energy_data: List[Dict],
                                     device_usage: Dict = None) -> str:
        """
        Create energy efficiency and consumption visualization
        """
        fig, axes = plt.subplots(2, 2, figsize=(16, 12))
        fig.suptitle('Energy Efficiency Analysis', fontsize=16, fontweight='bold')
        
        if energy_data:
            df = pd.DataFrame(energy_data)
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            
            # Energy consumption over time
            if 'energy_consumption' in df.columns:
                axes[0, 0].plot(df['timestamp'], df['energy_consumption'],
                              color=self.colors['energy'], linewidth=2)
                axes[0, 0].set_title('Energy Consumption Over Time')
                axes[0, 0].set_ylabel('Energy (kWh)')
                axes[0, 0].grid(True, alpha=0.3)
            
            # Energy efficiency (yield per kWh)
            if 'energy_consumption' in df.columns and 'yield' in df.columns:
                efficiency = df['yield'] / (df['energy_consumption'] + 0.1)  # Avoid division by zero
                axes[0, 1].plot(df['timestamp'], efficiency,
                              color='green', linewidth=2)
                axes[0, 1].set_title('Energy Efficiency (Yield/kWh)')
                axes[0, 1].set_ylabel('Efficiency Score')
                axes[0, 1].grid(True, alpha=0.3)
        
        # Device usage breakdown
        if device_usage:
            devices = list(device_usage.keys())
            usage = list(device_usage.values())
            
            # Pie chart for device energy usage
            wedges, texts, autotexts = axes[1, 0].pie(usage, labels=devices, autopct='%1.1f%%',
                                                    colors=sns.color_palette("Set3", len(devices)))
            axes[1, 0].set_title('Energy Usage by Device')
            
            # Bar chart for device efficiency
            efficiency_scores = [u / max(usage) for u in usage]  # Normalize
            bars = axes[1, 1].bar(devices, efficiency_scores, 
                                color=sns.color_palette("viridis", len(devices)))
            axes[1, 1].set_title('Device Efficiency Scores')
            axes[1, 1].set_ylabel('Efficiency Score')
            axes[1, 1].grid(True, alpha=0.3, axis='y')
            plt.setp(axes[1, 1].xaxis.get_majorticklabels(), rotation=45)
        
        plt.tight_layout()
        return self._save_plot_as_base64(fig)
    
    def create_real_time_monitoring_chart(self, 
                                        current_data: Dict,
                                        alerts: List[Dict] = None) -> str:
        """
        Create real-time monitoring dashboard
        """
        fig, axes = plt.subplots(2, 3, figsize=(18, 12))
        fig.suptitle('Real-Time Greenhouse Monitoring', fontsize=16, fontweight='bold')
        
        # Current environmental conditions (gauge-style charts)
        parameters = [
            ('temperature', 'Temperature (°C)', (15, 30), 22),
            ('humidity', 'Humidity (%)', (40, 80), 65),
            ('light_intensity', 'Light (%)', (0, 100), 70),
            ('co2_level', 'CO2 (ppm)', (400, 1500), 1000),
            ('soil_moisture', 'Soil Moisture (%)', (30, 80), 60),
            ('ph_level', 'pH Level', (5.5, 7.5), 6.5)
        ]
        
        for i, (param, title, (min_val, max_val), optimal) in enumerate(parameters):
            row, col = i // 3, i % 3
            ax = axes[row, col]
            
            current_value = current_data.get(param, optimal)
            
            # Create gauge-style visualization
            self._create_gauge_chart(ax, current_value, min_val, max_val, optimal, title)
        
        plt.tight_layout()
        return self._save_plot_as_base64(fig)
    
    def _create_gauge_chart(self, ax, value, min_val, max_val, optimal, title):
        """Create a gauge-style chart for a single parameter"""
        # Normalize value to 0-1 range
        normalized_value = (value - min_val) / (max_val - min_val)
        normalized_optimal = (optimal - min_val) / (max_val - min_val)
        
        # Create gauge background
        theta = np.linspace(0, np.pi, 100)
        x = np.cos(theta)
        y = np.sin(theta)
        
        # Color zones
        ax.fill_between(x[:33], 0, y[:33], color='red', alpha=0.3, label='Low')
        ax.fill_between(x[33:66], 0, y[33:66], color='green', alpha=0.3, label='Optimal')
        ax.fill_between(x[66:], 0, y[66:], color='red', alpha=0.3, label='High')
        
        # Current value needle
        needle_angle = np.pi * (1 - normalized_value)
        needle_x = np.cos(needle_angle)
        needle_y = np.sin(needle_angle)
        
        ax.arrow(0, 0, needle_x * 0.8, needle_y * 0.8, 
                head_width=0.05, head_length=0.1, fc='black', ec='black', linewidth=3)
        
        # Optimal value marker
        optimal_angle = np.pi * (1 - normalized_optimal)
        optimal_x = np.cos(optimal_angle)
        optimal_y = np.sin(optimal_angle)
        ax.plot([optimal_x * 0.7, optimal_x * 0.9], [optimal_y * 0.7, optimal_y * 0.9],
               'g-', linewidth=4, alpha=0.8)
        
        # Formatting
        ax.set_xlim(-1.2, 1.2)
        ax.set_ylim(-0.2, 1.2)
        ax.set_aspect('equal')
        ax.axis('off')
        ax.set_title(f'{title}\n{value:.1f}', fontsize=12, fontweight='bold')
        
        # Add value text
        ax.text(0, -0.3, f'Current: {value:.1f}\nOptimal: {optimal:.1f}',
               ha='center', va='center', fontsize=10,
               bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.8))
    
    def _create_no_data_chart(self, message: str) -> str:
        """Create a chart indicating no data is available"""
        fig, ax = plt.subplots(figsize=(10, 6))
        ax.text(0.5, 0.5, message, ha='center', va='center', fontsize=16,
               transform=ax.transAxes,
               bbox=dict(boxstyle="round,pad=0.3", facecolor="lightgray", alpha=0.5))
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis('off')
        plt.tight_layout()
        return self._save_plot_as_base64(fig)
    
    def _save_plot_as_base64(self, fig) -> str:
        """Convert matplotlib figure to base64 string"""
        buffer = io.BytesIO()
        fig.savefig(buffer, format='png', dpi=150, bbox_inches='tight', 
                   facecolor='white', edgecolor='none')
        buffer.seek(0)
        
        # Convert to base64
        image_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
        
        # Clean up
        buffer.close()
        plt.close(fig)
        
        return f"data:image/png;base64,{image_base64}"
    
    def save_chart_to_file(self, chart_base64: str, filename: str) -> str:
        """Save base64 chart to file"""
        # Remove the data URL prefix
        image_data = chart_base64.split(',')[1]
        
        # Decode and save
        with open(self.output_dir / filename, 'wb') as f:
            f.write(base64.b64decode(image_data))
        
        return str(self.output_dir / filename)

# Global visualizer instance
greenhouse_visualizer = GreenhouseVisualizer()