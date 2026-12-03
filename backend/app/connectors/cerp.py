"""Connecteur CERP Rouen (groupe Astera, portail « Agora » agora.cerp.fr) — EN ATTENTE D'AUTORISATION.

Premier grossiste visé par PharmAlerte. État de l'analyse (décembre 2026) :

- Le portail pharmacien du groupe Astera est Agora (https://agora.cerp.fr, accès via
  pro.astera.coop). Ses conditions d'utilisation ne sont pas publiques (accès après connexion) ;
  les mentions légales d'astera.coop précisent que les droits d'accès sont « personnels,
  non exclusifs, non négociables et non transmissibles ».
- Aucune API publique n'est documentée par la CERP.
- La CERP accepte les commandes par PharmaML (canal utilisé par les logiciels d'officine
  comme Smart Rx). C'est la voie à privilégier : la réponse PharmaML indique, ligne par ligne,
  les quantités livrables et les manquants.

Ce connecteur ne sera implémenté qu'après un accord écrit de CERP Rouen / Astera précisant
le canal autorisé, dans cet ordre de préférence :

1. flux PharmaML (interrogation de disponibilité, sans passer de commande) ou API partenaire ;
2. automatisation du portail Agora par navigateur (Playwright), uniquement si autorisée par écrit,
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


class CerpRouenConnector(WholesalerConnector):
    code = "cerp_rouen"
    name = "CERP Rouen (Astera)"
    requires_credentials = True
    enabled = False
    min_interval_minutes = 120
    disabled_reason = (
        "En attente de l'autorisation écrite de CERP Rouen / Astera "
        "(flux PharmaML, API ou automatisation du portail Agora autorisée)."
    )

    def check_availability(
        self, credentials: Credentials | None, cip13_list: list[str]
    ) -> list[AvailabilityResult]:
        raise ConnectorNotAuthorizedError(self.disabled_reason)
