import os

from sqlalchemy import Boolean, Column, Float, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Без значения по умолчанию: если переменная не задана, сервис падает при старте,
# а не подключается молча к какой-нибудь локальной базе
DATABASE_URL = os.environ["DATABASE_URL"]

# engine — пул соединений, один на всё приложение
engine = create_engine(DATABASE_URL)

Base = declarative_base()

# фабрика сессий: новая сессия на каждый запрос (см. get_db в main.py)
SessionLocal = sessionmaker(bind=engine)


class WalletORM(Base):
    __tablename__ = "wallets"

    id = Column(Integer, primary_key=True, index=True)
    address = Column(String, nullable=False)
    network = Column(String, nullable=False)
    balance = Column(Float, default=0.0)
    is_active = Column(Boolean, default=True)


# Создаёт таблицы, если их нет. В реальном сервисе вместо этого —
# миграции (Alembic, Liquibase)
Base.metadata.create_all(bind=engine)
