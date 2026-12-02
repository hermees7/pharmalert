"""Configuration de l'application, lue depuis les variables d'environnement.

Aucune valeur secrète n'a de valeur par défaut utilisable en production :
`SECRET_KEY` et `CREDENTIALS_ENCRYPTION_KEY` doivent être fournis.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = Field(default="development", description="development | test | production")

    database_url: str = "postgresql+psycopg://pharmalerte:pharmalerte@localhost:5432/pharmalerte"
    redis_url: str = "redis://localhost:6379/0"

    # Signature des jetons de session (JWT). 32 octets aléatoires minimum.
    secret_key: str = Field(min_length=32)
    session_ttl_hours: int = 12

    # Clé AES-256 (32 octets encodés en base64 URL-safe) pour chiffrer les identifiants grossistes.
    credentials_encryption_key: str

    # URL publique du frontend, utilisée dans les liens des emails.
    public_app_url: str = "http://localhost:3000"

    # Emails (SMTP : Brevo, Mailjet, SendGrid... ou Mailpit en développement).
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = False
    email_from: str = "PharmAlerte <alertes@example.invalid>"

    # Surveillance
    default_check_interval_minutes: int = 120
    scheduler_tick_seconds: int = 300

    # Cookies de session : `secure` obligatoire en production (HTTPS).
    cookie_secure: bool = False

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
