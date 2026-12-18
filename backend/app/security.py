import os
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from passlib.context import CryptContext

SECRET_KEY = os.getenv("DHAMANI_SECRET_KEY", "DHAMANI-LOCAL-ONLY-CHANGE-BEFORE-DEPLOYMENT")
if os.getenv("DHAMANI_ENV", "development").lower() == "production" and (len(SECRET_KEY) < 48 or SECRET_KEY == "DHAMANI-LOCAL-ONLY-CHANGE-BEFORE-DEPLOYMENT"):
    raise RuntimeError("Production requires a unique DHAMANI_SECRET_KEY of at least 48 characters.")
ALGORITHM = "HS256"
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(password: str, hashed: str) -> bool:
    return pwd_context.verify(password, hashed)

def create_token(user_id: int):
    expires = datetime.now(timezone.utc) + timedelta(hours=12)
    return jwt.encode({"sub": str(user_id), "exp": expires}, SECRET_KEY, algorithm=ALGORITHM)

def token_user_id(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return int(payload["sub"])
    except (JWTError, KeyError, ValueError):
        return None
