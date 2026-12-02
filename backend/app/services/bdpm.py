"""Import de la Base de données publique des médicaments (BDPM).

Source : https://base-donnees-publique.medicaments.gouv.fr/telechargement
Licence ouverte : citer la source et la date de mise à jour, ne pas dénaturer les données.
Fichiers texte séparés par des tabulations, sans en-tête. Mise à jour mensuelle.

Usage :
    python -m app.services.bdpm                 # télécharge puis importe
    python -m app.services.bdpm --dir ./bdpm --no-download   # importe des fichiers déjà téléchargés
"""

import argparse
import logging
import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable, Iterator
from pathlib import Path

import httpx
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Medication, utcnow
from app.services.codes import is_valid_ean13

log = logging.getLogger(__name__)

BASE_URL = "https://base-donnees-publique.medicaments.gouv.fr/download/file/"
FILES = ["CIS_bdpm.txt", "CIS_CIP_bdpm.txt", "CIS_COMPO_bdpm.txt", "CIS_CIP_Dispo_Spec.txt"]


def normalize(text: str) -> str:
    """Minuscules sans accents, pour la recherche."""
    decomposed = unicodedata.normalize("NFKD", text)
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).lower().split())


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def read_rows(path: Path) -> Iterator[list[str]]:
    for line in _decode(path.read_bytes()).splitlines():
        if line.strip():
            yield [field.strip() for field in line.split("\t")]


def download(target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        for name in FILES:
            log.info("Téléchargement BDPM %s", name)
            response = client.get(BASE_URL + name)
            response.raise_for_status()
            (target_dir / name).write_bytes(response.content)


def _col(row: list[str], index: int) -> str:
    return row[index] if index < len(row) else ""


def build_records(directory: Path) -> list[dict]:
    """Assemble une fiche par présentation (CIP13) à partir des fichiers BDPM."""
    specialities: dict[str, dict] = {}
    for row in read_rows(directory / "CIS_bdpm.txt"):
        specialities[row[0]] = {
            "name": _col(row, 1),
            "form": _col(row, 2),
            "laboratory": _col(row, 10).replace(";", ", ").strip(),
        }

    substances: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for row in read_rows(directory / "CIS_COMPO_bdpm.txt"):
        if _col(row, 6).upper() == "SA":
            pair = (_col(row, 3), _col(row, 4))
            if pair not in substances[row[0]]:
                substances[row[0]].append(pair)

    ansm_by_cip13: dict[str, str] = {}
    ansm_by_cis: dict[str, str] = {}
    dispo = directory / "CIS_CIP_Dispo_Spec.txt"
    if dispo.exists():
        for row in read_rows(dispo):
            label = _col(row, 3) or _col(row, 2)
            cip = _col(row, 1)
            if re.fullmatch(r"\d{13}", cip):
                ansm_by_cip13[cip] = label
            else:
                ansm_by_cis[row[0]] = label

    records = []
    for row in read_rows(directory / "CIS_CIP_bdpm.txt"):
        cis = row[0]
        cip13 = _col(row, 6)
        if not is_valid_ean13(cip13):
            # Tolérance si une colonne est ajoutée : on cherche un CIP13 valide dans la ligne.
            cip13 = next((f for f in row if re.fullmatch(r"3400\d{9}", f) and is_valid_ean13(f)), "")
            if not cip13:
                continue
        spec = specialities.get(cis, {})
        subs = substances.get(cis, [])
        dci = ", ".join(s for s, _ in subs)
        dosage = ", ".join(d for _, d in subs if d)
        marketing_status = _col(row, 4)
        name = spec.get("name", "")
        records.append(
            {
                "cip13": cip13,
                "cip7": _col(row, 1) or None,
                "cis": cis,
                "name": name,
                "presentation": _col(row, 2),
                "dci": dci,
                "dosage": dosage,
                "form": spec.get("form", ""),
                "laboratory": spec.get("laboratory", ""),
                "marketing_status": marketing_status,
                "is_marketed": "arrêt" not in marketing_status.lower(),
                "ansm_status": ansm_by_cip13.get(cip13) or ansm_by_cis.get(cis),
                "search_text": normalize(f"{name} {dci}"),
                "source": "bdpm",
                "updated_at": utcnow(),
            }
        )
    return records


def _chunks(items: list[dict], size: int) -> Iterable[list[dict]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def upsert(db: Session, records: list[dict]) -> int:
    for chunk in _chunks(records, 1000):
        stmt = insert(Medication).values(chunk)
        update_cols = {c: stmt.excluded[c] for c in chunk[0] if c != "cip13"}
        db.execute(stmt.on_conflict_do_update(index_elements=[Medication.cip13], set_=update_cols))
    db.commit()
    return len(records)


def import_directory(db: Session, directory: Path) -> int:
    count = upsert(db, build_records(directory))
    log.info("BDPM : %s présentations importées", count)
    return count


def main() -> None:
    from app.db import init_db, session_factory
    from app.security import configure_logging

    configure_logging()
    parser = argparse.ArgumentParser(description="Import de la BDPM")
    parser.add_argument("--dir", type=Path, default=Path("data/bdpm"))
    parser.add_argument("--no-download", action="store_true")
    args = parser.parse_args()
    if not args.no_download:
        download(args.dir)
    init_db()
    with session_factory()() as db:
        import_directory(db, args.dir)


if __name__ == "__main__":
    main()
