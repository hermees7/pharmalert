"""Modèle de données.

Règle d'isolation : toute donnée propre à une pharmacie porte `pharmacy_id`,
et toutes les requêtes de l'API filtrent sur la pharmacie de l'utilisateur connecté.
"""

from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Pharmacy(Base):
    __tablename__ = "pharmacies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    pharmacy_id: Mapped[int] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(200), default="")
    notification_email: Mapped[str] = mapped_column(String(320))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    pharmacy: Mapped[Pharmacy] = relationship()


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)  # SHA-256 du jeton, jamais le jeton
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Medication(Base):
    """Une présentation (boîte) issue de la Base de données publique des médicaments (BDPM)."""

    __tablename__ = "medications"

    id: Mapped[int] = mapped_column(primary_key=True)
    cip13: Mapped[str] = mapped_column(String(13), unique=True, index=True)
    cip7: Mapped[str | None] = mapped_column(String(7), index=True)
    cis: Mapped[str] = mapped_column(String(8), index=True)
    name: Mapped[str] = mapped_column(String(500))           # dénomination de la spécialité
    presentation: Mapped[str] = mapped_column(Text, default="")  # conditionnement
    dci: Mapped[str] = mapped_column(Text, default="")
    dosage: Mapped[str] = mapped_column(Text, default="")
    form: Mapped[str] = mapped_column(String(300), default="")
    laboratory: Mapped[str] = mapped_column(Text, default="")
    marketing_status: Mapped[str] = mapped_column(String(200), default="")
    is_marketed: Mapped[bool] = mapped_column(Boolean, default=True)
    # Signal national ANSM (fichier CIS_CIP_Dispo_Spec) : rupture, tension, arrêt...
    ansm_status: Mapped[str | None] = mapped_column(String(200))
    search_text: Mapped[str] = mapped_column(Text, default="")  # nom + DCI normalisés pour la recherche
    source: Mapped[str] = mapped_column(String(20), default="bdpm")  # bdpm | manuel (non vérifié)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class WholesalerAccount(Base):
    """Identifiants d'une pharmacie chez un grossiste. Les secrets sont chiffrés (AES-256-GCM)."""

    __tablename__ = "wholesaler_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    pharmacy_id: Mapped[int] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), index=True)
    wholesaler_code: Mapped[str] = mapped_column(String(40))
    label: Mapped[str] = mapped_column(String(200), default="")
    username_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    password_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Watch(Base):
    """Surveillance d'un médicament chez un grossiste, pour une pharmacie."""

    __tablename__ = "watches"
    __table_args__ = (UniqueConstraint("pharmacy_id", "medication_id", "wholesaler_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    pharmacy_id: Mapped[int] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), index=True)
    medication_id: Mapped[int] = mapped_column(ForeignKey("medications.id"), index=True)
    wholesaler_code: Mapped[str] = mapped_column(String(40))
    wholesaler_account_id: Mapped[int | None] = mapped_column(
        ForeignKey("wholesaler_accounts.id", ondelete="SET NULL")
    )
    notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    # 0 = vérification manuelle uniquement
    check_interval_minutes: Mapped[int] = mapped_column(Integer, default=120)

    current_status: Mapped[str | None] = mapped_column(String(30))
    current_status_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Dernier statut fiable (hors « à confirmer »), base de la règle d'alerte.
    last_definite_status: Mapped[str | None] = mapped_column(String(30))
    previous_status: Mapped[str | None] = mapped_column(String(30))
    last_quantity: Mapped[int | None] = mapped_column(Integer)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    last_back_in_stock_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    order_url: Mapped[str | None] = mapped_column(Text)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    medication: Mapped[Medication] = relationship()


class AvailabilityCheck(Base):
    """Historique : une ligne par vérification."""

    __tablename__ = "availability_checks"
    __table_args__ = (Index("ix_checks_watch_time", "watch_id", "checked_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    watch_id: Mapped[int] = mapped_column(ForeignKey("watches.id", ondelete="CASCADE"))
    pharmacy_id: Mapped[int] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), index=True)
    wholesaler_code: Mapped[str] = mapped_column(String(40))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    status: Mapped[str] = mapped_column(String(30))
    quantity: Mapped[int | None] = mapped_column(Integer)
    raw_label: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    status_changed: Mapped[bool] = mapped_column(Boolean, default=False)
    back_in_stock: Mapped[bool] = mapped_column(Boolean, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    watch_id: Mapped[int] = mapped_column(ForeignKey("watches.id", ondelete="CASCADE"), index=True)
    pharmacy_id: Mapped[int] = mapped_column(ForeignKey("pharmacies.id", ondelete="CASCADE"), index=True)
    channel: Mapped[str] = mapped_column(String(20), default="email")
    recipient: Mapped[str] = mapped_column(String(320))
    subject: Mapped[str] = mapped_column(String(500))
    previous_status: Mapped[str] = mapped_column(String(30))
    new_status: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
