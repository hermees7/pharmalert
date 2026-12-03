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

Fonctionnement observé sur Agora (captures du 03/12/2026) :

- la recherche se fait par la barre du haut (nom ou code) ; chaque résultat affiche le CIP13,
  le libellé, le partenaire (CERP, Centrale des pharmaciens, Offi'boutique…), le prix net,
  le délai (« 24H00 ») et une colonne « Dispo » ;
- la colonne « Dispo » affiche d'abord un « ? » : il faut cliquer dessus pour obtenir le statut,
  qui devient « Disponible » (coche verte) ou « Indisponible » (croix rouge) ;
- le statut est donc chargé à la demande, très probablement par un appel réseau déclenché
  par ce clic. Le client Agora devra cibler cet appel plutôt que lire la page.

Le connecteur est découpé en deux :
- `AgoraClient` : la partie qui parle au portail (connexion, recherche, clic « ? »). Elle n'est
  pas encore écrite : il faut d'abord relever l'appel réseau exact et obtenir l'accord écrit ;
- `CerpRouenConnector` : la logique (choisir la bonne ligne, traduire le libellé), testée
  avec un faux client.

Tant que `enabled` vaut False, la plateforme refuse de l'utiliser et l'interface l'indique.
"""

import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from app.connectors.base import (
    AvailabilityResult,
    ConnectorNotAuthorizedError,
    Credentials,
    WholesalerConnector,
)
from app.statuses import Availability

AGORA_URL = "https://agora.cerp.fr"
CERP_PARTNER = "CERP"


@dataclass(frozen=True)
class AgoraRow:
    """Une ligne de résultat de recherche Agora."""

    cip13: str
    label: str
    partner: str          # « CERP », « CENTRALE DES PHARMACIENS », « Offi'boutique »…
    row_id: str           # identifiant interne utilisé par le clic sur « ? »


class AgoraClient(Protocol):
    """Accès au portail Agora. Doit lever ConnectorAuthError / MfaRequiredError /
    ConnectorTemporaryError (voir base.py) et ne jamais journaliser les identifiants."""

    def search(self, cip13: str) -> list[AgoraRow]: ...

    def availability_label(self, row: AgoraRow) -> str:
        """Équivalent du clic sur « ? » : renvoie le libellé affiché (« Disponible »…)."""
        ...


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(text.lower().split())


def parse_dispo_label(label: str | None) -> Availability:
    """Traduit le libellé de la colonne « Dispo » d'Agora en statut PharmAlerte.

    En cas de doute (« ? » non résolu, libellé inconnu), on renvoie « à confirmer »,
    jamais « disponible ».
    """
    text = _normalize(label or "")
    if text == "indisponible":
        return Availability.RUPTURE
    if text == "disponible":
        return Availability.DISPONIBLE
    return Availability.A_CONFIRMER


class CerpRouenConnector(WholesalerConnector):
    code = "cerp_rouen"
    name = "CERP Rouen (Astera)"
    requires_credentials = True
    enabled = False
    min_interval_minutes = 120
    max_batch_size = 50
    disabled_reason = (
        "En attente de l'autorisation écrite de CERP Rouen / Astera "
        "(flux PharmaML, API ou automatisation du portail Agora autorisée)."
    )

    def __init__(self, client_factory: Callable[[Credentials], AgoraClient] | None = None):
        # Le vrai client Agora sera branché ici une fois l'accord obtenu.
        self.client_factory = client_factory

    def check_availability(
        self, credentials: Credentials | None, cip13_list: list[str]
    ) -> list[AvailabilityResult]:
        if not self.enabled or self.client_factory is None:
            raise ConnectorNotAuthorizedError(self.disabled_reason)
        if credentials is None:
            raise ConnectorNotAuthorizedError("Identifiants Agora manquants.")
        client = self.client_factory(credentials)
        return [self._check_one(client, cip13) for cip13 in cip13_list]

    def _check_one(self, client: AgoraClient, cip13: str) -> AvailabilityResult:
        rows = [r for r in client.search(cip13)
                if r.cip13 == cip13 and _normalize(r.partner) == _normalize(CERP_PARTNER)]
        if not rows:
            return AvailabilityResult(cip13=cip13, status=Availability.NON_REFERENCE,
                                      raw_label="Agora : absent du catalogue CERP")
        label = client.availability_label(rows[0])
        return AvailabilityResult(
            cip13=cip13,
            status=parse_dispo_label(label),
            raw_label=f"Agora : {label}" if label else "Agora : ?",
            order_url=AGORA_URL,
        )
