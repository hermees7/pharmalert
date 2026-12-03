"""Registre des connecteurs grossistes.

Pour ajouter un grossiste (Alliance Healthcare, autres CERP...), créer une classe qui hérite de
`WholesalerConnector` dans ce dossier et l'ajouter à `_CONNECTORS`.
"""

from app.connectors.base import WholesalerConnector
from app.connectors.cerp import CerpRouenConnector
from app.connectors.demo import DemoConnector
from app.connectors.ocp import OcpConnector

_CONNECTORS: dict[str, WholesalerConnector] = {c.code: c for c in (CerpRouenConnector(), OcpConnector(), DemoConnector())}


def get_connector(code: str) -> WholesalerConnector | None:
    return _CONNECTORS.get(code)


def all_connectors() -> list[WholesalerConnector]:
    return list(_CONNECTORS.values())


def register(connector: WholesalerConnector) -> None:
    """Utilisé par les tests pour injecter un connecteur."""
    _CONNECTORS[connector.code] = connector
