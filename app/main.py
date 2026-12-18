from typing import Annotated

from database import SessionLocal, WalletORM
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

app = FastAPI()


class Wallet(BaseModel):
    """Тело запроса POST /wallet."""

    address: str = Field(min_length=1, max_length=128)
    # латиница, цифры и подчёркивание, 2–32 символа
    network: str = Field(pattern=r"^[A-Za-z0-9_]{2,32}$")
    balance: float = Field(default=0.0, ge=0)
    is_active: bool = True


class WalletOut(Wallet):
    id: int
    # позволяет строить модель из ORM-объекта, а не только из dict
    model_config = ConfigDict(from_attributes=True)


def get_db():
    """Сессия БД на один запрос: закрывается после ответа, даже при исключении."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Зависимость в аннотации (Annotated), а не в значении по умолчанию —
# рекомендуемый стиль FastAPI; псевдоним переиспользуется во всех эндпоинтах
DbSession = Annotated[Session, Depends(get_db)]


@app.get("/")
def root():
    return {"status": "ok"}


@app.post("/wallet", response_model=WalletOut, status_code=201)
def create_wallet(wallet: Wallet, db: DbSession):
    new_wallet = WalletORM(**wallet.model_dump())
    db.add(new_wallet)
    db.commit()
    db.refresh(new_wallet)
    return new_wallet


@app.get("/wallet/{wallet_id}", response_model=WalletOut)
def get_wallet(wallet_id: int, db: DbSession):
    wallet = db.query(WalletORM).filter(WalletORM.id == wallet_id).first()
    if wallet is None:
        raise HTTPException(status_code=404, detail="wallet not found")
    return wallet


@app.get("/wallets", response_model=list[WalletOut])
def get_all_wallets(db: DbSession, network: str | None = None):

    if network is not None:
        return db.query(WalletORM).filter(WalletORM.network == network).all()

    else:
        return db.query(WalletORM).all()


@app.delete("/wallet/{wallet_id}", response_model=WalletOut)
def delete_wallet(wallet_id: int, db: DbSession):
    wallet = db.query(WalletORM).filter(WalletORM.id == wallet_id).first()
    if wallet is None:
        raise HTTPException(status_code=404, detail="wallet not found")
    db.delete(wallet)
    db.commit()

    return wallet
