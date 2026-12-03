"""Connecteur ANSM, sans réseau : pages HTML SYNTHÉTIQUES reprenant la structure du site."""

from app.connectors.ansm import BASE_URL, LIST_PATH, AnsmConnector, first_word, parse_detail_codes, parse_list
from app.statuses import Availability

from .conftest import CIP_A, CIP_B, CIP_C


def _row(status: str, date: str, spec: str, slug: str) -> str:
    return f'''<tr class="product-item" data-id="1" data-href="/disponibilites-des-produits-de-sante/medicaments/{slug}">
        <td class="text-danger">{status}</td>
        <td data-value="x">{date}</td>
        <td>{spec}</td>
        <td data-value="x"><b></b></td>
        <td>Cardiologie</td>
    </tr>'''


LIST_PAGE = "<table><tbody>" + "".join([
    _row("Tension d&#039;approvisionnement", "03/12/2026", "Testamox 1 g, comprimé – [testamoxine]", "testamox-1g"),
    _row("Remise à disposition", "01/12/2026", "Testamox 500 mg, gélule – [testamoxine]", "testamox-500"),
    _row("Rupture de stock", "20/11/2026", "Testofène 200 mg – [testofène]", "testofene"),
]) + "</tbody></table>"


def _detail(cip: str, cis: str = "60009999") -> str:
    return (f'<a href="https://base-donnees-publique.medicaments.gouv.fr/affichageDoc.php?specid={cis}">BDPM</a>'
            f"<h3>Code CIP</h3>\n{cip}\n</div>\n</div>")


def make_connector(names, details):
    calls = []

    def fetch(url):
        calls.append(url)
        if url == BASE_URL + LIST_PATH:
            return LIST_PAGE
        return details[url.rsplit("/", 1)[1]]

    connector = AnsmConnector(fetch=fetch, name_lookup=lambda cips: {c: names[c] for c in cips if c in names},
                              sleep=lambda s: None, detail_delay=0)
    return connector, calls


def test_parse_list_and_detail():
    entries = parse_list(LIST_PAGE)
    assert [e.status for e in entries] == [Availability.STOCK_LIMITE, Availability.DISPONIBLE, Availability.RUPTURE]
    assert entries[0].status_label == "Tension d'approvisionnement"
    # Fiche avec coquille à 14 chiffres : les 13 premiers sont gardés si la clé est valide
    assert parse_detail_codes(_detail(CIP_A + "1")) == {CIP_A, "cis:60009999"}
    assert first_word("TESTAMOX 1 g, comprimé dispersible") == "testamox"


def test_status_by_cip_and_by_cis_with_source_and_date():
    names = {CIP_A: ("TESTAMOX 1 g, comprimé", "60000001"), CIP_B: ("TESTAMOX 500 mg, gélule", "60000002")}
    details = {"testamox-1g": _detail(CIP_A), "testamox-500": _detail("3400900000000", cis="60000002")}
    connector, calls = make_connector(names, details)
    results = {r.cip13: r for r in connector.check_availability(None, [CIP_A, CIP_B])}
    assert results[CIP_A].status == Availability.STOCK_LIMITE
    assert results[CIP_A].raw_label.startswith("ANSM, mis à jour le 03/12/2026")
    assert results[CIP_B].status == Availability.DISPONIBLE  # trouvé par le code CIS
    assert not results[CIP_A].is_demo
    # Second passage : liste et fiches en cache, aucune nouvelle requête
    count = len(calls)
    connector.check_availability(None, [CIP_A, CIP_B])
    assert len(calls) == count


def test_absent_or_unknown_is_never_available():
    names = {CIP_A: ("AUTREMED 5 mg", ""), CIP_C: ("TESTOFÈNE 200 mg", "")}
    connector, _ = make_connector(names, {"testofene": _detail("3400900000000")})
    results = {r.cip13: r for r in connector.check_availability(None, [CIP_A, CIP_C, CIP_B])}
    assert all(r.status == Availability.A_CONFIRMER for r in results.values())
    assert "absent" in results[CIP_A].raw_label
    assert "inconnu" in results[CIP_B].raw_label


def test_detail_fetch_budget():
    names = {CIP_A: ("TESTAMOX 1 g", "")}
    connector, calls = make_connector(names, {})
    connector.max_detail_fetches = 0
    [result] = connector.check_availability(None, [CIP_A])
    assert result.status == Availability.A_CONFIRMER and "incomplète" in result.raw_label
    assert calls == [BASE_URL + LIST_PATH]
