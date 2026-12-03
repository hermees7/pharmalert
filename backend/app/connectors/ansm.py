"""Connecteur ANSM : liste publique « Disponibilité des produits de santé — Médicaments ».

Source : https://ansm.sante.fr/disponibilites-des-produits-de-sante/medicaments

Ce n'est pas un grossiste : c'est le signal NATIONAL publié par l'ANSM pour les médicaments
d'intérêt thérapeutique majeur (MITM) en rupture, en tension, remis à disposition ou arrêtés.
Il ne dit rien du stock d'une agence de grossiste en particulier.

Conditions d'accès vérifiées le 03/12/2026 :
- robots.txt de l'ANSM : « User-agent: * / Allow: / » ;
- mentions légales : réutilisation selon les articles L. 321-1 et suivants du CRPA, sans altérer
  l'information, en citant la source et la date de dernière mise à jour. Chaque résultat porte donc
  « ANSM » et la date de mise à jour dans son libellé brut, et un lien vers la fiche ANSM.

Fonctionnement, sobre en requêtes :
1. la liste (une seule page HTML) est téléchargée au plus une fois par heure, puis mise en cache ;
2. la liste n'affiche pas les codes CIP : pour chaque CIP13 surveillé, on ne garde que les lignes
   dont la spécialité commence par le même mot que le nom BDPM du médicament ;
3. seules ces fiches candidates sont ouvertes (une requête toutes les 2 s, au plus
   `max_detail_fetches` par vérification) pour lire leur « Code CIP » et leur code CIS (lien BDPM) ;
   ces codes sont mis en cache 7 jours. Le médicament correspond si son CIP13 ou son CIS y figure.

Un médicament absent de la liste donne « à confirmer » : l'ANSM ne publie que les difficultés
déclarées des MITM, donc l'absence ne prouve pas la disponibilité.
"""

from __future__ import annotations

import html
import logging
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from app.connectors.base import (
    AvailabilityResult,
    ConnectorTemporaryError,
    Credentials,
    WholesalerConnector,
)
from app.services.bdpm import normalize
from app.services.codes import is_valid_ean13
from app.statuses import Availability

log = logging.getLogger(__name__)

BASE_URL = "https://ansm.sante.fr"
LIST_PATH = "/disponibilites-des-produits-de-sante/medicaments"
USER_AGENT = "PharmAlerte/0.1 (alerte de remise en stock pour pharmacies d'officine)"

LIST_TTL_SECONDS = 3600
DETAIL_TTL_SECONDS = 7 * 24 * 3600
DETAIL_DELAY_SECONDS = 2.0

# Libellés ANSM -> statuts PharmAlerte
STATUS_MAP = {
    "rupture de stock": Availability.RUPTURE,
    "tension d'approvisionnement": Availability.STOCK_LIMITE,
    "remise a disposition": Availability.DISPONIBLE,
    "arret de commercialisation": Availability.NE_SE_FAIT_PLUS,
}

# Mots trop génériques pour identifier une spécialité
_STOPWORDS = {"acide", "sodium", "chlorure", "solution", "vaccin", "insuline", "eau"}


@dataclass(frozen=True)
class AnsmEntry:
    status_label: str      # libellé exact affiché par l'ANSM
    updated: str           # date de mise à jour, jj/mm/aaaa
    speciality: str        # « Spécialité » telle qu'affichée
    href: str              # chemin de la fiche détaillée

    @property
    def url(self) -> str:
        return BASE_URL + self.href

    @property
    def status(self) -> Availability:
        return STATUS_MAP.get(normalize(self.status_label), Availability.A_CONFIRMER)


_ROW_RE = re.compile(r'<tr class="product-item"(.*?)</tr>', re.S)
_HREF_RE = re.compile(r'data-href="([^"]+)"')
_TD_RE = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
_TAG_RE = re.compile(r"<[^>]+>")
_CIP_RE = re.compile(r"Codes? CIP(.*?)(?:</div>\s*</div>|Qui sommes-nous)", re.S)
_DIGITS_RE = re.compile(r"\d{13,14}")
_CIS_RE = re.compile(r"specid=(\d{8})")


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG_RE.sub(" ", fragment))).strip()


def parse_list(page: str) -> list[AnsmEntry]:
    """Lit le tableau de la page liste. Colonnes : statut, mise à jour, spécialité, remise, domaines."""
    entries = []
    for match in _ROW_RE.finditer(page):
        row = match.group(1)
        href = _HREF_RE.search(row)
        cells = [_text(c) for c in _TD_RE.findall(row)]
        if not href or len(cells) < 3:
            continue
        entries.append(AnsmEntry(status_label=cells[0], updated=cells[1], speciality=cells[2],
                                 href=html.unescape(href.group(1))))
    return entries


def parse_detail_codes(page: str) -> set[str]:
    """Codes d'une fiche : CIP13 de la section « Code CIP » et codes CIS (lien « Consultez la BDPM »).

    Certaines fiches portent une coquille (14 chiffres) : on garde les 13 premiers si leur
    clé EAN-13 est valide.
    """
    found: set[str] = {f"cis:{cis}" for cis in _CIS_RE.findall(page)}
    for block in _CIP_RE.findall(page):
        for digits in _DIGITS_RE.findall(_text(block)):
            candidate = digits[:13]
            if candidate.startswith("3400") and is_valid_ean13(candidate):
                found.add(candidate)
    return found


def first_word(name: str) -> str:
    """Premier mot significatif (nom de marque ou DCI) d'un libellé de médicament."""
    words = [w for w in re.split(r"[^a-z0-9]+", normalize(name)) if len(w) >= 3]
    for word in words:
        if word not in _STOPWORDS:
            return word
    return words[0] if words else ""


def _lookup_names_in_db(cip13_list: list[str]) -> dict[str, tuple[str, str]]:
    """CIP13 -> (dénomination BDPM, code CIS)."""
    from sqlalchemy import select

    from app.db import session_factory
    from app.models import Medication

    with session_factory()() as db:
        rows = db.execute(select(Medication.cip13, Medication.name, Medication.cis)
                          .where(Medication.cip13.in_(cip13_list)))
        return {cip: (name, cis) for cip, name, cis in rows}


class AnsmConnector(WholesalerConnector):
    code = "ansm"
    name = "ANSM (signal national de rupture)"
    requires_credentials = False
    is_demo = False
    enabled = True
    min_interval_minutes = 240
    max_batch_size = 50
    max_detail_fetches = 20

    def __init__(
        self,
        fetch: Callable[[str], str] | None = None,
        name_lookup: Callable[[list[str]], dict[str, tuple[str, str]]] | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        detail_delay: float = DETAIL_DELAY_SECONDS,
    ):
        self._fetch = fetch or self._http_get
        self._name_lookup = name_lookup or _lookup_names_in_db
        self._clock = clock
        self._sleep = sleep
        self._detail_delay = detail_delay
        self._lock = threading.Lock()
        self._list: tuple[float, list[AnsmEntry]] | None = None
        self._details: dict[str, tuple[float, set[str]]] = {}
        self._last_request = 0.0

    @staticmethod
    def _http_get(url: str) -> str:
        try:
            with httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
                response = client.get(url)
        except httpx.HTTPError as exc:
            raise ConnectorTemporaryError(f"ANSM injoignable ({type(exc).__name__})") from exc
        if response.status_code >= 500 or response.status_code == 429:
            raise ConnectorTemporaryError(f"ANSM : HTTP {response.status_code}")
        if response.status_code != 200:
            raise ConnectorTemporaryError(f"ANSM : réponse inattendue HTTP {response.status_code}")
        return response.text

    def _get(self, url: str) -> str:
        wait = self._last_request + self._detail_delay - self._clock()
        if self._last_request and wait > 0:
            self._sleep(wait)
        try:
            return self._fetch(url)
        finally:
            self._last_request = self._clock()

    def entries(self) -> list[AnsmEntry]:
        now = self._clock()
        if self._list is None or now - self._list[0] > LIST_TTL_SECONDS:
            entries = parse_list(self._get(BASE_URL + LIST_PATH))
            if not entries:
                raise ConnectorTemporaryError("Page ANSM vide ou format modifié")
            self._list = (now, entries)
        return self._list[1]

    def _cips_for(self, entry: AnsmEntry, budget: list[int]) -> set[str] | None:
        cached = self._details.get(entry.href)
        if cached and self._clock() - cached[0] < DETAIL_TTL_SECONDS:
            return cached[1]
        if budget[0] <= 0:
            return None
        budget[0] -= 1
        cips = parse_detail_codes(self._get(entry.url))
        self._details[entry.href] = (self._clock(), cips)
        return cips

    def check_availability(
        self, credentials: Credentials | None, cip13_list: list[str]
    ) -> list[AvailabilityResult]:
        if not cip13_list:
            self.entries()
            return []
        with self._lock:
            entries = self.entries()
            names = self._name_lookup(cip13_list)
            budget = [self.max_detail_fetches]
            results = []
            for cip13 in cip13_list:
                name, cis = names.get(cip13, ("", ""))
                results.append(self._check_one(cip13, name, cis, entries, budget))
            return results

    def _check_one(self, cip13: str, name: str, cis: str, entries: list[AnsmEntry],
                   budget: list[int]) -> AvailabilityResult:
        key = first_word(name or "")
        if not key:
            return AvailabilityResult(cip13, Availability.A_CONFIRMER,
                                      raw_label="ANSM : nom du médicament inconnu, recherche impossible")
        candidates = [e for e in entries if first_word(e.speciality) == key]
        incomplete = False
        for entry in candidates:  # la liste est triée de la plus récente à la plus ancienne
            cips = self._cips_for(entry, budget)
            if cips is None:
                incomplete = True
                continue
            if cip13 in cips or (cis and f"cis:{cis}" in cips):
                return AvailabilityResult(
                    cip13=cip13,
                    status=entry.status,
                    raw_label=f"ANSM, mis à jour le {entry.updated} : {entry.status_label}"
                    + (" (au niveau du laboratoire ; quelques jours à semaines avant l'officine)"
                       if entry.status == Availability.DISPONIBLE else ""),
                    order_url=entry.url,
                )
        if incomplete:
            label = "ANSM : vérification incomplète (limite de requêtes atteinte), reprise au prochain passage"
        else:
            label = "ANSM : absent de la liste des ruptures et tensions déclarées"
        return AvailabilityResult(cip13, Availability.A_CONFIRMER, raw_label=label,
                                  order_url=BASE_URL + LIST_PATH)
