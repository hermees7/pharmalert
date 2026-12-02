from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from app.connectors import get_connector
from app.deps import DB, CurrentUser
from app.models import AvailabilityCheck, Medication, Watch, WholesalerAccount, utcnow
from app.routers.medications import medication_out
from app.schemas import (
    ALLOWED_INTERVALS,
    CheckOut,
    DashboardOut,
    WatchCreateIn,
    WatchOut,
    WatchUpdateIn,
)
from app.services import monitoring
from app.services.bdpm import normalize
from app.statuses import AVAILABLE, UNAVAILABLE, Availability

router = APIRouter(prefix="/api", tags=["surveillance"])


def _last_error(db, watch: Watch) -> str | None:
    return db.scalar(
        select(AvailabilityCheck.error)
        .where(AvailabilityCheck.watch_id == watch.id)
        .order_by(AvailabilityCheck.checked_at.desc())
        .limit(1)
    )


def watch_out(db, watch: Watch) -> WatchOut:
    connector = get_connector(watch.wholesaler_code)
    return WatchOut(
        id=watch.id,
        medication=medication_out(watch.medication),
        wholesaler_code=watch.wholesaler_code,
        wholesaler_name=connector.name if connector else watch.wholesaler_code,
        wholesaler_account_id=watch.wholesaler_account_id,
        notifications_enabled=watch.notifications_enabled,
        check_interval_minutes=watch.check_interval_minutes,
        effective_interval_minutes=monitoring.effective_interval(watch) if watch.check_interval_minutes else 0,
        current_status=watch.current_status,
        current_status_since=watch.current_status_since,
        previous_status=watch.previous_status,
        last_quantity=watch.last_quantity,
        last_checked_at=watch.last_checked_at,
        last_back_in_stock_at=watch.last_back_in_stock_at,
        order_url=watch.order_url,
        is_demo=watch.is_demo,
        last_error=_last_error(db, watch),
    )


def get_own_watch(db, user, watch_id: int) -> Watch:
    watch = db.get(Watch, watch_id, options=[joinedload(Watch.medication)])
    if watch is None or watch.pharmacy_id != user.pharmacy_id:
        raise HTTPException(404, "Surveillance introuvable.")
    return watch


def _validate_interval(minutes: int) -> None:
    if minutes not in ALLOWED_INTERVALS:
        raise HTTPException(422, f"Fréquence non autorisée. Valeurs possibles (minutes) : {ALLOWED_INTERVALS}.")


@router.get("/watches", response_model=list[WatchOut])
def list_watches(
    db: DB,
    user: CurrentUser,
    wholesaler: str | None = None,
    availability: Literal["available", "unavailable", "uncertain", "unknown"] | None = None,
    q: str | None = Query(default=None, max_length=120),
    sort: Literal["last_checked_desc", "last_checked_asc", "name"] = "name",
) -> list[WatchOut]:
    stmt = (select(Watch).join(Watch.medication).options(joinedload(Watch.medication))
            .where(Watch.pharmacy_id == user.pharmacy_id))
    if wholesaler:
        stmt = stmt.where(Watch.wholesaler_code == wholesaler)
    if availability == "available":
        stmt = stmt.where(Watch.current_status.in_([s.value for s in AVAILABLE]))
    elif availability == "unavailable":
        stmt = stmt.where(Watch.current_status.in_([s.value for s in UNAVAILABLE]))
    elif availability == "uncertain":
        stmt = stmt.where(Watch.current_status == Availability.A_CONFIRMER.value)
    elif availability == "unknown":
        stmt = stmt.where(Watch.current_status.is_(None))
    if q:
        stripped = q.strip()
        if stripped.isdigit():
            stmt = stmt.where((Medication.cip13.contains(stripped)) | (Medication.cip7.contains(stripped)))
        else:
            for term in normalize(stripped).split():
                stmt = stmt.where(Medication.search_text.contains(term, autoescape=True))
    if sort == "last_checked_desc":
        stmt = stmt.order_by(Watch.last_checked_at.desc().nulls_last())
    elif sort == "last_checked_asc":
        stmt = stmt.order_by(Watch.last_checked_at.asc().nulls_first())
    else:
        stmt = stmt.order_by(Medication.name, Watch.wholesaler_code)
    return [watch_out(db, w) for w in db.scalars(stmt).unique().all()]


@router.post("/watches", response_model=list[WatchOut], status_code=201)
def create_watches(data: WatchCreateIn, db: DB, user: CurrentUser) -> list[WatchOut]:
    _validate_interval(data.check_interval_minutes)
    med = db.get(Medication, data.medication_id)
    if med is None:
        raise HTTPException(404, "Médicament introuvable.")
    created = []
    for code in dict.fromkeys(data.wholesaler_codes):
        connector = get_connector(code)
        if connector is None:
            raise HTTPException(400, f"Grossiste inconnu : {code}")
        existing = db.scalar(select(Watch).where(
            Watch.pharmacy_id == user.pharmacy_id, Watch.medication_id == med.id, Watch.wholesaler_code == code))
        if existing:
            created.append(existing)
            continue
        account_id = db.scalar(select(WholesalerAccount.id).where(
            WholesalerAccount.pharmacy_id == user.pharmacy_id,
            WholesalerAccount.wholesaler_code == code,
            WholesalerAccount.is_active.is_(True)).order_by(WholesalerAccount.id).limit(1))
        watch = Watch(
            pharmacy_id=user.pharmacy_id,
            medication_id=med.id,
            wholesaler_code=code,
            wholesaler_account_id=account_id,
            notifications_enabled=data.notifications_enabled,
            check_interval_minutes=data.check_interval_minutes,
            is_demo=connector.is_demo,
        )
        db.add(watch)
        created.append(watch)
    db.commit()
    return [watch_out(db, get_own_watch(db, user, w.id)) for w in created]


@router.patch("/watches/{watch_id}", response_model=WatchOut)
def update_watch(watch_id: int, data: WatchUpdateIn, db: DB, user: CurrentUser) -> WatchOut:
    watch = get_own_watch(db, user, watch_id)
    if data.notifications_enabled is not None:
        watch.notifications_enabled = data.notifications_enabled
    if data.check_interval_minutes is not None:
        _validate_interval(data.check_interval_minutes)
        watch.check_interval_minutes = data.check_interval_minutes
    if data.wholesaler_account_id is not None:
        account = db.get(WholesalerAccount, data.wholesaler_account_id)
        if account is None or account.pharmacy_id != user.pharmacy_id or account.wholesaler_code != watch.wholesaler_code:
            raise HTTPException(400, "Compte grossiste invalide pour cette surveillance.")
        watch.wholesaler_account_id = account.id
    db.commit()
    return watch_out(db, watch)


@router.delete("/watches/{watch_id}", status_code=204)
def delete_watch(watch_id: int, db: DB, user: CurrentUser) -> None:
    db.delete(get_own_watch(db, user, watch_id))
    db.commit()


@router.get("/watches/{watch_id}", response_model=WatchOut)
def get_watch(watch_id: int, db: DB, user: CurrentUser) -> WatchOut:
    return watch_out(db, get_own_watch(db, user, watch_id))


@router.get("/watches/{watch_id}/history", response_model=list[CheckOut])
def watch_history(watch_id: int, db: DB, user: CurrentUser,
                  limit: int = Query(default=200, ge=1, le=1000)) -> list[AvailabilityCheck]:
    watch = get_own_watch(db, user, watch_id)
    return list(db.scalars(select(AvailabilityCheck).where(AvailabilityCheck.watch_id == watch.id)
                           .order_by(AvailabilityCheck.checked_at.desc()).limit(limit)).all())


@router.post("/watches/{watch_id}/check", response_model=WatchOut)
def check_now(watch_id: int, db: DB, user: CurrentUser) -> WatchOut:
    """Vérification manuelle à la demande (respecte l'intervalle minimal du grossiste)."""
    watch = get_own_watch(db, user, watch_id)
    connector = get_connector(watch.wholesaler_code)
    if connector is None or not connector.enabled:
        raise HTTPException(409, connector.disabled_reason if connector else "Grossiste inconnu.")
    minimum = timedelta(minutes=connector.min_interval_minutes)
    if watch.last_checked_at and utcnow() - watch.last_checked_at < minimum:
        raise HTTPException(429, f"Ce grossiste autorise une vérification toutes les {connector.min_interval_minutes} minutes au plus.")
    monitoring.run_checks(db, [watch.id])
    db.refresh(watch)
    return watch_out(db, watch)


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db: DB, user: CurrentUser) -> DashboardOut:
    watches = db.scalars(select(Watch).where(Watch.pharmacy_id == user.pharmacy_id)).all()
    since = utcnow() - timedelta(hours=24)
    statuses = [w.current_status for w in watches]
    return DashboardOut(
        total_watched_medications=len({w.medication_id for w in watches}),
        total_watches=len(watches),
        available=sum(s in AVAILABLE for s in statuses),
        unavailable=sum(s in UNAVAILABLE for s in statuses),
        uncertain=sum(s == Availability.A_CONFIRMER for s in statuses),
        recently_changed=sum(1 for w in watches if w.current_status_since and w.current_status_since >= since
                             and w.previous_status is not None),
        last_sync_at=db.scalar(select(func.max(Watch.last_checked_at)).where(Watch.pharmacy_id == user.pharmacy_id)),
        demo_watches=sum(w.is_demo for w in watches),
    )
