import logging

from app.connectors.base import Credentials
from app.connectors.demo import DemoConnector
from app.security import RedactingFilter, decrypt_secret, encrypt_secret, redact
from app.services.codes import is_valid_ean13, parse_identifier
from app.statuses import Availability as A
from app.statuses import should_notify
from tests.conftest import CIP_A


def test_parse_identifier_variants():
    assert parse_identifier(CIP_A).value == CIP_A
    assert parse_identifier(CIP_A).kind == "cip13"
    assert parse_identifier("0" + CIP_A).value == CIP_A                  # GTIN-14
    assert parse_identifier(f"01{'0' + CIP_A}17271231").value == CIP_A   # chaîne DataMatrix GS1
    assert parse_identifier("3000001").kind == "cip7"
    assert parse_identifier("amoxicilline") is None
    wrong_check = CIP_A[:-1] + str((int(CIP_A[-1]) + 1) % 10)
    assert not is_valid_ean13(wrong_check)
    assert parse_identifier(wrong_check) is None


def test_notification_rules():
    assert should_notify(A.RUPTURE, A.DISPONIBLE)
    assert should_notify(A.MANQUE_MAGASIN, A.STOCK_LIMITE)
    assert should_notify(A.STOCK_LIMITE, A.DISPONIBLE)
    assert not should_notify(A.DISPONIBLE, A.DISPONIBLE)        # pas de répétition
    assert not should_notify(A.DISPONIBLE, A.STOCK_LIMITE)
    assert not should_notify(None, A.DISPONIBLE)                # première vérification
    assert not should_notify(A.RUPTURE, A.A_CONFIRMER)
    assert not should_notify(A.RUPTURE, A.RUPTURE)


def test_encryption_roundtrip_and_randomness():
    a, b = encrypt_secret("secret-ocp"), encrypt_secret("secret-ocp")
    assert a != b and b"secret-ocp" not in a
    assert decrypt_secret(a) == "secret-ocp"


def test_redaction_of_secrets_in_logs(caplog):
    assert "hunter2" not in redact('login password="hunter2" user=x')
    assert "abc.def" not in redact("Authorization: Bearer abc.def")
    logger = logging.getLogger("test-redact")
    logger.addFilter(RedactingFilter())
    with caplog.at_level(logging.INFO, logger="test-redact"):
        logger.info("connexion avec password=%s", "hunter2")
    assert "hunter2" not in caplog.text


def test_credentials_repr_hides_password():
    assert "hunter2" not in repr(Credentials("user", "hunter2"))


def test_demo_connector_is_flagged_and_deterministic():
    connector = DemoConnector(clock=lambda: 1_000_000)
    first = connector.check_availability(None, [CIP_A])
    assert first == connector.check_availability(None, [CIP_A])
    assert first[0].is_demo and first[0].raw_label.startswith("[DÉMO]")
