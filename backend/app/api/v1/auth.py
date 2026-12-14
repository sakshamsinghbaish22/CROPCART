from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.deps import get_current_user
from app.core.security import (
    REFRESH_COOKIE_NAME,
    clear_auth_cookies,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_client_ip,
    hash_password,
    normalize_indian_phone,
    rate_limiter,
    set_auth_cookies,
    verify_password,
)
from app.core.config import get_settings
from app.db.session import get_db
from app.models.commerce import Cart, Order
from app.models.user import BusinessProfile, BuyerProfile, FarmerProfile, User
from app.schemas.auth import (
    AccountSettingsUpdate,
    AuthResponse,
    LoginRequest,
    PasswordChangeRequest,
    RegisterRequest,
    UserSummary,
)
from app.services.notifications import NotificationService

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


def _onboarding_and_verification(db: Session, user: User) -> tuple[bool, Optional[str]]:
    if user.role == "farmer":
        fp = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == user.id))
        if not fp:
            return False, "not_submitted"
        return fp.onboarding_completed, fp.verification_status
    if user.role == "buyer":
        bp = db.scalar(select(BuyerProfile).where(BuyerProfile.user_id == user.id))
        return (bp.onboarding_completed if bp else False), None
    return True, None


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    rate_limiter.check(get_client_ip(request), "auth_register", settings.RATE_LIMIT_AUTH_PER_MINUTE)

    existing_phone = db.scalar(select(User).where(User.phone == payload.phone))
    if existing_phone:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Mobile number is already registered.")

    if payload.email:
        existing_email = db.scalar(select(User).where(User.email == str(payload.email).lower()))
        if existing_email:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email address is already registered.")

    buyer_type = payload.buyer_type if payload.role == "buyer" else None
    user = User(
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        email=str(payload.email).lower() if payload.email else None,
        password_hash=hash_password(payload.password),
        role=payload.role,
        buyer_type=buyer_type,
        preferred_language="en",
        is_active=True,
    )
    db.add(user)
    db.flush()

    if user.role == "farmer":
        db.add(
            FarmerProfile(
                user_id=user.id,
                pincode=payload.pincode or "",
                verification_status="not_submitted",
                onboarding_completed=False,
            )
        )
    elif user.role == "buyer":
        db.add(
            BuyerProfile(
                user_id=user.id,
                pincode=payload.pincode or "",
                onboarding_completed=False,
            )
        )
        db.add(Cart(user_id=user.id))
        if buyer_type == "business":
            db.add(
                BusinessProfile(
                    user_id=user.id,
                    business_name=payload.business_name or f"{user.full_name} Enterprises",
                    business_type=payload.business_type or "restaurant",
                    contact_person=user.full_name,
                    business_phone=user.phone,
                    business_email=user.email,
                    pincode=payload.pincode or "",
                )
            )

    NotificationService.ensure_preferences(db, user.id)
    NotificationService.notify(
        db,
        user_id=user.id,
        notif_type="registration",
        title="Welcome to CropCart!",
        message=(
            "Complete your farm onboarding and verification to list produce on CropCart."
            if user.role == "farmer"
            else "Welcome! Browse fresh produce directly from verified Indian farmers."
        ),
        link_url="/farmer/onboarding" if user.role == "farmer" else "/buyer/onboarding",
    )
    record_audit_log(
        db,
        actor=user,
        action="user_registered",
        entity_type="user",
        entity_id=user.id,
        details={"role": user.role, "buyer_type": buyer_type},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)

    access_token = create_access_token(user.id, user.role)
    refresh_token = create_refresh_token(user.id, user.role)
    csrf_token = set_auth_cookies(response, access_token, refresh_token)
    onboarded, ver_status = _onboarding_and_verification(db, user)

    return AuthResponse(
        user=UserSummary.model_validate(user),
        access_token=access_token,
        csrf_token=csrf_token,
        onboarding_completed=onboarded,
        verification_status=ver_status,
    )


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    rate_limiter.check(ip, "auth_login", settings.RATE_LIMIT_AUTH_PER_MINUTE)

    ident = payload.identifier.strip()
    normalized_phone = None
    try:
        normalized_phone = normalize_indian_phone(ident)
    except ValueError:
        pass

    conditions = [User.email == ident.lower()]
    if normalized_phone:
        conditions.append(User.phone == normalized_phone)
    else:
        conditions.append(User.phone == ident)

    user = db.scalar(select(User).where(or_(*conditions)))
    if not user or user.deleted_at is not None or not verify_password(payload.password, user.password_hash):
        record_audit_log(
            db,
            actor=None,
            action="login_failed",
            entity_type="user",
            details={"identifier": ident[:40]},
            ip_address=ip,
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated.")
    if user.is_suspended:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account suspended: {user.suspension_reason or 'Contact CropCart support.'}",
        )

    access_token = create_access_token(user.id, user.role)
    refresh_token = create_refresh_token(user.id, user.role)
    csrf_token = set_auth_cookies(response, access_token, refresh_token)
    onboarded, ver_status = _onboarding_and_verification(db, user)

    record_audit_log(
        db,
        actor=user,
        action="login_success",
        entity_type="user",
        entity_id=user.id,
        ip_address=ip,
    )
    db.commit()

    return AuthResponse(
        user=UserSummary.model_validate(user),
        access_token=access_token,
        csrf_token=csrf_token,
        onboarding_completed=onboarded,
        verification_status=ver_status,
    )


@router.post("/refresh", response_model=AuthResponse)
def refresh_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    refresh_token = request.cookies.get(REFRESH_COOKIE_NAME)
    if not refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token missing.")

    payload = decode_token(refresh_token, expected_type="refresh")
    user = db.get(User, int(payload["sub"]))
    if not user or user.deleted_at is not None or not user.is_active or user.is_suspended:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid user session.")

    new_access = create_access_token(user.id, user.role)
    new_refresh = create_refresh_token(user.id, user.role)
    csrf_token = set_auth_cookies(response, new_access, new_refresh)
    onboarded, ver_status = _onboarding_and_verification(db, user)

    return AuthResponse(
        user=UserSummary.model_validate(user),
        access_token=new_access,
        csrf_token=csrf_token,
        onboarding_completed=onboarded,
        verification_status=ver_status,
    )


@router.post("/logout")
def logout(response: Response):
    clear_auth_cookies(response)
    return {"message": "Logged out successfully."}


@router.get("/me")
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    onboarded, ver_status = _onboarding_and_verification(db, current_user)
    return {
        "user": UserSummary.model_validate(current_user),
        "onboarding_completed": onboarded,
        "verification_status": ver_status,
    }


@router.patch("/me", response_model=UserSummary)
def update_me(
    payload: AccountSettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.email is not None:
        email_lower = str(payload.email).lower()
        conflict = db.scalar(select(User).where(User.email == email_lower, User.id != current_user.id))
        if conflict:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already in use.")
        current_user.email = email_lower
    if payload.preferred_language is not None:
        current_user.preferred_language = payload.preferred_language

    db.commit()
    db.refresh(current_user)
    return UserSummary.model_validate(current_user)


@router.post("/change-password")
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    current_user.password_hash = hash_password(payload.new_password)
    record_audit_log(
        db,
        actor=current_user,
        action="password_changed",
        entity_type="user",
        entity_id=current_user.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Password updated successfully."}


@router.delete("/me")
def delete_my_account(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "admin":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Admin accounts cannot be self-deleted.")

    active_orders = db.scalars(
        select(Order).where(
            Order.buyer_id == current_user.id,
            Order.order_status.in_(["pending_acceptance", "accepted", "processing", "ready_for_pickup", "out_for_delivery"]),
        )
    ).all()
    if active_orders:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete account while active orders are in progress.",
        )

    current_user.is_active = False
    current_user.deleted_at = datetime.now(timezone.utc)
    current_user.full_name = f"Deleted User #{current_user.id}"
    current_user.email = None
    current_user.phone = f"deleted_{current_user.id}"

    record_audit_log(
        db,
        actor=current_user,
        action="account_deleted",
        entity_type="user",
        entity_id=current_user.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    clear_auth_cookies(response)
    return {"message": "Account deactivated and personal data anonymized."}
