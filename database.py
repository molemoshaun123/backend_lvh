from sqlalchemy import create_engine, Column, Integer, String, Boolean, DECIMAL, TIMESTAMP, TEXT, DATE, ForeignKey, Float, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.sql import func
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

# Database URL - fallback to SQLite for development if PostgreSQL fails
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./smart_greenhouse.db")

try:
    # Try PostgreSQL first
    if DATABASE_URL.startswith("postgresql"):
        engine = create_engine(DATABASE_URL)
        # Test connection
        engine.connect()
        print("✅ Connected to PostgreSQL database")
except Exception as e:
    print(f"⚠️ PostgreSQL connection failed: {e}")
    print("🔄 Falling back to SQLite database")
    DATABASE_URL = "sqlite:///./smart_greenhouse.db"
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()

# Database dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# =============================================
# SQLAlchemy Models for AI Greenhouse System
# =============================================

class Crop(Base):
    __tablename__ = "crops"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    scientific_name = Column(String(150))
    ideal_temp_min = Column(DECIMAL(5,2), nullable=False)
    ideal_temp_max = Column(DECIMAL(5,2), nullable=False)
    ideal_humidity_min = Column(DECIMAL(5,2), nullable=False)
    ideal_humidity_max = Column(DECIMAL(5,2), nullable=False)
    ideal_light_hours = Column(DECIMAL(4,2), nullable=False)
    growing_season = Column(String(50))
    growth_duration_days = Column(Integer)
    description = Column(TEXT)
    image_url = Column(String(255))
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    simulations = relationship("Simulation", back_populates="crop")
    ai_predictions = relationship("AIPrediction", back_populates="crop")

class GreenhouseDevice(Base):
    __tablename__ = "greenhouse_devices"
    
    id = Column(Integer, primary_key=True, index=True)
    device_type = Column(String(50), nullable=False)  # LED, heater, AC, fan, sprinkler
    device_name = Column(String(100), nullable=False)
    location = Column(String(100))  # Zone in greenhouse
    is_active = Column(Boolean, default=True)
    current_setting = Column(Float, default=0.0)  # Current power/intensity level
    max_capacity = Column(Float, nullable=False)  # Maximum capacity
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())

class WeatherData(Base):
    __tablename__ = "weather_data"
    
    id = Column(Integer, primary_key=True, index=True)
    location = Column(String(100), nullable=False)
    temperature = Column(Float, nullable=False)
    humidity = Column(Float, nullable=False)
    wind_speed = Column(Float, nullable=False)
    pressure = Column(Float)
    season = Column(String(20))
    weather_condition = Column(String(50))
    timestamp = Column(TIMESTAMP, server_default=func.now())
    source = Column(String(50), default="SAWS")  # SAWS or simulated

class SimulationSession(Base):
    __tablename__ = "simulation_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    crop_id = Column(Integer, ForeignKey("crops.id"), nullable=False)
    session_name = Column(String(100), nullable=False)
    target_season = Column(String(20), nullable=False)
    start_time = Column(TIMESTAMP, server_default=func.now())
    end_time = Column(TIMESTAMP)
    is_active = Column(Boolean, default=True)
    ai_recommendations = Column(JSON)  # Store AI suggestions
    
    # Relationships
    crop = relationship("Crop")

class SensorReading(Base):
    __tablename__ = "sensor_readings"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("simulation_sessions.id"), nullable=False)
    sensor_type = Column(String(50), nullable=False)  # temperature, humidity, light, soil_moisture
    value = Column(Float, nullable=False)
    unit = Column(String(20), nullable=False)
    location = Column(String(100))
    timestamp = Column(TIMESTAMP, server_default=func.now())
    
    # Relationships
    session = relationship("SimulationSession")

class DeviceAction(Base):
    __tablename__ = "device_actions"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("simulation_sessions.id"), nullable=False)
    device_id = Column(Integer, ForeignKey("greenhouse_devices.id"), nullable=False)
    action_type = Column(String(50), nullable=False)  # turn_on, turn_off, adjust_intensity
    previous_setting = Column(Float)
    new_setting = Column(Float, nullable=False)
    reason = Column(TEXT)  # AI reasoning for the action
    timestamp = Column(TIMESTAMP, server_default=func.now())
    
    # Relationships
    session = relationship("SimulationSession")
    device = relationship("GreenhouseDevice")

class FarmerProfile(Base):
    __tablename__ = "farmer_profiles"
    
    id = Column(Integer, primary_key=True, index=True)
    firebase_uid = Column(String(128), unique=True, nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    full_name = Column(String(200), nullable=False)
    phone_number = Column(String(20))
    farm_name = Column(String(200))
    farm_location = Column(String(300))
    farm_size_hectares = Column(Float)
    subscription_plan = Column(String(50), default="basic")  # basic, premium, enterprise
    is_active = Column(Boolean, default=True)
    registration_date = Column(TIMESTAMP, server_default=func.now())
    last_login = Column(TIMESTAMP)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())

class PaymentRecord(Base):
    __tablename__ = "payment_records"
    
    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("farmer_profiles.id"), nullable=False)
    amount = Column(DECIMAL(10,2), nullable=False)
    currency = Column(String(3), default="ZAR")  # South African Rand
    payment_method = Column(String(50))  # card, bank_transfer, mobile_money
    payment_status = Column(String(20), default="pending")  # pending, completed, failed, refunded
    subscription_period = Column(String(20))  # monthly, quarterly, yearly
    payment_date = Column(TIMESTAMP, server_default=func.now())
    due_date = Column(DATE)
    transaction_reference = Column(String(100), unique=True)
    notes = Column(TEXT)
    created_at = Column(TIMESTAMP, server_default=func.now())
    
    # Relationships
    farmer = relationship("FarmerProfile")

class AdminAuth(Base):
    __tablename__ = "admin_auth"
    
    id = Column(Integer, primary_key=True, index=True)
    admin_email = Column(String(255), unique=True, nullable=False)
    private_key_hash = Column(String(255), nullable=False)  # Hashed version of private key
    is_active = Column(Boolean, default=True)
    last_login = Column(TIMESTAMP)
    login_attempts = Column(Integer, default=0)
    locked_until = Column(TIMESTAMP)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())

# Create tables function
def create_tables():
    Base.metadata.create_all(bind=engine)
    print("✅ Database tables created successfully")

# Initialize with sample data
def init_sample_data():
    db = SessionLocal()
    try:
        # Check if data already exists
        if db.query(Crop).count() > 0:
            return
        
        # Sample crops with South African focus
        crops = [
            Crop(
                name="Tomatoes",
                scientific_name="Solanum lycopersicum",
                ideal_temp_min=18.0,
                ideal_temp_max=26.0,
                ideal_humidity_min=60.0,
                ideal_humidity_max=70.0,
                ideal_light_hours=14.0,
                growing_season="Summer",
                growth_duration_days=90,
                description="Popular vegetable crop suitable for South African climate"
            ),
            Crop(
                name="Lettuce",
                scientific_name="Lactuca sativa",
                ideal_temp_min=15.0,
                ideal_temp_max=20.0,
                ideal_humidity_min=65.0,
                ideal_humidity_max=75.0,
                ideal_light_hours=12.0,
                growing_season="Winter",
                growth_duration_days=45,
                description="Cool season leafy green vegetable"
            ),
            Crop(
                name="Bell Peppers",
                scientific_name="Capsicum annuum",
                ideal_temp_min=20.0,
                ideal_temp_max=28.0,
                ideal_humidity_min=55.0,
                ideal_humidity_max=65.0,
                ideal_light_hours=16.0,
                growing_season="Summer",
                growth_duration_days=75,
                description="Warm season vegetable with high vitamin C content"
            ),
            Crop(
                name="Spinach",
                scientific_name="Spinacia oleracea",
                ideal_temp_min=12.0,
                ideal_temp_max=18.0,
                ideal_humidity_min=70.0,
                ideal_humidity_max=80.0,
                ideal_light_hours=10.0,
                growing_season="Winter",
                growth_duration_days=40,
                description="Nutrient-rich leafy green, ideal for cooler months"
            )
        ]
        
        # Sample greenhouse devices
        devices = [
            GreenhouseDevice(device_type="LED", device_name="LED Panel 1", location="Zone A", max_capacity=100.0),
            GreenhouseDevice(device_type="LED", device_name="LED Panel 2", location="Zone B", max_capacity=100.0),
            GreenhouseDevice(device_type="heater", device_name="Electric Heater 1", location="Zone A", max_capacity=2000.0),
            GreenhouseDevice(device_type="AC", device_name="Air Conditioner 1", location="Central", max_capacity=3000.0),
            GreenhouseDevice(device_type="fan", device_name="Circulation Fan 1", location="Zone A", max_capacity=100.0),
            GreenhouseDevice(device_type="fan", device_name="Circulation Fan 2", location="Zone B", max_capacity=100.0),
            GreenhouseDevice(device_type="sprinkler", device_name="Mist Sprinkler 1", location="Zone A", max_capacity=10.0),
            GreenhouseDevice(device_type="sprinkler", device_name="Mist Sprinkler 2", location="Zone B", max_capacity=10.0),
        ]
        
        db.add_all(crops)
        db.add_all(devices)
        db.commit()
        print("✅ Sample data initialized successfully")
        
    except Exception as e:
        print(f"⚠️ Error initializing sample data: {e}")
        db.rollback()
    finally:
        db.close()

class Device(Base):
    __tablename__ = "devices"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    device_type = Column(String(50), nullable=False)
    status = Column(Boolean, default=False)
    power_consumption = Column(DECIMAL(8,2), default=0.00)
    auto_mode = Column(Boolean, default=True)
    location = Column(String(100))
    description = Column(TEXT)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    device_logs = relationship("DeviceLog", back_populates="device")

class EnvironmentalData(Base):
    __tablename__ = "environmental_data"
    
    id = Column(Integer, primary_key=True, index=True)
    temperature = Column(DECIMAL(5,2), nullable=False)
    humidity = Column(DECIMAL(5,2), nullable=False)
    wind_speed = Column(DECIMAL(5,2), default=0.00)
    light_hours = Column(DECIMAL(4,2), default=0.00)
    soil_moisture = Column(DECIMAL(5,2))
    ph_level = Column(DECIMAL(4,2))
    co2_level = Column(DECIMAL(8,2))
    recorded_at = Column(TIMESTAMP, server_default=func.now())

class Simulation(Base):
    __tablename__ = "simulations"
    
    id = Column(Integer, primary_key=True, index=True)
    crop_id = Column(Integer, ForeignKey("crops.id", ondelete="CASCADE"))
    name = Column(String(200), nullable=False)
    status = Column(String(20), default="active")
    start_date = Column(TIMESTAMP, server_default=func.now())
    end_date = Column(TIMESTAMP)
    target_yield = Column(DECIMAL(10,2))
    actual_yield = Column(DECIMAL(10,2))
    efficiency_score = Column(DECIMAL(5,2))
    notes = Column(TEXT)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    crop = relationship("Crop", back_populates="simulations")
    ai_predictions = relationship("AIPrediction", back_populates="simulation")

class AIPrediction(Base):
    __tablename__ = "ai_predictions"
    
    id = Column(Integer, primary_key=True, index=True)
    crop_id = Column(Integer, ForeignKey("crops.id", ondelete="CASCADE"))
    simulation_id = Column(Integer, ForeignKey("simulations.id", ondelete="CASCADE"))
    prediction_type = Column(String(50))
    predicted_value = Column(DECIMAL(10,2))
    confidence_score = Column(DECIMAL(5,2))
    prediction_date = Column(DATE)
    actual_value = Column(DECIMAL(10,2))
    accuracy_score = Column(DECIMAL(5,2))
    model_version = Column(String(20))
    created_at = Column(TIMESTAMP, server_default=func.now())
    
    # Relationships
    crop = relationship("Crop", back_populates="ai_predictions")
    simulation = relationship("Simulation", back_populates="ai_predictions")

class DeviceLog(Base):
    __tablename__ = "device_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id", ondelete="CASCADE"))
    action = Column(String(50), nullable=False)
    previous_status = Column(Boolean)
    new_status = Column(Boolean)
    trigger_reason = Column(String(200))
    power_consumed = Column(DECIMAL(8,2))
    logged_at = Column(TIMESTAMP, server_default=func.now())
    
    # Relationships
    device = relationship("Device", back_populates="device_logs")

class Alert(Base):
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    alert_type = Column(String(50), nullable=False)
    severity = Column(String(20), default="medium")
    title = Column(String(200), nullable=False)
    message = Column(TEXT, nullable=False)
    is_resolved = Column(Boolean, default=False)
    resolved_at = Column(TIMESTAMP)
    created_at = Column(TIMESTAMP, server_default=func.now())

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(150))
    role = Column(String(20), default="user")
    is_active = Column(Boolean, default=True)
    last_login = Column(TIMESTAMP)
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())

# Create all tables
def create_tables():
    Base.metadata.create_all(bind=engine)