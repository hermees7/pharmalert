from datetime import timedelta

from app.connectors import register
from app.connectors.base import (
    AvailabilityResult,
    ConnectorTemporaryError,
    MfaRequiredError,
    WholesalerConnector,
)
from app.models import AvailabilityCheck, Medication, Notification, Pharmacy, User, Watch, WholesalerAccount, utcnow
from app.security import encrypt_secret
from app.services import monitoring
from app.statuses import Availability as A
from tests.conftest import CIP_A, CIP_B

import pytest


class ScriptedConnector(WholesalerConnector):
    """Connecteur de test : renvoie les statuts qu'on lui indique."""

    code = "test"
    name = "Grossiste de test"
    requires_credentials = True
    enabled = True
    min_interval_minutes = 30

    def __init__(self):
        self.statuses: dict[str, A] = {}
        self.error: Exception | None = None
        self.calls = 0
        self.last_credentials = None

    def check_availability(self, credentials, cip13_list):
        self.calls += 1
        self.last_credentials = credentials
        if self.error:
            raise self.error
        return [AvailabilityResult(c, self.statuses[c], raw_label=f"libellé {self.statuses[c]}",
                                   order_url=f"https://grossiste.example/produit/{c}")
                for c in cip13_list if c in self.statuses]


@pytest.fixture
def setup(db, catalog):
    connector = ScriptedConnector()
    register(connector)
    pharmacy = Pharmacy(name="P")
    db.add(pharmacy)
    db.flush()
    db.add(User(pharmacy_id=pharmacy.id, email="p@example.com", password_hash="x",
                notification_email="alertes@example.com"))
    account = WholesalerAccount(pharmacy_id=pharmacy.id, wholesaler_code="test",
                                username_encrypted=encrypt_secret("u"), password_encrypted=encrypt_secret("p"))
    db.add(account)
    db.flush()
    watches = []
    for cip in (CIP_A, CIP_B):
        med = db.query(Medication).filter_by(cip13=cip).one()
        w = Watch(pharmacy_id=pharmacy.id, medication_id=med.id, wholesaler_code="test",
                  wholesaler_account_id=account.id, check_interval_minutes=120)
        db.add(w)
        watches.append(w)
    db.commit()
    return connector, watches, account


def run(db, watches, **kw):
    return monitoring.run_checks(db, [w.id for w in watches], **kw)


def test_back_in_stock_sends_one_email_then_again_after_new_rupture(db, setup, sent_emails):
    connector, (wa, wb), _ = setup
    connector.statuses = {CIP_A: A.RUPTURE, CIP_B: A.DISPONIBLE}
    run(db, [wa, wb])
    assert sent_emails == []  # première vérification : aucune alerte

    connector.statuses[CIP_A] = A.DISPONIBLE
    run(db, [wa, wb])
    assert len(sent_emails) == 1
    mail = sent_emails[0]
    assert mail["to"] == "alertes@example.com"
    assert mail["subject"] == f"Retour en stock : TESTAMOX 1 G, COMPRIMÉ DISPERSIBLE – CIP {CIP_A}"
    for expected in ("Grossiste de test", "Statut précédent : En rupture", "Nouveau statut : Disponible",
                     f"https://grossiste.example/produit/{CIP_A}", CIP_A):
        assert expected in mail["text"]
    assert "DÉMO" not in mail["text"]

    run(db, [wa])
    assert len(sent_emails) == 1  # reste disponible : pas de répétition

    connector.statuses[CIP_A] = A.A_CONFIRMER
    run(db, [wa])
    connector.statuses[CIP_A] = A.DISPONIBLE
    run(db, [wa])
    assert len(sent_emails) == 1  # un « à confirmer » ne relance pas d'alerte

    connector.statuses[CIP_A] = A.RUPTURE
    run(db, [wa])
    connector.statuses[CIP_A] = A.STOCK_LIMITE
    run(db, [wa])
    assert len(sent_emails) == 2  # nouvelle rupture puis retour : nouvelle alerte
    connector.statuses[CIP_A] = A.DISPONIBLE
    run(db, [wa])
    assert len(sent_emails) == 3 and sent_emails[2]["subject"].startswith("Stock de nouveau disponible")

    history = db.query(AvailabilityCheck).filter_by(watch_id=wa.id).all()
    assert len(history) == 8
    assert sum(h.back_in_stock for h in history) == 3
    db.refresh(wa)
    assert wa.last_back_in_stock_at is not None
    assert db.query(Notification).count() == 3


def test_notifications_disabled(db, setup, sent_emails):
    connector, (wa, _), _ = setup
    wa.notifications_enabled = False
    db.commit()
    connector.statuses = {CIP_A: A.RUPTURE}
    run(db, [wa])
    connector.statuses = {CIP_A: A.DISPONIBLE}
    run(db, [wa])
    assert sent_emails == []


def test_credentials_are_decrypted_for_the_connector(db, setup):
    connector, (wa, _), _ = setup
    connector.statuses = {CIP_A: A.RUPTURE}
    run(db, [wa])
    assert connector.last_credentials.username == "u" and connector.last_credentials.password == "p"


def test_mfa_stops_and_marks_uncertain(db, setup, sent_emails):
    connector, watches, account = setup
    connector.error = MfaRequiredError()
    run(db, watches)
    db.refresh(account)
    assert "multifacteur" in account.last_error
    assert all(db.get(Watch, w.id).current_status == A.A_CONFIRMER for w in watches)
    assert sent_emails == []


def test_temporary_error_retries_then_marks_uncertain(db, setup):
    connector, (wa, _), _ = setup
    connector.error = ConnectorTemporaryError("timeout")
    with pytest.raises(ConnectorTemporaryError):
        run(db, [wa], final_attempt=False)
    assert db.query(AvailabilityCheck).count() == 0
    run(db, [wa], final_attempt=True)
    check = db.query(AvailabilityCheck).one()
    assert check.status == A.A_CONFIRMER and "indisponible" in check.error


def test_due_watches_respect_wholesaler_minimum_interval(db, setup):
    connector, (wa, wb), _ = setup
    wa.check_interval_minutes = 30
    wb.check_interval_minutes = 0  # manuel uniquement
    db.commit()
    groups = monitoring.due_watch_ids(db)
    assert sum(groups.values(), []) == [wa.id]

    connector.statuses = {CIP_A: A.RUPTURE}
    run(db, [wa])
    assert monitoring.due_watch_ids(db) == {}
    connector.min_interval_minutes = 60
    assert monitoring.due_watch_ids(db, now=utcnow() + timedelta(minutes=45)) == {}
    assert monitoring.due_watch_ids(db, now=utcnow() + timedelta(minutes=61)) != {}

    # only_due évite une double vérification si deux tâches se chevauchent
    calls = connector.calls
    run(db, [wa], only_due=True)
    assert connector.calls == calls


def test_disabled_connector_is_never_scheduled(db, setup):
    from app.connectors import get_connector

    _, (wa, _), _ = setup
    wa.wholesaler_code = "ocp"
    db.commit()
    assert get_connector("ocp").enabled is False
    assert wa.id not in sum(monitoring.due_watch_ids(db).values(), [])


def test_cerp_connector_is_registered_but_disabled_until_authorized():
    import pytest

    from app.connectors import all_connectors, get_connector
    from app.connectors.base import ConnectorNotAuthorizedError

    cerp = get_connector("cerp_rouen")
    assert cerp is not None and cerp.enabled is False and cerp.disabled_reason
    assert all_connectors()[0].code == "cerp_rouen"  # premier grossiste proposé
    with pytest.raises(ConnectorNotAuthorizedError):
        cerp.check_availability(None, ["3400930000000"])


def test_demo_alert_is_clearly_labelled(db, setup, sent_emails, monkeypatch):
    from app.connectors.demo import DemoConnector

    _, (wa, _), _ = setup
    wa.wholesaler_code, wa.wholesaler_account_id, wa.is_demo = "demo", None, True
    db.commit()
    demo = DemoConnector()
    register(demo)
    statuses = iter([A.RUPTURE, A.DISPONIBLE])
    monkeypatch.setattr(demo, "status_for", lambda cip: next(statuses))
    run(db, [wa])
    run(db, [wa])
    assert len(sent_emails) == 1
    assert sent_emails[0]["subject"].startswith("[DÉMO]")
    assert "FICTIF" in sent_emails[0]["text"]
    assert db.query(Notification).one().is_demo
