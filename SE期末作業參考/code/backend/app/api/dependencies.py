from typing import Optional, Union
from datetime import datetime, timedelta
from jose import jwt, JWTError
from app.core.security import ALGORITHM, SECRET_KEY
from app.crud.crud_admin import get_admin_by_id as get_admin
from app.crud.crud_doctor import get_doctor
from app.crud.crud_user import get_patient
from app.db.session import get_db # Import the get_db from app.db.session
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
import logging
import uuid

logger = logging.getLogger(__name__)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")


# Removed the local get_db definition here as it was causing issues with test overrides.
# Now, Depends(get_db) will correctly reference the one from app.db.session,
# which can be overridden by conftest.py.


async def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        user_role: str = payload.get("role")
        if user_id is None or user_role is None:
            logger.warning("Token payload missing user_id or role.")
            raise credentials_exception
    except JWTError:
        logger.warning("Could not validate credentials - JWTError")
        raise credentials_exception

    user = None
    user_obj = None
    if user_role == "patient":
        user_obj = get_patient(db, patient_id=user_id)  # Use get_patient from crud_user
    elif user_role == "doctor":
        user_obj = get_doctor(db, doctor_id=user_id)  # Use get_doctor from crud_doctor
    elif user_role == "admin":
        user_obj = get_admin(db, admin_id=user_id)  # Use get_admin from crud_admin

    if user_obj is None:
        logger.warning(f"User with ID {user_id} and role {user_role} not found.")
        raise credentials_exception
    return {"user_id": user_id, "role": user_role, "user_obj": user_obj}


async def get_current_patient(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "patient":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
    return {"patient_id": current_user["user_id"], "patient_obj": current_user["user_obj"]}


async def get_current_doctor(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "doctor":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
    return {"doctor_id": current_user["user_id"], "doctor_obj": current_user["user_obj"]}

async def get_current_active_doctor(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "doctor":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
    return current_user["user_obj"] # This returns the Doctor ORM object


async def get_current_admin(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
    return {"admin_id": current_user["user_id"], "admin_obj": current_user["user_obj"]}

async def get_current_active_admin(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
    return current_user["user_obj"] # This returns the Admin ORM object

async def get_current_doctor_or_admin(current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ["doctor", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions. Only doctors or admins can access this resource."
        )
    return current_user