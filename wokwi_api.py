"""
Wokwi API Integration Module
Provides endpoints to receive and process IoT sensor data from Wokwi simulations
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from datetime import datetime
from typing import Dict, List, Optional
import json
import os
from database import get_db, SensorReading

router = APIRouter()

class WokwiSensorData(BaseModel):
    device_id: str
    sensor_type: str
    value: float
    unit: str
    timestamp: str
    source: str = "wokwi_simulation"

class WokwiStatus(BaseModel):
    is_connected: bool
    last_update: Optional[str]
    active_sensors: List[str]
    data_points_received: int

# Global status tracking
wokwi_status = {
    "is_connected": False,
    "last_update": None,
    "active_sensors": [],
    "data_points_received": 0
}

@router.post("/sensor-data")
async def receive_sensor_data(sensor_data: WokwiSensorData, background_tasks: BackgroundTasks):
    """
    Receive sensor data from Wokwi simulation
    """
    try:
        # Update status
        wokwi_status["is_connected"] = True
        wokwi_status["last_update"] = datetime.now().isoformat()
        
        if sensor_data.sensor_type not in wokwi_status["active_sensors"]:
            wokwi_status["active_sensors"].append(sensor_data.sensor_type)
        
        wokwi_status["data_points_received"] += 1
        
        # Process in background
        background_tasks.add_task(process_wokwi_data, sensor_data)
        
        return {
            "status": "success",
            "message": f"Received {sensor_data.sensor_type} data",
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing sensor data: {str(e)}")

@router.get("/status")
async def get_wokwi_status():
    """
    Get current Wokwi integration status
    """
    # Check if connection is still active (no data for more than 30 seconds means disconnected)
    if wokwi_status["last_update"]:
        last_update = datetime.fromisoformat(wokwi_status["last_update"])
        time_diff = (datetime.now() - last_update).total_seconds()
        if time_diff > 30:
            wokwi_status["is_connected"] = False
    
    return WokwiStatus(**wokwi_status)

@router.get("/latest-data")
async def get_latest_wokwi_data():
    """
    Get latest sensor readings from Wokwi
    """
    try:
        db = get_db()
        cursor = db.cursor()
        
        # Get latest reading for each sensor type from Wokwi
        cursor.execute("""
            SELECT sensor_type, value, unit, timestamp, device_id
            FROM sensor_readings 
            WHERE source = 'wokwi_simulation'
            AND timestamp = (
                SELECT MAX(timestamp) 
                FROM sensor_readings sr2 
                WHERE sr2.sensor_type = sensor_readings.sensor_type 
                AND sr2.source = 'wokwi_simulation'
            )
            ORDER BY timestamp DESC
        """)
        
        readings = cursor.fetchall()
        
        latest_data = {}
        for reading in readings:
            sensor_type, value, unit, timestamp, device_id = reading
            latest_data[sensor_type] = {
                "value": value,
                "unit": unit,
                "timestamp": timestamp,
                "device_id": device_id
            }
        
        return {
            "status": "success",
            "data": latest_data,
            "count": len(latest_data)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving data: {str(e)}")

@router.get("/history/{sensor_type}")
async def get_sensor_history(sensor_type: str, limit: int = 100):
    """
    Get historical data for a specific sensor type
    """
    try:
        db = get_db()
        cursor = db.cursor()
        
        cursor.execute("""
            SELECT value, unit, timestamp, device_id
            FROM sensor_readings 
            WHERE sensor_type = ? AND source = 'wokwi_simulation'
            ORDER BY timestamp DESC
            LIMIT ?
        """, (sensor_type, limit))
        
        readings = cursor.fetchall()
        
        history = []
        for reading in readings:
            value, unit, timestamp, device_id = reading
            history.append({
                "value": value,
                "unit": unit,
                "timestamp": timestamp,
                "device_id": device_id
            })
        
        return {
            "status": "success",
            "sensor_type": sensor_type,
            "data": history,
            "count": len(history)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving history: {str(e)}")

@router.delete("/reset")
async def reset_wokwi_data():
    """
    Reset Wokwi integration data (for testing purposes)
    """
    try:
        db = get_db()
        cursor = db.cursor()
        
        # Delete all Wokwi sensor readings
        cursor.execute("DELETE FROM sensor_readings WHERE source = 'wokwi_simulation'")
        db.commit()
        
        # Reset status
        global wokwi_status
        wokwi_status = {
            "is_connected": False,
            "last_update": None,
            "active_sensors": [],
            "data_points_received": 0
        }
        
        return {
            "status": "success",
            "message": "Wokwi data reset successfully"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error resetting data: {str(e)}")

async def process_wokwi_data(sensor_data: WokwiSensorData):
    """
    Background task to process and store Wokwi sensor data
    """
    try:
        db = get_db()
        cursor = db.cursor()
        
        # Convert timestamp
        timestamp = datetime.fromisoformat(sensor_data.timestamp.replace('Z', '+00:00'))
        
        # Store in database
        cursor.execute("""
            INSERT INTO sensor_readings 
            (device_id, sensor_type, value, unit, timestamp, source, user_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            sensor_data.device_id,
            sensor_data.sensor_type,
            sensor_data.value,
            sensor_data.unit,
            timestamp.isoformat(),
            sensor_data.source,
            "wokwi_system"  # System user for Wokwi data
        ))
        
        db.commit()
        
        # Log successful processing
        print(f"✓ Stored Wokwi data: {sensor_data.sensor_type} = {sensor_data.value}{sensor_data.unit}")
        
        # Trigger any additional processing (e.g., alerts, automation)
        await trigger_automation_if_needed(sensor_data)
        
    except Exception as e:
        print(f"✗ Error processing Wokwi data: {e}")

async def trigger_automation_if_needed(sensor_data: WokwiSensorData):
    """
    Trigger automation rules based on Wokwi sensor data
    """
    try:
        # Example: Temperature-based automation
        if sensor_data.sensor_type == "temperature":
            if sensor_data.value > 30:
                print(f"🌡️ High temperature alert: {sensor_data.value}°C - Consider activating cooling")
            elif sensor_data.value < 15:
                print(f"🌡️ Low temperature alert: {sensor_data.value}°C - Consider activating heating")
        
        # Example: Light-based automation
        elif sensor_data.sensor_type == "brightness":
            if sensor_data.value < 20:
                print(f"💡 Low light alert: {sensor_data.value}% - Consider activating LED grow lights")
        
        # Example: LED intensity monitoring
        elif sensor_data.sensor_type == "led_intensity":
            if sensor_data.value > 90:
                print(f"💡 High LED intensity: {sensor_data.value}% - Optimal for plant growth")
        
    except Exception as e:
        print(f"✗ Error in automation trigger: {e}")

# Export router for main application
__all__ = ["router"]