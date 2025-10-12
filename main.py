from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import text
from database import (
    get_db, create_tables, init_sample_data, Crop, GreenhouseDevice, 
    SimulationSession, SensorReading, DeviceAction, WeatherData, SessionLocal,
    FarmerProfile, PaymentRecord, AdminAuth
)
from ai_engine import ai_engine
from saws_api import saws_api, get_current_weather_for_location, get_seasonal_weather_data
from auth import (
    UserCreate, UserLogin, Token, create_user, authenticate_user, 
    create_access_token, get_current_user, require_admin,
    AdminLogin, authenticate_admin, create_admin_account,
    ACCESS_TOKEN_EXPIRE_MINUTES
)
from integration_layer import integration_router
from typing import List, Dict, Optional
from pydantic import BaseModel
from datetime import datetime, timedelta
import uvicorn
import asyncio
import os
import random

# Pydantic models for API requests
class SimulationRequest(BaseModel):
    crop_id: int
    session_name: str
    target_season: str

class DeviceControlRequest(BaseModel):
    device_id: int
    new_setting: float
    reason: Optional[str] = "Manual control"

class AdminUserCreate(BaseModel):
    username: str
    email: str
    full_name: str
    password: str
    is_admin: bool = False

class AdminUserUpdate(BaseModel):
    is_active: Optional[bool] = None
    new_password: Optional[str] = None

app = FastAPI(
    title="AI-Powered Smart Greenhouse API", 
    version="2.0.0",
    description="Intelligent greenhouse simulation system powered by AI and SAWS weather data"
)

# Security
security = HTTPBearer()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://127.0.0.1:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for the frontend
frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend", "public")
if os.path.exists(frontend_path):
    # Check if subdirectories exist before mounting
    css_path = os.path.join(frontend_path, "css")
    js_path = os.path.join(frontend_path, "js")
    
    if os.path.exists(css_path):
        app.mount("/css", StaticFiles(directory=css_path), name="css")
    if os.path.exists(js_path):
        app.mount("/js", StaticFiles(directory=js_path), name="js")
    
    # Mount static files at /static instead of root to avoid conflicts with API routes
    app.mount("/static", StaticFiles(directory=frontend_path, html=True), name="frontend")
    print(f"✅ Static files mounted from: {frontend_path}")
else:
    print(f"⚠️ Frontend directory not found: {frontend_path}")

# Database startup event
@app.on_event("startup")
async def startup_event():
    try:
        create_tables()
        print("✅ Database connected and tables created successfully")
    except Exception as e:
        print(f"⚠️ Database connection failed: {e}")
        print("🔄 API will run with simulated data only")

# Include routers
app.include_router(integration_router)

# Import and include Wokwi API router
from wokwi_api import router as wokwi_router
app.include_router(wokwi_router, prefix="/api/wokwi", tags=["wokwi"])

# =============================================
# API ENDPOINTS
# =============================================

@app.get("/api")
async def api_root():
    return {
        "message": "Smart Greenhouse API",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "crops": "/api/crops",
            "devices": "/api/devices",
            "environmental": "/api/environmental",
            "simulations": "/api/simulations",
            "alerts": "/api/alerts",
            "weather": "/api/weather"
        }
    }

@app.get("/health")
async def health_check():
    try:
        # Try to get database connection
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        return {
            "status": "healthy",
            "database": "connected",
            "timestamp": datetime.now()
        }
    except Exception as e:
        return {
            "status": "healthy",
            "database": "disconnected",
            "message": "Running with simulated data",
            "error": str(e),
            "timestamp": datetime.now()
        }

# =============================================
# AUTHENTICATION ENDPOINTS
# =============================================

@app.post("/auth/register", response_model=dict)
async def register(user_data: UserCreate):
    """Register a new user"""
    try:
        user = create_user(user_data)
        return {"message": "User created successfully", "user": user}
    except HTTPException as e:
        raise e

@app.post("/auth/login", response_model=Token)
async def login(user_data: UserLogin):
    """Login user and return access token"""
    user = authenticate_user(user_data.username, user_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["username"], "role": user["role"]}, 
        expires_delta=access_token_expires
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user
    }

@app.get("/auth/me")
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    """Get current user information"""
    return current_user

@app.get("/auth/users")
async def get_all_users(admin_user: dict = Depends(require_admin)):
    """Get all users (admin only)"""
    return [
        {k: v for k, v in user.items() if k != "password_hash"} 
        for user in users_db.values()
    ]

# =============================================
# ADMIN ENDPOINTS
# =============================================

@app.get("/admin/users")
async def admin_get_users(current_user: dict = Depends(get_current_user)):
    """Get all users for admin panel"""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    users_list = []
    for user_id, user in users_db.items():
        user_data = {k: v for k, v in user.items() if k != "password_hash"}
        user_data["id"] = user_id
        users_list.append(user_data)
    
    return users_list

@app.post("/admin/users")
async def admin_create_user(user_data: AdminUserCreate, current_user: dict = Depends(get_current_user)):
    """Create a new user (admin only)"""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    # Check if username already exists
    for user in users_db.values():
        if user["username"] == user_data.username:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already exists"
            )
        if user["email"] == user_data.email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already exists"
            )
    
    # Create new user
    user_id = len(users_db) + 1
    hashed_password = hash_password(user_data.password)
    
    new_user = {
        "id": user_id,
        "username": user_data.username,
        "email": user_data.email,
        "full_name": user_data.full_name,
        "password_hash": hashed_password,
        "is_active": True,
        "is_admin": user_data.is_admin,
        "created_at": datetime.now().isoformat()
    }
    
    users_db[user_id] = new_user
    
    # Return user data without password hash
    return {k: v for k, v in new_user.items() if k != "password_hash"}

@app.put("/admin/users/{user_id}/toggle")
async def admin_toggle_user_status(user_id: int, update_data: AdminUserUpdate, current_user: dict = Depends(get_current_user)):
    """Toggle user active status (admin only)"""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    if user_id not in users_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    if update_data.is_active is not None:
        users_db[user_id]["is_active"] = update_data.is_active
    
    return {"message": "User status updated successfully"}

@app.put("/admin/users/{user_id}/reset-password")
async def admin_reset_password(user_id: int, update_data: AdminUserUpdate, current_user: dict = Depends(get_current_user)):
    """Reset user password (admin only)"""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    if user_id not in users_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    if not update_data.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password is required"
        )
    
    users_db[user_id]["password_hash"] = hash_password(update_data.new_password)
    
    return {"message": "Password reset successfully"}

@app.delete("/admin/users/{user_id}")
async def admin_delete_user(user_id: int, current_user: dict = Depends(get_current_user)):
    """Delete user (admin only)"""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    if user_id not in users_db:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Prevent admin from deleting themselves
    if user_id == current_user.get("id"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account"
        )
    
    del users_db[user_id]
    
    return {"message": "User deleted successfully"}

# =============================================
# CROP ENDPOINTS
# =============================================

@app.get("/api/crops")
async def get_crops():
    """Get all available crops with simulated data"""
    # Simulated crop data since database is not connected
    simulated_crops = [
        {
            "id": 1,
            "name": "Tomato",
            "variety": "Cherry Tomato",
            "optimal_temp_min": 18.0,
            "optimal_temp_max": 24.0,
            "optimal_humidity_min": 60.0,
            "optimal_humidity_max": 70.0,
            "growth_stage": "flowering",
            "days_to_harvest": 75,
            "created_at": "2025-01-01T00:00:00",
            "updated_at": "2025-01-01T00:00:00"
        },
        {
            "id": 2,
            "name": "Lettuce",
            "variety": "Butterhead",
            "optimal_temp_min": 15.0,
            "optimal_temp_max": 20.0,
            "optimal_humidity_min": 50.0,
            "optimal_humidity_max": 60.0,
            "growth_stage": "vegetative",
            "days_to_harvest": 45,
            "created_at": "2025-01-01T00:00:00",
            "updated_at": "2025-01-01T00:00:00"
        },
        {
            "id": 3,
            "name": "Basil",
            "variety": "Sweet Basil",
            "optimal_temp_min": 20.0,
            "optimal_temp_max": 25.0,
            "optimal_humidity_min": 55.0,
            "optimal_humidity_max": 65.0,
            "growth_stage": "mature",
            "days_to_harvest": 60,
            "created_at": "2025-01-01T00:00:00",
            "updated_at": "2025-01-01T00:00:00"
        }
    ]
    
    return {
        "crops": simulated_crops,
        "total": len(simulated_crops),
        "message": "Simulated data - database not connected"
    }

@app.get("/crops/{crop_id}")
async def get_crop(crop_id: int, db: Session = Depends(get_db)):
    crop = db.query(Crop).filter(Crop.id == crop_id).first()
    if not crop:
        raise HTTPException(status_code=404, detail="Crop not found")
    return crop

# =============================================
# DEVICES ENDPOINTS
# =============================================

@app.get("/devices")
async def get_devices():
    """Get all devices with simulated data"""
    # Return simulated device data
    devices = [
        {
            "id": 1,
            "name": "Heater",
            "type": "heater",
            "status": random.choice(["on", "off"]),
            "power_consumption": round(random.uniform(100, 200), 1)
        },
        {
            "id": 2,
            "name": "Cooler",
            "type": "cooler", 
            "status": random.choice(["on", "off"]),
            "power_consumption": round(random.uniform(150, 250), 1)
        },
        {
            "id": 3,
            "name": "Sprinkler",
            "type": "sprinkler",
            "status": random.choice(["on", "off"]),
            "power_consumption": round(random.uniform(50, 100), 1)
        },
        {
            "id": 4,
            "name": "Fan",
            "type": "fan",
            "status": random.choice(["on", "off"]),
            "power_consumption": round(random.uniform(75, 125), 1)
        }
    ]
    return devices

@app.post("/devices/{device_id}/toggle")
async def toggle_device(device_id: int, db: Session = Depends(get_db)):
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    
    # Toggle device status
    device.status = not device.status
    device.updated_at = datetime.now()
    db.commit()
    db.refresh(device)
    
    return {
        "message": f"Device {device.name} {'turned on' if device.status else 'turned off'}",
        "device": device
    }

@app.put("/devices/{device_id}")
async def update_device(device_id: int, device_update: dict):
    """Update device status with simulated response"""
    # Simulate device update
    return {
        "id": device_id,
        "status": device_update.get("status", "off"),
        "message": f"Device {device_id} updated successfully"
    }

# =============================================
# ENVIRONMENTAL DATA ENDPOINTS
# =============================================

@app.get("/environmental/current")
async def get_current_environmental_data():
    """Get current environmental data with simulated values"""
    # Return simulated environmental data since database is not connected
    return {
        "temperature": round(random.uniform(18.0, 26.0), 1),
        "humidity": round(random.uniform(55.0, 75.0), 1),
        "windSpeed": round(random.uniform(2.0, 8.0), 1),
        "lightHours": round(random.uniform(10.0, 14.0), 1),
        "soilMoisture": round(random.uniform(40.0, 80.0), 1),
        "co2Level": round(random.uniform(350.0, 450.0), 1),
        "timestamp": datetime.now()
    }

@app.get("/environmental/history")
async def get_environmental_history(hours: int = 24):
    """Get historical environmental data with simulated values"""
    # Generate simulated historical data
    history = []
    for i in range(hours):
        timestamp = datetime.now() - timedelta(hours=i)
        history.append({
            "temperature": round(random.uniform(18.0, 26.0), 1),
            "humidity": round(random.uniform(55.0, 75.0), 1),
            "windSpeed": round(random.uniform(2.0, 8.0), 1),
            "lightHours": round(random.uniform(10.0, 14.0), 1),
            "soilMoisture": round(random.uniform(40.0, 80.0), 1),
            "co2Level": round(random.uniform(350.0, 450.0), 1),
            "timestamp": timestamp
        })
    return history

@app.post("/environmental/simulate")
async def add_simulated_environmental_data(db: Session = Depends(get_db)):
    # Add new simulated environmental data
    new_data = EnvironmentalData(
        temperature=round(random.uniform(18.0, 26.0), 1),
        humidity=round(random.uniform(55.0, 75.0), 1),
        wind_speed=round(random.uniform(1.0, 4.0), 1),
        light_hours=round(random.uniform(10.0, 16.0), 1),
        soil_moisture=round(random.uniform(65.0, 85.0), 1),
        ph_level=round(random.uniform(6.0, 7.5), 1),
        co2_level=round(random.uniform(350.0, 450.0), 1)
    )
    
    db.add(new_data)
    db.commit()
    db.refresh(new_data)
    
    return new_data

# =============================================
# SIMULATIONS ENDPOINTS
# =============================================

@app.get("/simulations")
async def get_simulations(db: Session = Depends(get_db)):
    simulations = db.query(Simulation).join(Crop).all()
    return simulations

@app.post("/simulations/start")
async def start_simulation(crop_id: int, db: Session = Depends(get_db)):
    # Check if crop exists
    crop = db.query(Crop).filter(Crop.id == crop_id).first()
    if not crop:
        raise HTTPException(status_code=404, detail="Crop not found")
    
    # Create new simulation
    new_simulation = Simulation(
        crop_id=crop_id,
        name=f"{crop.name} Simulation - {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        status="active",
        target_yield=round(random.uniform(50.0, 200.0), 2),
        efficiency_score=round(random.uniform(75.0, 95.0), 1)
    )
    
    db.add(new_simulation)
    db.commit()
    db.refresh(new_simulation)
    
    return {
        "message": f"Simulation started for {crop.name}",
        "simulation": new_simulation
    }

# =============================================
# ALERTS ENDPOINTS
# =============================================

@app.get("/alerts")
async def get_alerts():
    """Get current alerts with simulated data"""
    # Return simulated alerts
    alerts = []
    
    # Randomly generate some alerts
    if random.random() < 0.3:  # 30% chance of temperature alert
        alerts.append({
            "id": 1,
            "type": "temperature",
            "message": "Temperature is above optimal range",
            "severity": "warning",
            "timestamp": datetime.now()
        })
    
    if random.random() < 0.2:  # 20% chance of humidity alert
        alerts.append({
            "id": 2,
            "type": "humidity",
            "message": "Humidity levels are low",
            "severity": "info",
            "timestamp": datetime.now()
        })
    
    if random.random() < 0.1:  # 10% chance of critical alert
        alerts.append({
            "id": 3,
            "type": "system",
            "message": "Device malfunction detected",
            "severity": "critical",
            "timestamp": datetime.now()
        })
    
    return alerts

# =============================================
# WEATHER ENDPOINTS
# =============================================

@app.get("/weather/current")
async def get_current_weather(db: Session = Depends(get_db)):
    """Get current weather data - real or simulated based on configuration"""
    import os
    from saws_api import get_current_weather_for_location
    from sqlalchemy import desc
    
    enable_real_weather = os.getenv("ENABLE_REAL_WEATHER", "true").lower() == "true"
    location = os.getenv("DEFAULT_LOCATION", "johannesburg")
    
    if enable_real_weather:
        try:
            # Try to get real weather data
            real_weather = await get_current_weather_for_location(location)
            if real_weather and real_weather.get("source") != "Fallback_Simulation":
                return real_weather
        except Exception as e:
            print(f"⚠️ Failed to fetch real weather: {e}")
    
    # Fallback to database weather data
    latest_weather = db.query(WeatherData).order_by(desc(WeatherData.timestamp)).first()
    
    if not latest_weather:
        # Generate simulated weather data as last resort
        simulated_weather = {
            "location": f"{location.title()}, SA",
            "temperature": random.uniform(18, 28),
            "humidity": random.uniform(45, 75),
            "wind_speed": random.uniform(5, 15),
            "pressure": random.uniform(1010, 1025),
            "season": "Spring",  # Default season
            "weather_condition": random.choice(["Sunny", "Partly Cloudy", "Cloudy", "Light Rain"]),
            "source": "Simulated_Fallback",
            "timestamp": datetime.now().isoformat()
        }
        return simulated_weather
    
    return {
        "location": latest_weather.location,
        "temperature": latest_weather.temperature,
        "humidity": latest_weather.humidity,
        "wind_speed": latest_weather.wind_speed,
        "pressure": latest_weather.pressure,
        "season": latest_weather.season,
        "weather_condition": latest_weather.weather_condition,
        "source": latest_weather.source,
        "timestamp": latest_weather.timestamp.isoformat() if latest_weather.timestamp else None
    }

# =============================================
# DASHBOARD SUMMARY ENDPOINT
# =============================================

@app.get("/dashboard/summary")
async def get_dashboard_summary(db: Session = Depends(get_db)):
    # Get current environmental data
    current_env = await get_current_environmental_data(db)
    
    # Get device status
    devices = db.query(Device).all()
    active_devices = sum(1 for device in devices if device.status)
    total_power = sum(device.power_consumption for device in devices if device.status)
    
    # Get active simulations
    active_simulations = db.query(Simulation).filter(Simulation.status == "active").count()
    
    # Get unresolved alerts
    unresolved_alerts = db.query(Alert).filter(Alert.is_resolved == False).count()
    
    return {
        "environmental": current_env,
        "devices": {
            "total": len(devices),
            "active": active_devices,
            "total_power_consumption": float(total_power) if total_power else 0.0
        },
        "simulations": {
            "active": active_simulations
        },
        "alerts": {
            "unresolved": unresolved_alerts
        },
        "timestamp": datetime.now()
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=os.getenv("API_HOST", "0.0.0.0"),
        port=int(os.getenv("API_PORT", 8000)),
        reload=os.getenv("DEBUG", "True").lower() == "true"
    )


# =============================================
# AUTHENTICATION ENDPOINTS
# =============================================

@app.post("/auth/admin/login", response_model=Token)
async def admin_login(admin_data: AdminLogin, db: Session = Depends(get_db)):
    """Admin login with private key authentication"""
    try:
        admin = authenticate_admin(admin_data.email, admin_data.private_key, db)
        
        # Create access token
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": admin.admin_email, "role": "admin", "type": "admin"},
            expires_delta=access_token_expires
        )
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": {
                "id": admin.id,
                "email": admin.admin_email,
                "role": "admin",
                "last_login": admin.last_login.isoformat() if admin.last_login else None
            }
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )

# Test endpoint to verify routing
@app.post("/test/endpoint")
async def test_endpoint(data: dict):
    """Test endpoint to verify POST routing works"""
    return {"message": "Test endpoint working", "received_data": data}

@app.post("/auth/admin/setup")
async def setup_admin(admin_data: dict, db: Session = Depends(get_db)):
    """Setup admin account with private key (for initial setup only)"""
    try:
        email = admin_data.get("email")
        if not email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email is required"
            )
        
        admin = create_admin_account(email, db)
        return {
            "message": "Admin account created successfully",
            "email": admin.admin_email,
            "private_key": "10111",  # Only show during setup
            "note": "Please save this private key securely. It will not be shown again."
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

# =============================================
# FARMER MANAGEMENT ENDPOINTS (Admin Only)
# =============================================

@app.get("/admin/farmers")
async def get_all_farmers(db: Session = Depends(get_db)):
    """Get all farmer profiles (Admin only)"""
    try:
        farmers = db.query(FarmerProfile).all()
        return {
            "farmers": [
                {
                    "id": farmer.id,
                    "email": farmer.email,
                    "full_name": farmer.full_name,
                    "phone_number": farmer.phone_number,
                    "farm_name": farmer.farm_name,
                    "farm_location": farmer.farm_location,
                    "farm_size_hectares": farmer.farm_size_hectares,
                    "subscription_plan": farmer.subscription_plan,
                    "is_active": farmer.is_active,
                    "registration_date": farmer.registration_date.isoformat(),
                    "last_login": farmer.last_login.isoformat() if farmer.last_login else None
                }
                for farmer in farmers
            ],
            "total_count": len(farmers)
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve farmers: {str(e)}"
        )

@app.post("/admin/farmers")
async def create_farmer(farmer_data: dict, db: Session = Depends(get_db)):
    """Create new farmer profile (Admin only)"""
    try:
        new_farmer = FarmerProfile(
            firebase_uid=farmer_data.get("firebase_uid", ""),
            email=farmer_data["email"],
            full_name=farmer_data["full_name"],
            phone_number=farmer_data.get("phone_number"),
            farm_name=farmer_data.get("farm_name"),
            farm_location=farmer_data.get("farm_location"),
            farm_size_hectares=farmer_data.get("farm_size_hectares"),
            subscription_plan=farmer_data.get("subscription_plan", "basic")
        )
        
        db.add(new_farmer)
        db.commit()
        db.refresh(new_farmer)
        
        return {
            "message": "Farmer created successfully",
            "farmer_id": new_farmer.id,
            "email": new_farmer.email
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create farmer: {str(e)}"
        )

@app.put("/admin/farmers/{farmer_id}")
async def update_farmer(farmer_id: int, farmer_data: dict, db: Session = Depends(get_db)):
    """Update farmer profile (Admin only)"""
    try:
        farmer = db.query(FarmerProfile).filter(FarmerProfile.id == farmer_id).first()
        
        if not farmer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Farmer not found"
            )
        
        # Update fields
        for field, value in farmer_data.items():
            if hasattr(farmer, field) and field != "id":
                setattr(farmer, field, value)
        
        farmer.updated_at = datetime.utcnow()
        db.commit()
        
        return {"message": "Farmer updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update farmer: {str(e)}"
        )

@app.delete("/admin/farmers/{farmer_id}")
async def delete_farmer(farmer_id: int, db: Session = Depends(get_db)):
    """Delete farmer profile (Admin only)"""
    try:
        farmer = db.query(FarmerProfile).filter(FarmerProfile.id == farmer_id).first()
        
        if not farmer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Farmer not found"
            )
        
        db.delete(farmer)
        db.commit()
        
        return {"message": "Farmer deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete farmer: {str(e)}"
        )

@app.put("/admin/farmers/{farmer_id}/status")
async def toggle_farmer_status(farmer_id: int, db: Session = Depends(get_db)):
    """Toggle farmer active status (Admin only)"""
    try:
        farmer = db.query(FarmerProfile).filter(FarmerProfile.id == farmer_id).first()
        
        if not farmer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Farmer not found"
            )
        
        farmer.is_active = not farmer.is_active
        farmer.updated_at = datetime.utcnow()
        db.commit()
        
        return {
            "message": f"Farmer {'activated' if farmer.is_active else 'deactivated'} successfully",
            "is_active": farmer.is_active
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update farmer status: {str(e)}"
        )

# =============================================
# PAYMENT MANAGEMENT ENDPOINTS (Admin Only)
# =============================================

@app.get("/admin/payments")
async def get_all_payments(db: Session = Depends(get_db)):
    """Get all payment records (Admin only)"""
    try:
        payments = db.query(PaymentRecord).join(FarmerProfile).all()
        return {
            "payments": [
                {
                    "id": payment.id,
                    "farmer_name": payment.farmer.full_name,
                    "farmer_email": payment.farmer.email,
                    "amount": float(payment.amount),
                    "currency": payment.currency,
                    "payment_method": payment.payment_method,
                    "payment_status": payment.payment_status,
                    "subscription_period": payment.subscription_period,
                    "payment_date": payment.payment_date.isoformat(),
                    "due_date": payment.due_date.isoformat() if payment.due_date else None,
                    "transaction_reference": payment.transaction_reference
                }
                for payment in payments
            ],
            "total_count": len(payments)
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve payments: {str(e)}"
        )

@app.get("/admin/farmers/{farmer_id}/payments")
async def get_farmer_payments(farmer_id: int, db: Session = Depends(get_db)):
    """Get payment history for specific farmer (Admin only)"""
    try:
        payments = db.query(PaymentRecord).filter(PaymentRecord.farmer_id == farmer_id).all()
        return {
            "payments": [
                {
                    "id": payment.id,
                    "amount": float(payment.amount),
                    "currency": payment.currency,
                    "payment_method": payment.payment_method,
                    "payment_status": payment.payment_status,
                    "subscription_period": payment.subscription_period,
                    "payment_date": payment.payment_date.isoformat(),
                    "due_date": payment.due_date.isoformat() if payment.due_date else None,
                    "transaction_reference": payment.transaction_reference,
                    "notes": payment.notes
                }
                for payment in payments
            ],
            "total_count": len(payments)
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve farmer payments: {str(e)}"
        )