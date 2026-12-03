"""Logique du connecteur CERP Rouen, testée avec un faux portail Agora (aucun accès réseau)."""

import pytest

from app.connectors.base import ConnectorNotAuthorizedError, Credentials
from app.connectors.cerp import AgoraRow, CerpRouenConnector, parse_dispo_label
from app.statuses import Availability as A

# Libellés relevés sur Agora le 03/12/2026 (produits synthétiques ici)
CIP_DISPO, CIP_INDISPO, CIP_INCONNU, CIP_AUTRE_PARTENAIRE = (
    "3400900000011", "3400900000028", "3400900000035", "3400900000042")


class FakeAgora:
    def __init__(self):
        self.rows = {
            CIP_DISPO: [AgoraRow(CIP_DISPO, "TESTAMOX 500MG BT12", "CERP", "1")],
            CIP_INDISPO: [AgoraRow(CIP_INDISPO, "TESTAMOX CREME 30G", "CERP", "2")],
            CIP_AUTRE_PARTENAIRE: [AgoraRow(CIP_AUTRE_PARTENAIRE, "TESTAMOX", "OFFI'BOUTIQUE", "3")],
        }
        self.labels = {"1": "Disponible", "2": "Indisponible"}

    def search(self, cip13):
        return self.rows.get(cip13, [])

    def availability_label(self, row):
        return self.labels[row.row_id]


@pytest.mark.parametrize("label,expected", [
    ("Disponible", A.DISPONIBLE),
    ("  disponible ", A.DISPONIBLE),
    ("Indisponible", A.RUPTURE),
    ("?", A.A_CONFIRMER),
    ("", A.A_CONFIRMER),
    (None, A.A_CONFIRMER),
    ("Bientôt disponible", A.A_CONFIRMER),
])
def test_parse_dispo_label(label, expected):
    assert parse_dispo_label(label) == expected


def test_disabled_by_default():
    with pytest.raises(ConnectorNotAuthorizedError):
        CerpRouenConnector(client_factory=lambda c: FakeAgora()).check_availability(
            Credentials("u", "p"), [CIP_DISPO])


def test_check_availability_with_fake_agora():
    connector = CerpRouenConnector(client_factory=lambda c: FakeAgora())
    connector.enabled = True  # simulé : uniquement après accord écrit de la CERP
    results = {r.cip13: r for r in connector.check_availability(
        Credentials("u", "p"), [CIP_DISPO, CIP_INDISPO, CIP_INCONNU, CIP_AUTRE_PARTENAIRE])}
    assert results[CIP_DISPO].status == A.DISPONIBLE
    assert results[CIP_DISPO].raw_label == "Agora : Disponible"
    assert results[CIP_INDISPO].status == A.RUPTURE
    assert results[CIP_INCONNU].status == A.NON_REFERENCE
    assert results[CIP_AUTRE_PARTENAIRE].status == A.NON_REFERENCE
    assert not any(r.is_demo for r in results.values())
