# database.py
from os import getenv

from sqlalchemy import Boolean, Column, Float, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# строка подключения: диалект+драйвер://пользователь:пароль@хост:порт/имя_бд
# на локальной инсталляции brew обычно пользователь = твой системный юзер, без пароля

DATABASE_URL = getenv(
    "DATABASE_URL", "postgresql+psycopg2://vyacheslavkoloskov@localhost:5432/wallets_db"
)

# DATABASE_URL = "postgresql+psycopg2://vyacheslavkoloskov@localhost:5432/wallets_db" - старый вариант

# engine — это не само соединение, а "фабрика соединений" + пул соединений,
# создаётся один раз на всё приложение
engine = create_engine(DATABASE_URL)

# declarative_base() — базовый класс, от которого наследуются все твои модели-таблицы;
# SQLAlchemy через него узнаёт, какие классы вообще нужно превращать в SQL-таблицы
Base = declarative_base()

# sessionmaker — фабрика сессий; сессия = "рабочая переписка" с БД на время одного запроса
# (открыли, что-то сделали, закрыли) — session НЕ создаётся один раз глобально,
# в отличие от engine
SessionLocal = sessionmaker(bind=engine)


class WalletORM(Base):
    __tablename__ = "wallets"  # имя таблицы в самой Postgres

    # Column(..., primary_key=True) — аналог PRIMARY KEY в SQL,
    # автоинкремент id вместо твоего захардкоженного "1"
    id = Column(Integer, primary_key=True, index=True)
    address = Column(String, nullable=False)
    network = Column(String, nullable=False)
    balance = Column(Float, default=0.0)
    is_active = Column(Boolean, default=True)


# создаёт таблицы в реальной БД по описанным выше моделям,
# если их там ещё нет (в проде так не делают — там Alembic-миграции,
# но для учебного проекта достаточно)
Base.metadata.create_all(bind=engine)
