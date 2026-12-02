"""Interface commune des connecteurs grossistes.

Chaque grossiste dispose de son propre connecteur, indépendant du reste de la plateforme.
Règles impératives pour tout connecteur :

- n'utiliser que des canaux autorisés par le grossiste (API officielle, PharmaML,
  ou automatisation explicitement autorisée par écrit) ;
- ne jamais contourner un CAPTCHA, une authentification multifacteur ou une limite de débit :
  lever `MfaRequiredError` / `ConnectorAuthError` et s'arrêter ;
- ne jamais journaliser d'identifiant ou de mot de passe ;
- en cas de doute sur la réponse, renvoyer `Availability.A_CONFIRMER`, jamais « disponible ».
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.statuses import Availability


@dataclass(frozen=True)
class Credentials:
    username: str
    password: str = field(repr=False)  # jamais affiché dans un repr ou un log


@dataclass(frozen=True)
class AvailabilityResult:
    cip13: str
    status: Availability
    raw_label: str | None = None  # libellé exact affiché par le grossiste
    quantity: int | None = None
    order_url: str | None = None
    is_demo: bool = False


class ConnectorError(Exception):
    """Erreur générique d'un connecteur."""


class ConnectorTemporaryError(ConnectorError):
    """Indisponibilité passagère (timeout, maintenance) : une nouvelle tentative est permise."""


class ConnectorAuthError(ConnectorError):
    """Identifiants refusés : pas de nouvelle tentative automatique."""


class MfaRequiredError(ConnectorAuthError):
    """Le grossiste demande une authentification multifacteur ou un CAPTCHA : on s'arrête."""


class ConnectorNotAuthorizedError(ConnectorError):
    """Le canal d'accès n'est pas (encore) autorisé par le grossiste."""


class WholesalerConnector(ABC):
    code: str               # identifiant technique, ex. "ocp"
    name: str               # nom affiché, ex. "OCP Pharmalia"
    requires_credentials: bool = True
    is_demo: bool = False
    # Le connecteur est-il autorisé à être utilisé en production ?
    enabled: bool = False
    # Intervalle minimal entre deux vérifications, fixé selon l'accord avec le grossiste.
    min_interval_minutes: int = 120
    # Nombre maximal de produits interrogés par session.
    max_batch_size: int = 50
    disabled_reason: str | None = None

    @abstractmethod
    def check_availability(
        self, credentials: Credentials | None, cip13_list: list[str]
    ) -> list[AvailabilityResult]:
        """Interroge le grossiste pour une liste de CIP13 et renvoie un résultat par code."""

    def test_connection(self, credentials: Credentials | None) -> None:
        """Vérifie les identifiants. Lève ConnectorAuthError s'ils sont refusés."""
        self.check_availability(credentials, [])

    def info(self) -> dict:
        return {
            "code": self.code,
            "name": self.name,
            "requires_credentials": self.requires_credentials,
            "is_demo": self.is_demo,
            "enabled": self.enabled,
            "min_interval_minutes": self.min_interval_minutes,
            "disabled_reason": self.disabled_reason,
        }
