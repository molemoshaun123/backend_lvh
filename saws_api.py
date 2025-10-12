import httpx
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from sqlalchemy.orm import Session
from database import WeatherData, get_db
import os
from dotenv import load_dotenv

load_dotenv()

class SAWSWeatherAPI:
    """
    South African Weather Service API integration
    Fetches real weather data to replicate climate conditions in the greenhouse
    """
    
    def __init__(self):
        self.base_url = os.getenv("SAWS_BASE_URL", "https://api.weatherapi.com/v1")
        self.api_key = os.getenv("WEATHER_API_KEY", "demo_key")  # Fallback to demo
        self.locations = {
            "johannesburg": {"lat": -26.2041, "lon": 28.0473},
            "cape_town": {"lat": -33.9249, "lon": 18.4241},
            "durban": {"lat": -29.8587, "lon": 31.0218},
            "pretoria": {"lat": -25.7479, "lon": 28.2293}
        }
    
    async def fetch_current_weather(self, location: str = "johannesburg") -> Optional[Dict]:
        """Fetch current weather data from SAWS/Weather API"""
        try:
            if location.lower() not in self.locations:
                location = "johannesburg"  # Default fallback
            
            coords = self.locations[location.lower()]
            
            # Using WeatherAPI.com as a reliable alternative to SAWS
            url = f"{self.base_url}/current.json"
            params = {
                "key": self.api_key,
                "q": f"{coords['lat']},{coords['lon']}",
                "aqi": "no"
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.get(url, params=params, timeout=10.0)
                
                if response.status_code == 200:
                    data = response.json()
                    return self._parse_weather_data(data, location)
                else:
                    print(f"⚠️ Weather API error: {response.status_code}")
                    return await self._get_fallback_weather(location)
                    
        except Exception as e:
            print(f"❌ Error fetching weather data: {e}")
            return await self._get_fallback_weather(location)
    
    async def fetch_seasonal_data(self, location: str, season: str) -> List[Dict]:
        """Fetch historical seasonal weather data"""
        try:
            # Calculate date range for the season
            season_dates = self._get_season_date_range(season)
            weather_data = []
            
            for date in season_dates:
                # For demo purposes, we'll simulate seasonal data
                # In production, this would fetch historical data from SAWS
                seasonal_weather = await self._get_seasonal_weather_simulation(location, season, date)
                if seasonal_weather:
                    weather_data.append(seasonal_weather)
            
            return weather_data
            
        except Exception as e:
            print(f"❌ Error fetching seasonal data: {e}")
            return []
    
    def _parse_weather_data(self, api_data: Dict, location: str) -> Dict:
        """Parse weather API response into our format"""
        try:
            current = api_data.get("current", {})
            location_data = api_data.get("location", {})
            
            # Determine season based on current date (Southern Hemisphere)
            current_month = datetime.now().month
            season = self._get_current_season(current_month)
            
            return {
                "location": f"{location_data.get('name', location)}, SA",
                "temperature": current.get("temp_c", 20.0),
                "humidity": current.get("humidity", 60.0),
                "wind_speed": current.get("wind_kph", 10.0),
                "pressure": current.get("pressure_mb", 1013.0),
                "season": season,
                "weather_condition": current.get("condition", {}).get("text", "Clear"),
                "source": "WeatherAPI"
            }
            
        except Exception as e:
            print(f"❌ Error parsing weather data: {e}")
            return self._get_default_weather(location)
    
    async def _get_fallback_weather(self, location: str) -> Dict:
        """Generate realistic fallback weather data when API is unavailable"""
        import random
        
        # Seasonal temperature ranges for South Africa
        current_month = datetime.now().month
        season = self._get_current_season(current_month)
        
        seasonal_ranges = {
            "Summer": {"temp": (20, 35), "humidity": (40, 70)},
            "Winter": {"temp": (5, 20), "humidity": (30, 60)},
            "Spring": {"temp": (15, 28), "humidity": (45, 75)},
            "Autumn": {"temp": (12, 25), "humidity": (40, 70)}
        }
        
        ranges = seasonal_ranges.get(season, seasonal_ranges["Spring"])
        
        return {
            "location": f"{location.title()}, SA",
            "temperature": random.uniform(*ranges["temp"]),
            "humidity": random.uniform(*ranges["humidity"]),
            "wind_speed": random.uniform(5, 25),
            "pressure": random.uniform(1000, 1025),
            "season": season,
            "weather_condition": "Simulated",
            "source": "Fallback_Simulation"
        }
    
    async def _get_seasonal_weather_simulation(self, location: str, season: str, date: datetime) -> Dict:
        """Simulate seasonal weather patterns"""
        import random
        
        seasonal_patterns = {
            "Summer": {
                "temp_base": 28, "temp_var": 8,
                "humidity_base": 55, "humidity_var": 15,
                "wind_base": 12, "wind_var": 8
            },
            "Winter": {
                "temp_base": 15, "temp_var": 6,
                "humidity_base": 45, "humidity_var": 10,
                "wind_base": 8, "wind_var": 5
            },
            "Spring": {
                "temp_base": 22, "temp_var": 7,
                "humidity_base": 60, "humidity_var": 12,
                "wind_base": 10, "wind_var": 6
            },
            "Autumn": {
                "temp_base": 20, "temp_var": 6,
                "humidity_base": 55, "humidity_var": 10,
                "wind_base": 9, "wind_var": 5
            }
        }
        
        pattern = seasonal_patterns.get(season, seasonal_patterns["Spring"])
        
        return {
            "location": f"{location.title()}, SA",
            "temperature": pattern["temp_base"] + random.uniform(-pattern["temp_var"], pattern["temp_var"]),
            "humidity": max(20, min(90, pattern["humidity_base"] + random.uniform(-pattern["humidity_var"], pattern["humidity_var"]))),
            "wind_speed": max(0, pattern["wind_base"] + random.uniform(-pattern["wind_var"], pattern["wind_var"])),
            "pressure": random.uniform(1005, 1020),
            "season": season,
            "weather_condition": random.choice(["Clear", "Partly Cloudy", "Cloudy", "Light Rain"]),
            "source": "SAWS_Seasonal_Simulation",
            "date": date
        }
    
    def _get_current_season(self, month: int) -> str:
        """Determine season based on month (Southern Hemisphere)"""
        if month in [12, 1, 2]:
            return "Summer"
        elif month in [3, 4, 5]:
            return "Autumn"
        elif month in [6, 7, 8]:
            return "Winter"
        else:  # 9, 10, 11
            return "Spring"
    
    def _get_season_date_range(self, season: str) -> List[datetime]:
        """Get date range for a specific season"""
        current_year = datetime.now().year
        
        season_months = {
            "Summer": [12, 1, 2],
            "Autumn": [3, 4, 5],
            "Winter": [6, 7, 8],
            "Spring": [9, 10, 11]
        }
        
        months = season_months.get(season, [3, 4, 5])
        dates = []
        
        for month in months:
            # Adjust year for December (previous year)
            year = current_year - 1 if month == 12 else current_year
            
            # Sample dates from each month
            for day in [1, 15, 28]:  # Beginning, middle, end of month
                try:
                    dates.append(datetime(year, month, day))
                except ValueError:
                    continue  # Skip invalid dates
        
        return dates
    
    def _get_default_weather(self, location: str) -> Dict:
        """Default weather data as last resort"""
        return {
            "location": f"{location.title()}, SA",
            "temperature": 22.0,
            "humidity": 60.0,
            "wind_speed": 10.0,
            "pressure": 1013.0,
            "season": "Spring",
            "weather_condition": "Clear",
            "source": "Default"
        }
    
    async def store_weather_data(self, weather_data: Dict, db: Session) -> bool:
        """Store weather data in the database"""
        try:
            weather_record = WeatherData(
                location=weather_data["location"],
                temperature=weather_data["temperature"],
                humidity=weather_data["humidity"],
                wind_speed=weather_data["wind_speed"],
                pressure=weather_data.get("pressure"),
                season=weather_data["season"],
                weather_condition=weather_data["weather_condition"],
                source=weather_data["source"]
            )
            
            db.add(weather_record)
            db.commit()
            
            print(f"✅ Weather data stored: {weather_data['location']} - {weather_data['temperature']:.1f}°C")
            return True
            
        except Exception as e:
            print(f"❌ Error storing weather data: {e}")
            db.rollback()
            return False
    
    async def update_weather_data_periodically(self, location: str = "johannesburg", interval_minutes: int = 30):
        """Periodically update weather data from SAWS"""
        while True:
            try:
                # Get database session
                db = next(get_db())
                
                # Fetch current weather
                weather_data = await self.fetch_current_weather(location)
                
                if weather_data:
                    await self.store_weather_data(weather_data, db)
                
                db.close()
                
                # Wait for next update
                await asyncio.sleep(interval_minutes * 60)
                
            except Exception as e:
                print(f"❌ Error in periodic weather update: {e}")
                await asyncio.sleep(300)  # Wait 5 minutes on error

# Global SAWS API instance
saws_api = SAWSWeatherAPI()

# Utility functions for FastAPI endpoints
async def get_current_weather_for_location(location: str = "johannesburg") -> Dict:
    """Get current weather data for a specific location"""
    return await saws_api.fetch_current_weather(location)

async def get_seasonal_weather_data(location: str, season: str) -> List[Dict]:
    """Get seasonal weather data for greenhouse simulation"""
    return await saws_api.fetch_seasonal_data(location, season)