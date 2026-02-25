# gateway/auth.py
from fastapi import HTTPException, Security, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from datetime import datetime, timedelta
from typing import Optional, Dict
import logging
from pydantic import BaseModel

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Security configuration
security = HTTPBearer()
SECRET_KEY = "your-secret-key-here-change-this-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Mock user database
fake_users_db = {
    "admin": {
        "username": "admin",
        "full_name": "Administrator",
        "email": "admin@example.com",
        "hashed_password": "admin123",
        "disabled": False,
        "role": "admin"
    },
    "john": {
        "username": "john",
        "full_name": "John Doe",
        "email": "john@example.com",
        "hashed_password": "password123",
        "disabled": False,
        "role": "user"
    },
    "jane": {
        "username": "jane",
        "full_name": "Jane Smith",
        "email": "jane@example.com",
        "hashed_password": "password123",
        "disabled": False,
        "role": "user"
    }
}

class TokenData(BaseModel):
    """Token data model"""
    username: Optional[str] = None
    role: Optional[str] = None

def create_access_token(data: Dict, expires_delta: Optional[timedelta] = None):
    """Create a new JWT token"""
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(credentials: HTTPAuthorizationCredentials = Security(security)):
    """Verify JWT token and return token data"""
    token = credentials.credentials
    
    try:
        # Decode and verify token
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        role = payload.get("role")
        
        if username is None:
            raise HTTPException(
                status_code=401, 
                detail="Invalid authentication credentials"
            )
        
        return TokenData(username=username, role=role)
        
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401, 
            detail="Token has expired"
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401, 
            detail="Invalid token"
        )

def authenticate_user(username: str, password: str):
    """Authenticate user against mock database"""
    user = fake_users_db.get(username)
    if not user:
        return None
    if user["hashed_password"] != password:
        return None
    return user

def get_current_user(token_data: TokenData = Depends(verify_token)):
    """Get current user from token"""
    user = fake_users_db.get(token_data.username)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

def require_role(required_role: str):
    """Dependency to require specific role"""
    def role_checker(token_data: TokenData = Depends(verify_token)):
        if token_data.role != required_role:
            raise HTTPException(
                status_code=403, 
                detail=f"Role '{required_role}' required"
            )
        return token_data
    return role_checker