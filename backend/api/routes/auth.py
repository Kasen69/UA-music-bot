from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status

from api.dependencies import (
    extract_bearer_token,
    get_auth_service,
    get_current_user,
    get_log_storage,
    require_admin,
)
from api.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    UserCreateRequest,
    UserUpdateRequest,
)
from shared.auth_service import AuthService
from shared.logs import LogStorage
from shared.models import LogCategory, LogLevel, UserPublic

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(
    payload: LoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> LoginResponse:
    """Authenticate a team member and issue a Bearer session token."""
    result = auth_service.authenticate(payload.login, payload.password)
    if not result:
        log_storage.add(
            action="auth.login_failed",
            message=f'Невдала спроба входу для логіна "{payload.login.strip()}"',
            user=payload.login.strip() or "Unknown",
            level=LogLevel.WARNING,
            category=LogCategory.AUTH,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Невірний логін або пароль",
        )

    user, token = result
    log_storage.add(
        action="auth.login",
        message=f"Увійшов у систему ({user.login})",
        user=user.username,
        user_id=user.id,
        level=LogLevel.SUCCESS,
        category=LogCategory.AUTH,
    )
    return LoginResponse(access_token=token, user=user)


@router.post("/logout", response_model=MessageResponse)
async def logout(
    raw_token: Optional[str] = Depends(extract_bearer_token),
    current_user: UserPublic = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> MessageResponse:
    """Revoke the active session token."""
    if raw_token:
        auth_service.revoke_token(raw_token)
    log_storage.add(
        action="auth.logout",
        message=f"Вийшов із системи ({current_user.login})",
        user=current_user.username,
        user_id=current_user.id,
        level=LogLevel.INFO,
        category=LogCategory.AUTH,
    )
    return MessageResponse(message="Logged out")


@router.get("/me", response_model=UserPublic)
async def get_me(
    current_user: UserPublic = Depends(get_current_user),
) -> UserPublic:
    """Return the currently authenticated team member."""
    return current_user


@router.post("/change-password", response_model=MessageResponse)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: UserPublic = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> MessageResponse:
    """Change the currently authenticated user's password."""
    try:
        auth_service.change_own_password(
            user_id=current_user.id,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    log_storage.add(
        action="auth.password_changed",
        message="Змінено власний пароль",
        user=current_user.username,
        user_id=current_user.id,
        level=LogLevel.INFO,
        category=LogCategory.AUTH,
    )
    return MessageResponse(message="Password updated")


@router.get("/users", response_model=List[UserPublic])
async def list_team_users(
    _admin: UserPublic = Depends(require_admin),
    auth_service: AuthService = Depends(get_auth_service),
) -> List[UserPublic]:
    """List all team accounts (admin only)."""
    return auth_service.list_users()


@router.post("/users", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
async def create_team_user(
    payload: UserCreateRequest,
    admin: UserPublic = Depends(require_admin),
    auth_service: AuthService = Depends(get_auth_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> UserPublic:
    """Create a new team member account (admin only)."""
    try:
        created = auth_service.create_user(
            login=payload.login,
            password=payload.password,
            username=payload.username,
            role=payload.role,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    log_storage.add(
        action="auth.user_created",
        message=f'Додано учасника команди {created.username} (login: {created.login}, роль: {created.role.value})',
        user=admin.username,
        user_id=admin.id,
        level=LogLevel.SUCCESS,
        category=LogCategory.AUTH,
        details={"new_user_id": created.id, "login": created.login, "role": created.role.value},
    )
    return created


@router.patch("/users/{user_id}", response_model=UserPublic)
async def update_team_user(
    user_id: int,
    payload: UserUpdateRequest,
    admin: UserPublic = Depends(require_admin),
    auth_service: AuthService = Depends(get_auth_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> UserPublic:
    """Update a team member's username, role, active state, or reset password (admin only)."""
    if user_id == admin.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account.",
        )

    try:
        updated = auth_service.update_user(
            user_id=user_id,
            username=payload.username,
            role=payload.role,
            is_active=payload.is_active,
            new_password=payload.new_password,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    log_storage.add(
        action="auth.user_updated",
        message=f"Оновлено акаунт {updated.username} (login: {updated.login})",
        user=admin.username,
        user_id=admin.id,
        level=LogLevel.INFO,
        category=LogCategory.AUTH,
        details={"target_user_id": updated.id, "role": updated.role.value, "is_active": updated.is_active},
    )
    return updated


@router.delete("/users/{user_id}", response_model=MessageResponse)
async def delete_team_user(
    user_id: int,
    admin: UserPublic = Depends(require_admin),
    auth_service: AuthService = Depends(get_auth_service),
    log_storage: LogStorage = Depends(get_log_storage),
) -> MessageResponse:
    """Remove a team member account (admin only)."""
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own account.",
        )

    target = auth_service.get_user_by_id(user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    auth_service.delete_user(user_id)
    log_storage.add(
        action="auth.user_deleted",
        message=f"Видалено учасника команди {target.username} (login: {target.login})",
        user=admin.username,
        user_id=admin.id,
        level=LogLevel.WARNING,
        category=LogCategory.AUTH,
        details={"deleted_user_id": user_id, "login": target.login},
    )
    return MessageResponse(message="User deleted", id=str(user_id))
