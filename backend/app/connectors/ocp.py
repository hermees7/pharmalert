"""Connecteur OCP Pharmalia (Phoenix OCP) — EN ATTENTE D'AUTORISATION.

Les conditions générales d'utilisation du portail OCP (version du 01/02/2024) interdisent
l'extraction de contenus « par tous moyens informatiques » et imposent des identifiants
strictement personnels. Ce connecteur ne sera donc implémenté qu'après un accord écrit
de Phoenix OCP précisant le canal autorisé :

1. API partenaire (voie à privilégier) ;
2. flux PharmaML ;
3. automatisation du portail par navigateur (Playwright), uniquement si autorisée par écrit,
   avec un compte dédié, la fréquence maximale convenue, et sans jamais contourner
   un CAPTCHA ou une authentification multifacteur.

Tant que `enabled` vaut False, la plateforme refuse de l'utiliser et l'interface l'indique.
"""

from app.connectors.base import (
    AvailabilityResult,
    ConnectorNotAuthorizedError,
    Credentials,
    WholesalerConnector,
)


class OcpConnector(WholesalerConnector):
    code = "ocp"
    name = "OCP Pharmalia"
    requires_credentials = True
    enabled = False
    min_interval_minutes = 120
    disabled_reason = "En attente de l'autorisation écrite de Phoenix OCP (API, PharmaML ou automatisation autorisée)."

    def check_availability(
        self, credentials: Credentials | None, cip13_list: list[str]
    ) -> list[AvailabilityResult]:
        raise ConnectorNotAuthorizedError(self.disabled_reason)
