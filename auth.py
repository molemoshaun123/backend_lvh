from datetime import datetime, timedelta
from typing import Optional
import bcrypt
import jwt
import hashlib
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import get_db, AdminAuth

# JWT Configuration
SECRET_KEY = "your-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Admin Private Key Configuration
ADMIN_SECRET_KEY = "10111"  # The secret key for admin authentication

# Security scheme
security = HTTPBearer()

class UserCreate(BaseModel):
    username: str
    email: str
    password: str
    full_name: str
    role: str = "farmer"

class UserLogin(BaseModel):
    username: str
    password: str

class AdminLogin(BaseModel):
    email: str
    private_key: str

class Token(BaseModel):
    access_token: str
    token_type: str
    user: dict

def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def hash_private_key(private_key: str) -> str:
    """Hash a private key using SHA-256"""
    return hashlib.sha256(private_key.encode('utf-8')).hexdigest()

def verify_private_key(plain_key: str, hashed_key: str) -> bool:
    """Verify a private key against its hash"""
    return hashlib.sha256(plain_key.encode('utf-8')).hexdigest() == hashed_key

def create_admin_account(email: str, db: Session):
    """Create or update admin account with the secret private key"""
    try:
        # Check if admin already exists
        admin = db.query(AdminAuth).filter(AdminAuth.admin_email == email).first()
        
        if admin:
            # Update existing admin
            admin.private_key_hash = hash_private_key(ADMIN_SECRET_KEY)
            admin.is_active = True
            admin.login_attempts = 0
            admin.locked_until = None
            admin.updated_at = datetime.utcnow()
        else:
            # Create new admin
            admin = AdminAuth(
                admin_email=email,
                private_key_hash=hash_private_key(ADMIN_SECRET_KEY),
                is_active=True
            )
            db.add(admin)
        
        db.commit()
        return admin
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create admin account: {str(e)}"
        )

def authenticate_admin(email: str, private_key: str, db: Session):
    """Authenticate admin using email and private key"""
    try:
        admin = db.query(AdminAuth).filter(AdminAuth.admin_email == email).first()
        
        if not admin:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid admin credentials"
            )
        
        if not admin.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Admin account is deactivated"
            )
        
        # Check if account is locked
        if admin.locked_until and admin.locked_until > datetime.utcnow():
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="Admin account is temporarily locked due to multiple failed attempts"
            )
        
        # Verify private key
        if not verify_private_key(private_key, admin.private_key_hash):
            # Increment login attempts
            admin.login_attempts += 1
            
            # Lock account after 5 failed attempts for 30 minutes
            if admin.login_attempts >= 5:
                admin.locked_until = datetime.utcnow() + timedelta(minutes=30)
            
            db.commit()
            
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid admin credentials"
            )
        
        # Reset login attempts on successful authentication
        admin.login_attempts = 0
        admin.locked_until = None
        admin.last_login = datetime.utcnow()
        db.commit()
        
        return admin
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Authentication failed: {str(e)}"
        )

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create a JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(token: str):
    """Verify and decode a JWT token"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return payload
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

# In-memory user storage (replace with database in production)
users_db = {}

def create_user(user_data: UserCreate) -> dict:
    """Create a new user"""
    if user_data.username in users_db:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )
    
    hashed_password = hash_password(user_data.password)
    user = {
        "id": len(users_db) + 1,
        "username": user_data.username,
        "email": user_data.email,
        "full_name": user_data.full_name,
        "role": user_data.role,
        "password_hash": hashed_password,
        "is_active": True,
        "created_at": datetime.now()
    }
    users_db[user_data.username] = user
    return {k: v for k, v in user.items() if k != "password_hash"}

def authenticate_user(username: str, password: str) -> Optional[dict]:
    """Authenticate a user"""
    user = users_db.get(username)
    if not user:
        return None
    if not verify_password(password, user["password_hash"]):
        return None
    return {k: v for k, v in user.items() if k != "password_hash"}

def get_user(username: str) -> Optional[dict]:
    """Get user by username"""
    user = users_db.get(username)
    if user:
        return {k: v for k, v in user.items() if k != "password_hash"}
    return None

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    """Get current user from JWT token"""
    token = credentials.credentials
    payload = verify_token(token)
    username = payload.get("sub")
    user = get_user(username)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user

def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """Require admin role"""
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user

# Create default admin user
def create_default_admin():
    """Create default admin user if it doesn't exist"""
    if "admin" not in users_db:
        admin_data = UserCreate(
            username="admin",
            email="admin@greenhouse.com",
            password="admin123",
            full_name="System Administrator",
            role="admin"
        )
        create_user(admin_data)
        print("Default admin user created: username='admin', password='admin123'")

# Initialize default admin
create_default_admin()