import config
import os
import jwt

from datetime import datetime, timedelta, timezone

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)

from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm

from pydantic import BaseModel, EmailStr

from pwdlib import PasswordHash

from azure.cosmos.exceptions import (
    CosmosResourceNotFoundError,
    CosmosResourceExistsError
)

from database import users


# ==========================================
# 1. CONFIGURATION
# ==========================================

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

ACCESS_TOKEN_EXPIRE_MINUTES = 30

if not JWT_SECRET_KEY:
    raise RuntimeError(
        "JWT_SECRET_KEY environment variable is not configured"
    )


# ==========================================
# 2. AUTHENTICATION INITIALIZATION
# ==========================================

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

password_hash = PasswordHash.recommended()

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/auth/login"
)


# ==========================================
# 3. PYDANTIC MODELS
# ==========================================

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


# ==========================================
# 4. PASSWORD HASHING
# ==========================================

def hash_password(password: str) -> str:

    return password_hash.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str
) -> bool:

    return password_hash.verify(
        plain_password,
        hashed_password
    )


# ==========================================
# 5. JWT TOKEN GENERATION
# ==========================================

def create_access_token(email: str) -> str:

    expiration = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": email,
        "exp": expiration
    }

    token = jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM
    )

    return token


# ==========================================
# 6. JWT TOKEN VALIDATION
# ==========================================

def verify_access_token(token: str) -> str:

    try:

        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            options={
                "require": ["sub", "exp"]
            }
        )

        email = payload.get("sub")

        if not isinstance(email, str) or not email:
            raise jwt.InvalidTokenError("Invalid subject")

        return email

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"}
        )


# ==========================================
# 7. USER REGISTRATION
# ==========================================

@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED
)
def register_user(data: RegisterRequest):

    email = str(data.email).strip().lower()

    if len(data.password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must contain at least 8 characters"
        )

    try:

        users.read_item(
            item=email,
            partition_key=email
        )

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already exists"
        )

    except CosmosResourceNotFoundError:
        pass

    user_document = {
        "id": email,
        "email": email,
        "password_hash": hash_password(data.password),
        "role": "UPLOADER",
        "is_active": True,
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    try:

        users.create_item(body=user_document)

    except CosmosResourceExistsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already exists"
        )

    return {
        "message": "User registered successfully",
        "email": email,
        "role": "UPLOADER"
    }


# ==========================================
# 8. USER LOGIN
# ==========================================

@router.post("/login")
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends()
):

    email = form_data.username.strip().lower()

    try:

        user = users.read_item(
            item=email,
            partition_key=email
        )

    except CosmosResourceNotFoundError:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    if not verify_password(
        form_data.password,
        user["password_hash"]
    ):

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    if not user.get("is_active", False):

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive"
        )

    access_token = create_access_token(email)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60
    }


# ==========================================
# 9. GET CURRENT AUTHENTICATED USER
# ==========================================

def get_current_user(
    token: str = Depends(oauth2_scheme)
):

    email = verify_access_token(token)

    try:

        user = users.read_item(
            item=email,
            partition_key=email
        )

    except CosmosResourceNotFoundError:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User no longer exists",
            headers={"WWW-Authenticate": "Bearer"}
        )

    if not user.get("is_active", False):

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive"
        )

    return user


# ==========================================
# 10. GET CURRENT USER PROFILE
# ==========================================

@router.get("/me")
def get_user_profile(
    current_user: dict = Depends(get_current_user)
):

    return {
        "email": current_user["email"],
        "role": current_user["role"],
        "is_active": current_user["is_active"]
    }
