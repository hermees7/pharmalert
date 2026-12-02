"""Mots de passe, jetons de session, chiffrement des identifiants grossistes, filtrage des journaux."""

import base64
import hashlib
import logging
import os
import re
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import get_settings

_hasher = PasswordHasher()  # Argon2id, paramètres recommandés par la bibliothèque

SESSION_COOKIE = "pharmalerte_session"
JWT_ALGORITHM = "HS256"


# --- Mots de passe utilisateurs ----------------------------------------------------------

def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


# --- Jetons de session --------------------------------------------------------------------

def create_session_token(user_id: int) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(hours=settings.session_ttl_hours)}
    return jwt.encode(payload, settings.secret_key, algorithm=JWT_ALGORITHM)


def decode_session_token(token: str) -> int | None:
    try:
        payload = jwt.decode(token, get_settings().secret_key, algorithms=[JWT_ALGORITHM])
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


# --- Jetons à usage unique (réinitialisation du mot de passe) -------------------------------

def new_one_time_token() -> tuple[str, str]:
    """Renvoie (jeton à envoyer par email, empreinte SHA-256 à stocker)."""
    token = secrets.token_urlsafe(32)
    return token, hash_one_time_token(token)


def hash_one_time_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# --- Chiffrement des identifiants grossistes (AES-256-GCM) ---------------------------------

def _encryption_key() -> bytes:
    key = base64.urlsafe_b64decode(get_settings().credentials_encryption_key)
    if len(key) != 32:
        raise ValueError("CREDENTIALS_ENCRYPTION_KEY doit encoder 32 octets (AES-256).")
    return key


def encrypt_secret(plaintext: str) -> bytes:
    """Format stocké : nonce (12 octets) || texte chiffré + tag."""
    nonce = os.urandom(12)
    return nonce + AESGCM(_encryption_key()).encrypt(nonce, plaintext.encode(), b"pharmalerte-credentials")


def decrypt_secret(blob: bytes) -> str:
    nonce, ciphertext = blob[:12], blob[12:]
    return AESGCM(_encryption_key()).decrypt(nonce, ciphertext, b"pharmalerte-credentials").decode()


def generate_encryption_key() -> str:
    return base64.urlsafe_b64encode(os.urandom(32)).decode()


# --- Filtrage des journaux ---------------------------------------------------------------

_SECRET_PATTERNS = [
    # En-têtes entiers : tout le reste de la ligne est masqué.
    re.compile(r"(?i)((?:authorization|cookie|set-cookie)\s*[:=]\s*)[^\r\n]*"),
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]+"),
    re.compile(r'(?i)("?(?:password|passwd|mot_de_passe|pwd|secret|token)"?\s*[:=]\s*)("[^"]*"|\'[^\']*\'|[^\s,&;]+)'),
]


def redact(text: str) -> str:
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub(lambda m: m.group(1) + "***", text)
    return text


class RedactingFilter(logging.Filter):
    """Masque les mots de passe, jetons et cookies avant écriture dans les journaux."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        record.msg = redact(message)
        record.args = ()
        return True


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.addFilter(RedactingFilter())
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
