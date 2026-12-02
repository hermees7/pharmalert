import logging
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import select

from app.config import get_settings
from app.deps import DB, CurrentUser
from app.models import PasswordResetToken, Pharmacy, User, utcnow
from app.schemas import (
    ChangePasswordIn,
    ForgotPasswordIn,
    LoginIn,
    ProfileUpdateIn,
    RegisterIn,
    ResetPasswordIn,
    UserOut,
)
from app.security import (
    SESSION_COOKIE,
    create_session_token,
    hash_one_time_token,
    hash_password,
    new_one_time_token,
    verify_password,
)
from app.services.email import send_email

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["comptes"])

# Limitation simple des tentatives de connexion (par IP et par email), en mémoire.
# En production multi-instances, déplacer ce compteur dans Redis.
_attempts: dict[str, deque[float]] = defaultdict(deque)
MAX_ATTEMPTS, WINDOW_SECONDS = 10, 15 * 60


def _throttle(key: str) -> None:
    now = time.monotonic()
    bucket = _attempts[key]
    while bucket and now - bucket[0] > WINDOW_SECONDS:
        bucket.popleft()
    if len(bucket) >= MAX_ATTEMPTS:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Trop de tentatives. Réessayez dans quelques minutes.")
    bucket.append(now)


def user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        notification_email=user.notification_email,
        pharmacy_name=user.pharmacy.name,
    )


def _set_session(response: Response, user: User) -> None:
    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(user.id),
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: RegisterIn, db: DB, response: Response) -> UserOut:
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Un compte existe déjà avec cet email.")
    pharmacy = Pharmacy(name=data.pharmacy_name.strip())
    db.add(pharmacy)
    db.flush()
    user = User(
        pharmacy_id=pharmacy.id,
        email=email,
        password_hash=hash_password(data.password),
        full_name=data.full_name.strip(),
        notification_email=(data.notification_email or email).lower(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    _set_session(response, user)
    return user_out(user)


@router.post("/login", response_model=UserOut)
def login(data: LoginIn, db: DB, request: Request, response: Response) -> UserOut:
    email = data.email.lower()
    _throttle(f"ip:{request.client.host if request.client else '?'}")
    _throttle(f"email:{email}")
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email ou mot de passe incorrect.")
    _set_session(response, user)
    return user_out(user)


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return user_out(user)


@router.patch("/me", response_model=UserOut)
def update_profile(data: ProfileUpdateIn, user: CurrentUser, db: DB) -> UserOut:
    if data.full_name is not None:
        user.full_name = data.full_name.strip()
    if data.notification_email is not None:
        user.notification_email = data.notification_email.lower()
    if data.pharmacy_name is not None:
        user.pharmacy.name = data.pharmacy_name.strip()
    db.commit()
    return user_out(user)


@router.post("/change-password", status_code=204)
def change_password(data: ChangePasswordIn, user: CurrentUser, db: DB) -> None:
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mot de passe actuel incorrect.")
    user.password_hash = hash_password(data.new_password)
    db.commit()


@router.post("/forgot-password", status_code=202)
def forgot_password(data: ForgotPasswordIn, db: DB, request: Request) -> dict:
    """Répond toujours de la même façon, que le compte existe ou non."""
    _throttle(f"reset:{request.client.host if request.client else '?'}")
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if user is not None:
        token, token_hash = new_one_time_token()
        db.add(PasswordResetToken(user_id=user.id, token_hash=token_hash,
                                  expires_at=utcnow() + timedelta(hours=1)))
        db.commit()
        link = f"{get_settings().public_app_url}/reinitialiser?token={token}"
        try:
            send_email(
                user.email,
                "Réinitialisation de votre mot de passe PharmAlerte",
                "Pour choisir un nouveau mot de passe, ouvrez ce lien (valable 1 heure) :\n"
                f"{link}\n\nSi vous n'êtes pas à l'origine de cette demande, ignorez cet email.",
            )
        except Exception as exc:
            log.warning("Échec d'envoi de l'email de réinitialisation : %s", type(exc).__name__)
    return {"message": "Si un compte existe pour cet email, un lien de réinitialisation a été envoyé."}


@router.post("/reset-password", status_code=204)
def reset_password(data: ResetPasswordIn, db: DB) -> None:
    record = db.scalar(select(PasswordResetToken).where(
        PasswordResetToken.token_hash == hash_one_time_token(data.token)))
    now = datetime.now(UTC)
    if record is None or record.used_at is not None or record.expires_at < now:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Lien invalide ou expiré.")
    user = db.get(User, record.user_id)
    assert user is not None
    user.password_hash = hash_password(data.password)
    record.used_at = now
    db.commit()
