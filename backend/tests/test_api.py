from app.models import Medication
from tests.conftest import CIP_A, CIP_B, CIP_C


def test_bdpm_import_fields(db, catalog):
    med = db.query(Medication).filter_by(cip13=CIP_A).one()
    assert med.name == "TESTAMOX 1 g, comprimé dispersible"
    assert med.dci == "TESTAMOXICILLINE"           # substance active (SA), pas la fraction thérapeutique
    assert med.dosage == "1 g"
    assert med.laboratory == "LABO ESSAI"
    assert med.cip7 == "3000001"
    assert med.is_marketed
    assert db.query(Medication).filter_by(cip13=CIP_B).one().ansm_status == "Tension d'approvisionnement"
    assert not db.query(Medication).filter_by(cip13=CIP_C).one().is_marketed


def test_search_by_name_cip_ean_gs1(make_client, catalog):
    client = make_client()
    by_name = client.get("/api/medications/search", params={"q": "testamox 1 g"}).json()
    assert [m["cip13"] for m in by_name] == [CIP_A]
    assert client.get("/api/medications/search", params={"q": "testofene"}).json()[0]["cip13"] == CIP_C  # sans accent
    assert client.get("/api/medications/search", params={"q": "3000002"}).json()[0]["cip13"] == CIP_B
    found = client.get("/api/medications/search", params={"q": CIP_A}).json()[0]
    assert found["ean13"] == CIP_A and found["dci"] == "TESTAMOXICILLINE"
    assert client.get("/api/medications/search", params={"q": f"010{CIP_A}"}).json()[0]["cip13"] == CIP_A
    bad = CIP_A[:-1] + str((int(CIP_A[-1]) + 1) % 10)
    assert client.get("/api/medications/search", params={"q": bad}).status_code == 422


def test_auth_flow(make_client, sent_emails):
    client = make_client(email="a@example.com")
    assert client.get("/api/auth/me").json()["pharmacy_name"] == "Pharmacie Test"
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "mauvais-mdp"}).status_code == 401

    # Mot de passe oublié -> lien -> nouveau mot de passe
    assert client.post("/api/auth/forgot-password", json={"email": "a@example.com"}).status_code == 202
    assert client.post("/api/auth/forgot-password", json={"email": "inconnu@example.com"}).status_code == 202
    assert len(sent_emails) == 1
    token = sent_emails[0]["text"].split("token=")[1].split()[0]
    assert client.post("/api/auth/reset-password", json={"token": token, "password": "nouveau-mdp-solide"}).status_code == 204
    assert client.post("/api/auth/reset-password", json={"token": token, "password": "encore-un-mdp"}).status_code == 400
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "nouveau-mdp-solide"}).status_code == 200


def test_csrf_header_required(make_client):
    from fastapi.testclient import TestClient

    from app.main import app

    raw = TestClient(app)
    r = raw.post("/api/auth/register", json={"email": "x@example.com", "password": "motdepasse-solide",
                                             "pharmacy_name": "P"})
    assert r.status_code == 403


def test_watch_lifecycle_and_isolation(make_client, catalog, db):
    alice, bob = make_client("alice@example.com"), make_client("bob@example.com", "Pharmacie Bob")
    med_id = alice.get("/api/medications/search", params={"q": CIP_A}).json()[0]["id"]
    created = alice.post("/api/watches", json={"medication_id": med_id, "wholesaler_codes": ["demo", "ocp"]})
    assert created.status_code == 201
    watches = created.json()
    assert {w["wholesaler_code"] for w in watches} == {"demo", "ocp"}
    demo = next(w for w in watches if w["wholesaler_code"] == "demo")
    assert demo["is_demo"] is True

    # Bob ne voit ni ne modifie les surveillances d'Alice
    assert bob.get("/api/watches").json() == []
    assert bob.get(f"/api/watches/{demo['id']}").status_code == 404
    assert bob.patch(f"/api/watches/{demo['id']}", json={"notifications_enabled": False}).status_code == 404
    assert bob.delete(f"/api/watches/{demo['id']}").status_code == 404
    assert bob.get(f"/api/watches/{demo['id']}/history").status_code == 404

    # Vérification manuelle : DÉMO fonctionne, OCP refusé tant que non autorisé
    checked = alice.post(f"/api/watches/{demo['id']}/check").json()
    assert checked["current_status"] is not None and checked["is_demo"]
    ocp = next(w for w in watches if w["wholesaler_code"] == "ocp")
    assert alice.post(f"/api/watches/{ocp['id']}/check").status_code == 409

    history = alice.get(f"/api/watches/{demo['id']}/history").json()
    assert len(history) == 1 and history[0]["is_demo"]

    # Fréquence invalide refusée ; désactivation des alertes
    assert alice.patch(f"/api/watches/{demo['id']}", json={"check_interval_minutes": 7}).status_code == 422
    assert alice.patch(f"/api/watches/{demo['id']}", json={"notifications_enabled": False}).json()["notifications_enabled"] is False

    dash = alice.get("/api/dashboard").json()
    assert dash["total_watched_medications"] == 1 and dash["total_watches"] == 2 and dash["demo_watches"] == 1
    assert alice.get("/api/watches", params={"wholesaler": "ocp"}).json()[0]["wholesaler_code"] == "ocp"
    assert alice.delete(f"/api/watches/{demo['id']}").status_code == 204


def test_wholesaler_credentials_never_returned(make_client, db):
    from app.models import WholesalerAccount
    from app.security import decrypt_secret

    client = make_client()
    r = client.post("/api/wholesalers/accounts", json={
        "wholesaler_code": "ocp", "username": "officine123", "password": "MotDePasseOCP!"})
    assert r.status_code == 201
    assert "MotDePasseOCP" not in r.text and "officine123" not in r.text
    assert r.json()["has_credentials"] is True
    stored = db.query(WholesalerAccount).one()
    assert b"MotDePasseOCP" not in stored.password_encrypted
    assert decrypt_secret(stored.password_encrypted) == "MotDePasseOCP!"
    listing = client.get("/api/wholesalers/accounts").text
    assert "MotDePasseOCP" not in listing
    other = make_client("autre@example.com", "Autre")
    assert other.get("/api/wholesalers/accounts").json() == []
    assert other.delete(f"/api/wholesalers/accounts/{stored.id}").status_code == 404
