from typing import Annotated

from database import SessionLocal, WalletORM
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

app = FastAPI()


# описываем форму тела запроса для POST /wallet:
# какие поля обязательны, какие есть значения по умолчанию, какие типы
# комментарий для задания 5
class Wallet(BaseModel):
     # обязательное поле, тип str, длина от 1 до 128 вкл.
    address: str = Field(
        min_length=1, max_length=128
    ) 
    # обязательное поле, тип str
    network: str = Field(pattern=r"^[A-Za-z0-9_]{2,32}$")  
    # необязательное — если не передали, будет 0.0
    balance: float = Field(
        default=0.0, ge=0
    )  
    # необязательное — по умолчанию True
    is_active: bool = True  

class WalletOut(Wallet):
    id: int
    # разрешает строить Pydantic-объект из атрибутов ORM-объекта,
    # а не только из dict (по умолчанию Pydantic ждёт именно dict)
    model_config = ConfigDict(from_attributes=True)


def get_db():
    db = SessionLocal()  # открыли сессию
    try:
        yield db  # "отдаём" сессию наружу, в тело эндпоинта
    finally:
        db.close()  # закрываем сессию после того, как эндпоинт отработал,
        # даже если внутри было исключение


# псевдоним типа: «сессия БД, полученная через get_db».
# Объявляешь один раз — используешь во всех четырёх эндпоинтах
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
    # ищем кошелёк по id в нашей "фейковой БД"
    wallet = db.query(WalletORM).filter(WalletORM.id == wallet_id).first()

    if wallet is None:
        # raise (а не return!) — это прерывает выполнение функции
        # и заставляет FastAPI вернуть клиенту именно этот статус-код и тело
        raise HTTPException(status_code=404, detail="wallet not found")

    # если дошли сюда — кошелёк найден, возвращаем как обычно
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
        # raise (а не return!) — это прерывает выполнение функции
        # и заставляет FastAPI вернуть клиенту именно этот статус-код и тело
        raise HTTPException(status_code=404, detail="wallet not found")
    db.delete(wallet)
    db.commit()

    return wallet
