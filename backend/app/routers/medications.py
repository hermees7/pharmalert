from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.deps import DB, CurrentUser
from app.models import Medication
from app.schemas import MedicationOut
from app.services.bdpm import normalize
from app.services.codes import looks_like_code, parse_identifier

router = APIRouter(prefix="/api/medications", tags=["médicaments"])


def medication_out(med: Medication) -> MedicationOut:
    return MedicationOut(
        id=med.id, cip13=med.cip13, ean13=med.cip13, cip7=med.cip7, name=med.name,
        presentation=med.presentation, dci=med.dci, dosage=med.dosage, form=med.form,
        laboratory=med.laboratory, marketing_status=med.marketing_status,
        is_marketed=med.is_marketed, ansm_status=med.ansm_status, source=med.source,
    )


@router.get("/search", response_model=list[MedicationOut])
def search(
    db: DB,
    user: CurrentUser,
    q: str = Query(min_length=2, max_length=120, description="Nom, CIP7, CIP13, EAN-13 ou contenu d'un DataMatrix"),
    limit: int = Query(default=20, ge=1, le=50),
) -> list[MedicationOut]:
    code = parse_identifier(q)
    if code is not None:
        column = Medication.cip13 if code.kind == "cip13" else Medication.cip7
        meds = db.scalars(select(Medication).where(column == code.value)).all()
        return [medication_out(m) for m in meds]
    if looks_like_code(q):
        # Saisie numérique qui n'est ni un CIP7 ni un CIP13 valide (clé de contrôle fausse, longueur...)
        raise HTTPException(422, "Code invalide : saisissez un CIP7 (7 chiffres) ou un CIP13 / EAN-13 (13 chiffres).")

    terms = normalize(q).split()
    stmt = select(Medication)
    for term in terms:
        escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(Medication.search_text.like(f"%{escaped}%", escape="\\"))
    stmt = stmt.order_by(Medication.is_marketed.desc(), Medication.name, Medication.presentation).limit(limit)
    return [medication_out(m) for m in db.scalars(stmt).all()]


@router.get("/{medication_id}", response_model=MedicationOut)
def get_medication(medication_id: int, db: DB, user: CurrentUser) -> MedicationOut:
    med = db.get(Medication, medication_id)
    if med is None:
        raise HTTPException(404, "Médicament introuvable.")
    return medication_out(med)
