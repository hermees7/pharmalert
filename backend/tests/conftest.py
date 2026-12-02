"""Configuration des tests.

Nécessite un PostgreSQL de test (variable TEST_DATABASE_URL). Les médicaments utilisés
ici sont des données d'essai SYNTHÉTIQUES au format BDPM, pas de vraies spécialités.
"""

import os
from pathlib import Path

os.environ.setdefault(
    "DATABASE_URL",
    os.environ.get("TEST_DATABASE_URL",
                   "postgresql+psycopg://pharmalerte:pharmalerte@localhost:5432/pharmalerte_test"),
)
os.environ.setdefault("SECRET_KEY", "test-secret-key-test-secret-key-0123456789")
os.environ.setdefault("CREDENTIALS_ENCRYPTION_KEY", "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=")
os.environ.setdefault("ENVIRONMENT", "test")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, get_engine, session_factory  # noqa: E402
from app.services import bdpm  # noqa: E402
from app.services.codes import ean13_check_digit  # noqa: E402


def make_cip13(body9: str) -> str:
    first12 = "340" + body9
    return first12 + str(ean13_check_digit(first12))


CIP_A = make_cip13("093000001")  # TESTAMOX 1 g, comprimé
CIP_B = make_cip13("093000002")  # TESTAMOX 500 mg, gélule
CIP_C = make_cip13("093000003")  # TESTOFENE (arrêt de commercialisation)


def write_fixture_bdpm(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "CIS_bdpm.txt").write_text(
        "60000001\tTESTAMOX 1 g, comprimé dispersible\tcomprimé dispersible\torale\tAutorisation active\tProcédure nationale\tCommercialisée\t01/01/2001\t\t\t LABO ESSAI\tNon\n"
        "60000002\tTESTAMOX 500 mg, gélule\tgélule\torale\tAutorisation active\tProcédure nationale\tCommercialisée\t01/01/2001\t\t\t LABO ESSAI;LABO BIS\tNon\n"
        "60000003\tTESTOFÈNE 200 mg, comprimé\tcomprimé\torale\tAutorisation abrogée\tProcédure nationale\tNon commercialisée\t01/01/1990\t\t\t AUTRE LABO\tNon\n",
        encoding="cp1252",
    )
    (directory / "CIS_CIP_bdpm.txt").write_text(
        f"60000001\t3000001\tplaquette(s) PVC aluminium de 6 comprimé(s)\tPrésentation active\tDéclaration de commercialisation\t01/01/2002\t{CIP_A}\toui\t65%\t2,50\t2,50\t1,02\t\n"
        f"60000002\t3000002\tflacon de 12 gélule(s)\tPrésentation active\tDéclaration de commercialisation\t01/01/2002\t{CIP_B}\toui\t65%\t1,80\t1,80\t1,02\t\n"
        f"60000003\t3000003\tboîte de 30 comprimé(s)\tPrésentation abrogée\tDéclaration d'arrêt de commercialisation\t01/01/2010\t{CIP_C}\tnon\t\t\t\t\t\n",
        encoding="cp1252",
    )
    (directory / "CIS_COMPO_bdpm.txt").write_text(
        "60000001\tcomprimé\t00001\tTESTAMOXICILLINE\t1 g\tun comprimé\tSA\t1\n"
        "60000001\tcomprimé\t00002\tTESTAMOXICILLINE TRIHYDRATÉE\t1,148 g\tun comprimé\tFT\t1\n"
        "60000002\tgélule\t00001\tTESTAMOXICILLINE\t500 mg\tune gélule\tSA\t1\n"
        "60000003\tcomprimé\t00003\tTESTOFÈNE\t200 mg\tun comprimé\tSA\t1\n",
        encoding="cp1252",
    )
    (directory / "CIS_CIP_Dispo_Spec.txt").write_text(
        f"60000002\t{CIP_B}\t2\tTension d'approvisionnement\t01/10/2026\t01/11/2026\t\thttps://ansm.sante.fr/\n",
        encoding="cp1252",
    )


@pytest.fixture(autouse=True)
def clean_db():
    from app import models  # noqa: F401

    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def db():
    with session_factory()() as session:
        yield session


@pytest.fixture
def catalog(db, tmp_path):
    write_fixture_bdpm(tmp_path / "bdpm")
    bdpm.import_directory(db, tmp_path / "bdpm")


@pytest.fixture
def sent_emails(monkeypatch):
    sent = []

    def fake_send(to, subject, text, html=None):
        sent.append({"to": to, "subject": subject, "text": text})

    monkeypatch.setattr("app.services.notifications.send_email", fake_send)
    monkeypatch.setattr("app.routers.auth.send_email", fake_send)
    return sent


class ApiClient(TestClient):
    """Client de test qui ajoute l'en-tête anti-CSRF exigé par l'API."""

    def request(self, method, url, **kwargs):
        headers = dict(kwargs.pop("headers", None) or {})
        headers.setdefault("X-Requested-With", "pharmalerte")
        return super().request(method, url, headers=headers, **kwargs)


@pytest.fixture
def make_client():
    from app.main import app
    from app.routers import auth

    auth._attempts.clear()

    def factory(email="pharma@example.com", pharmacy="Pharmacie Test", register=True):
        client = ApiClient(app)
        if register:
            r = client.post("/api/auth/register", json={
                "email": email, "password": "motdepasse-solide", "pharmacy_name": pharmacy})
            assert r.status_code == 201, r.text
        return client

    return factory
