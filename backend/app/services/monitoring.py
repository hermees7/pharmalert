"""Moteur de surveillance : sélection des vérifications dues, appel des connecteurs,
enregistrement de l'historique et déclenchement des alertes."""

import logging
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.connectors import get_connector
from app.connectors.base import (
    AvailabilityResult,
    ConnectorAuthError,
    ConnectorError,
    ConnectorNotAuthorizedError,
    ConnectorTemporaryError,
    Credentials,
    MfaRequiredError,
)
from app.models import AvailabilityCheck, Watch, WholesalerAccount, utcnow
from app.security import decrypt_secret
from app.services.notifications import notify_back_in_stock
from app.statuses import Availability, is_definite, should_notify

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class GroupKey:
    pharmacy_id: int
    wholesaler_code: str
    account_id: int | None


def effective_interval(watch: Watch) -> int:
    """Fréquence réelle : jamais plus fréquente que ce qu'autorise le grossiste."""
    connector = get_connector(watch.wholesaler_code)
    minimum = connector.min_interval_minutes if connector else 120
    return max(watch.check_interval_minutes, minimum)


def due_watch_ids(db: Session, now: datetime | None = None) -> dict[GroupKey, list[int]]:
    now = now or utcnow()
    groups: dict[GroupKey, list[int]] = defaultdict(list)
    watches = db.scalars(select(Watch).where(Watch.check_interval_minutes > 0)).all()
    for watch in watches:
        connector = get_connector(watch.wholesaler_code)
        if connector is None or not connector.enabled:
            continue
        if watch.last_checked_at and watch.last_checked_at + timedelta(minutes=effective_interval(watch)) > now:
            continue
        groups[GroupKey(watch.pharmacy_id, watch.wholesaler_code, watch.wholesaler_account_id)].append(watch.id)
    return groups


def apply_result(db: Session, watch: Watch, result: AvailabilityResult, now: datetime,
                 error: str | None = None) -> AvailabilityCheck:
    """Enregistre une vérification et applique la règle d'alerte."""
    new = Availability(result.status)
    changed = watch.current_status != new.value
    back_in_stock = False

    if changed:
        watch.previous_status = watch.current_status
        watch.current_status = new.value
        watch.current_status_since = now
    watch.last_checked_at = now
    watch.last_quantity = result.quantity
    watch.is_demo = result.is_demo
    if result.order_url:
        watch.order_url = result.order_url

    if is_definite(new):
        previous_definite = watch.last_definite_status
        if should_notify(previous_definite, new):
            back_in_stock = True
            watch.last_back_in_stock_at = now
            notify_back_in_stock(db, watch, previous_definite, new.value, now)
        watch.last_definite_status = new.value

    check = AvailabilityCheck(
        watch_id=watch.id,
        pharmacy_id=watch.pharmacy_id,
        wholesaler_code=watch.wholesaler_code,
        checked_at=now,
        status=new.value,
        quantity=result.quantity,
        raw_label=result.raw_label,
        error=error,
        status_changed=changed,
        back_in_stock=back_in_stock,
        is_demo=result.is_demo,
    )
    db.add(check)
    return check


def _credentials(account: WholesalerAccount | None) -> Credentials | None:
    if account is None or account.username_encrypted is None or account.password_encrypted is None:
        return None
    # Déchiffrement uniquement en mémoire, le temps de la vérification.
    return Credentials(decrypt_secret(account.username_encrypted), decrypt_secret(account.password_encrypted))


def _mark_uncertain(db: Session, watches: list[Watch], message: str, now: datetime) -> None:
    for watch in watches:
        apply_result(
            db, watch,
            AvailabilityResult(watch.medication.cip13, Availability.A_CONFIRMER, raw_label=None,
                               is_demo=watch.is_demo),
            now, error=message,
        )


def run_checks(db: Session, watch_ids: list[int], final_attempt: bool = True, only_due: bool = False) -> int:
    """Vérifie un lot de surveillances d'une même pharmacie chez un même grossiste.

    Lève ConnectorTemporaryError si ce n'est pas la dernière tentative, pour que la tâche
    soit relancée plus tard. Renvoie le nombre de vérifications enregistrées.
    `only_due` ignore les surveillances déjà vérifiées entre-temps (évite les doublons).
    """
    now = utcnow()
    watches = db.scalars(
        select(Watch).options(joinedload(Watch.medication)).where(Watch.id.in_(watch_ids))
    ).unique().all()
    if only_due:
        watches = [
            w for w in watches
            if w.last_checked_at is None
            or w.last_checked_at + timedelta(minutes=effective_interval(w)) <= now
        ]
    if not watches:
        return 0
    keys = {(w.pharmacy_id, w.wholesaler_code, w.wholesaler_account_id) for w in watches}
    if len(keys) != 1:
        raise ValueError("Un lot doit concerner une seule pharmacie, un seul grossiste et un seul compte.")

    first = watches[0]
    connector = get_connector(first.wholesaler_code)
    if connector is None:
        _mark_uncertain(db, list(watches), "Connecteur inconnu", now)
        db.commit()
        return len(watches)

    account = db.get(WholesalerAccount, first.wholesaler_account_id) if first.wholesaler_account_id else None
    if account is not None and account.pharmacy_id != first.pharmacy_id:
        raise PermissionError("Compte grossiste d'une autre pharmacie")

    if connector.requires_credentials and (account is None or not account.is_active):
        _mark_uncertain(db, list(watches), "Aucun compte grossiste actif", now)
        db.commit()
        return len(watches)

    by_cip = {w.medication.cip13: w for w in watches}
    recorded = 0
    cips = list(by_cip)
    try:
        credentials = _credentials(account) if connector.requires_credentials else None
        for start in range(0, len(cips), connector.max_batch_size):
            batch = cips[start : start + connector.max_batch_size]
            results = connector.check_availability(credentials, batch)
            seen = set()
            for result in results:
                watch = by_cip.get(result.cip13)
                if watch is None:
                    continue
                apply_result(db, watch, result, now)
                seen.add(result.cip13)
                recorded += 1
            missing = [by_cip[c] for c in batch if c not in seen]
            _mark_uncertain(db, missing, "Pas de réponse du grossiste pour ce code", now)
            recorded += len(missing)
        if account is not None:
            account.last_success_at = now
            account.last_error = None
    except MfaRequiredError:
        msg = "Authentification multifacteur ou CAPTCHA demandé : vérification automatique impossible."
        _record_account_error(account, msg)
        _mark_uncertain(db, list(watches), msg, now)
        recorded = len(watches)
    except ConnectorAuthError:
        msg = "Identifiants refusés par le grossiste."
        _record_account_error(account, msg)
        _mark_uncertain(db, list(watches), msg, now)
        recorded = len(watches)
    except ConnectorNotAuthorizedError as exc:
        _mark_uncertain(db, list(watches), str(exc), now)
        recorded = len(watches)
    except ConnectorTemporaryError as exc:
        if not final_attempt:
            db.rollback()
            raise
        _mark_uncertain(db, list(watches), f"Grossiste indisponible : {exc}", now)
        recorded = len(watches)
    except ConnectorError as exc:
        log.warning("Erreur connecteur %s : %s", connector.code, type(exc).__name__)
        _mark_uncertain(db, list(watches), "Erreur du connecteur", now)
        recorded = len(watches)
    db.commit()
    return recorded


def _record_account_error(account: WholesalerAccount | None, message: str) -> None:
    if account is not None:
        account.last_error = message
