"""API v1 authentication endpoints (register, login, current user profile)."""

from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user_model import UserModel
from app.schemas.auth_schema import TokenResponse, UserLogin, UserRegister, UserResponse
from app.services.auth_service import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
def register(payload: UserRegister, db: Session = Depends(get_db)) -> Any:
    return auth_service.register(db, payload)


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate and obtain a JWT access token",
)
def login(payload: UserLogin, db: Session = Depends(get_db)) -> dict[str, Any]:
    return auth_service.login(db, payload)


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get the currently authenticated user's profile",
)
def read_current_user(current_user: UserModel = Depends(get_current_user)) -> UserModel:
    return current_user
