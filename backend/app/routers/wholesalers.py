from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.connectors import all_connectors, get_connector
from app.deps import DB, CurrentUser
from app.models import Watch, WholesalerAccount
from app.schemas import (
    WholesalerAccountIn,
    WholesalerAccountOut,
    WholesalerAccountUpdateIn,
    WholesalerOut,
)
from app.security import encrypt_secret

router = APIRouter(prefix="/api/wholesalers", tags=["grossistes"])


def account_out(account: WholesalerAccount) -> WholesalerAccountOut:
    return WholesalerAccountOut(
        id=account.id,
        wholesaler_code=account.wholesaler_code,
        label=account.label,
        has_credentials=account.username_encrypted is not None and account.password_encrypted is not None,
        is_active=account.is_active,
        last_success_at=account.last_success_at,
        last_error=account.last_error,
    )


def get_own_account(db, user, account_id: int) -> WholesalerAccount:
    account = db.get(WholesalerAccount, account_id)
    if account is None or account.pharmacy_id != user.pharmacy_id:
        raise HTTPException(404, "Compte grossiste introuvable.")
    return account


@router.get("", response_model=list[WholesalerOut])
def list_wholesalers(user: CurrentUser) -> list[WholesalerOut]:
    return [WholesalerOut(**c.info()) for c in all_connectors()]


@router.get("/accounts", response_model=list[WholesalerAccountOut])
def list_accounts(db: DB, user: CurrentUser) -> list[WholesalerAccountOut]:
    accounts = db.scalars(select(WholesalerAccount).where(
        WholesalerAccount.pharmacy_id == user.pharmacy_id).order_by(WholesalerAccount.id)).all()
    return [account_out(a) for a in accounts]


@router.post("/accounts", response_model=WholesalerAccountOut, status_code=201)
def create_account(data: WholesalerAccountIn, db: DB, user: CurrentUser) -> WholesalerAccountOut:
    connector = get_connector(data.wholesaler_code)
    if connector is None:
        raise HTTPException(400, "Grossiste inconnu.")
    if connector.requires_credentials and not (data.username and data.password):
        raise HTTPException(400, "Identifiant et mot de passe requis pour ce grossiste.")
    account = WholesalerAccount(
        pharmacy_id=user.pharmacy_id,
        wholesaler_code=data.wholesaler_code,
        label=data.label.strip() or connector.name,
        username_encrypted=encrypt_secret(data.username) if data.username else None,
        password_encrypted=encrypt_secret(data.password) if data.password else None,
    )
    db.add(account)
    db.flush()
    # Rattache les surveillances de ce grossiste qui n'ont pas encore de compte.
    for watch in db.scalars(select(Watch).where(
            Watch.pharmacy_id == user.pharmacy_id,
            Watch.wholesaler_code == data.wholesaler_code,
            Watch.wholesaler_account_id.is_(None))).all():
        watch.wholesaler_account_id = account.id
    db.commit()
    return account_out(account)


@router.patch("/accounts/{account_id}", response_model=WholesalerAccountOut)
def update_account(account_id: int, data: WholesalerAccountUpdateIn, db: DB, user: CurrentUser) -> WholesalerAccountOut:
    account = get_own_account(db, user, account_id)
    if data.label is not None:
        account.label = data.label.strip()
    if data.username:
        account.username_encrypted = encrypt_secret(data.username)
    if data.password:
        account.password_encrypted = encrypt_secret(data.password)
    if data.is_active is not None:
        account.is_active = data.is_active
    if data.username or data.password:
        account.last_error = None
    db.commit()
    return account_out(account)


@router.delete("/accounts/{account_id}", status_code=204)
def delete_account(account_id: int, db: DB, user: CurrentUser) -> None:
    account = get_own_account(db, user, account_id)
    db.delete(account)
    db.commit()
