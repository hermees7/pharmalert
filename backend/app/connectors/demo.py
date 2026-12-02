"""Connecteur de DÉMONSTRATION.

Les statuts produits ici sont FICTIFS. Ils servent uniquement à faire fonctionner et à tester
la plateforme en attendant un accès autorisé chez un grossiste réel. Chaque résultat porte
`is_demo=True` et l'interface, l'historique et les emails l'affichent comme « DÉMO ».

Les statuts sont déterministes : ils dépendent du CIP13 et d'une tranche horaire, de sorte
qu'un médicament change de statut de temps en temps, ce qui permet de voir les alertes.
"""

import hashlib
import time

from app.connectors.base import AvailabilityResult, Credentials, WholesalerConnector
from app.statuses import Availability

# Pondération des statuts fictifs (sur 20)
_CYCLE = (
    [Availability.RUPTURE] * 8
    + [Availability.DISPONIBLE] * 5
    + [Availability.STOCK_LIMITE] * 3
    + [Availability.MANQUE_MAGASIN] * 2
    + [Availability.A_CONFIRMER] * 1
    + [Availability.NE_SE_FAIT_PLUS] * 1
)


class DemoConnector(WholesalerConnector):
    code = "demo"
    name = "Grossiste DÉMO (données fictives)"
    requires_credentials = False
    is_demo = True
    enabled = True
    min_interval_minutes = 1
    max_batch_size = 500

    def __init__(self, period_seconds: int = 2 * 3600, clock=time.time):
        self.period_seconds = period_seconds
        self.clock = clock

    def status_for(self, cip13: str) -> Availability:
        bucket = int(self.clock() // self.period_seconds)
        digest = hashlib.sha256(f"{cip13}:{bucket}".encode()).digest()
        return _CYCLE[digest[0] % len(_CYCLE)]

    def check_availability(
        self, credentials: Credentials | None, cip13_list: list[str]
    ) -> list[AvailabilityResult]:
        results = []
        for cip13 in cip13_list:
            status = self.status_for(cip13)
            quantity = None
            if status == Availability.STOCK_LIMITE:
                quantity = 1 + int(cip13[-2:]) % 5
            results.append(
                AvailabilityResult(
                    cip13=cip13,
                    status=status,
                    raw_label=f"[DÉMO] {status.value}",
                    quantity=quantity,
                    order_url=None,
                    is_demo=True,
                )
            )
        return results
