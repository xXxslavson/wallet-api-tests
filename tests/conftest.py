import os
import platform
import time
import uuid

import psycopg2
import pytest
import requests
from clients.wallets import WalletsClient
from dotenv import load_dotenv
from psycopg2.extras import RealDictCursor

load_dotenv()

DB_HOST = os.environ["DB_HOST"]
DB_PORT = os.environ["DB_PORT"]
DB_USER = os.environ["POSTGRES_USER"]
DB_PASSWORD = os.environ["POSTGRES_PASSWORD"]
DB_NAME = os.environ["POSTGRES_DB"]
BASE_URL = os.environ["BASE_URL"]


@pytest.fixture(scope="session")
def db():
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        cursor_factory=RealDictCursor,
    )
    # по умолчанию psycopg2 открывает транзакцию на первом же запросе и держит её
    # до commit(), а долгоживущее соединение с висящей транзакцией и DELETE
    # без commit() не применится. autocommit=True: каждый запрос применяется сразу
    conn.autocommit = True

    yield conn

    conn.close()


@pytest.fixture(scope="session", autouse=True)
def wait_for_api():
    """Ждёт готовности API перед первым тестом: контейнер мог ещё стартовать."""
    # monotonic, а не time.time(): не прыгает при смене системного времени
    deadline = time.monotonic() + 30
    last_error = None

    while time.monotonic() < deadline:
        try:
            # /wallets ходит в базу, поэтому проверяет сразу api И db.
            # Голый "/" проверил бы только, что жив uvicorn.
            response = requests.get(f"{BASE_URL}/wallets", timeout=2)
            if response.status_code == 200:
                return
            last_error = f"status {response.status_code}"
        except requests.RequestException as e:
            # refused, reset, таймауты — сервис ещё поднимается
            last_error = e
        time.sleep(1)

    # pytest.exit останавливает всю сессию одним понятным сообщением,
    # а не одинаковыми ConnectionError в каждом тесте
    pytest.exit(f"API не готов за 30 с ({BASE_URL}): {last_error}", returncode=1)


@pytest.fixture
def unique_network(db):
    """Уникальная сеть на тест; в teardown удаляет всё, что создано в ней."""
    network = f"net_{uuid.uuid4().hex[:8]}"

    yield network

    with db.cursor() as cur:
        # LIKE с %: и сама сеть, и производные от неё (например, f"{network}_other")
        cur.execute("DELETE FROM wallets WHERE network LIKE %s", (network + "%",))


@pytest.fixture(scope="session")
def client():
    wallets_client = WalletsClient(BASE_URL)
    yield wallets_client
    wallets_client.close()


@pytest.fixture
def make_wallet(client):
    """Фабрика: создаёт кошелёк через API. Это подготовка данных, а не проверка."""

    def _make(network, **overrides):
        payload = {
            "address": "1",
            "network": network,
            "balance": 1.1,
            "is_active": True,
            **overrides,  # последним: переданное тестом перезаписывает дефолты
        }
        response = client.create_wallet(payload)
        assert response.status_code == 201, f"не смог создать кошелёк: {response.text}"
        return response.json()

    return _make


@pytest.fixture
def wallet(make_wallet, unique_network):
    return make_wallet(unique_network)


@pytest.fixture
def created_ids(db):
    """Тест кладёт сюда id созданного; teardown удаляет ровно их при любом исходе."""
    ids = []
    yield ids

    with db.cursor() as cur:
        # psycopg2 превращает Python-список в массив Postgres
        cur.execute("DELETE FROM wallets WHERE id = ANY(%s)", (ids,))


@pytest.fixture
def insert_wallet(db, created_ids):
    # Фабрика: создаёт кошелёк НАПРЯМУЮ в БД, минуя API.
    # Нужна, когда тестируем чтение (GET) и не хотим зависеть от POST.

    def _insert(network, **overrides):
        payload = {
            "address": "1",
            "network": network,
            "balance": 1.1,
            "is_active": True,
            **overrides,
        }
        with db.cursor() as cur:
            cur.execute(
                """
                INSERT INTO wallets (address, network, balance, is_active)
                VALUES (%(address)s, %(network)s, %(balance)s, %(is_active)s)
                RETURNING *
                """,
                # %(имя)s берёт значение из словаря по ключу — передаём payload целиком.
                # psycopg2 сам экранирует значения, а None превратит в NULL
                payload,
            )
            # RETURNING * — вся вставленная строка; RealDictCursor отдаёт её как dict:
            # {"id": 57, "address": "1", "network": "...", "balance": 1.1, "is_active": True}
            row = cur.fetchone()

        # регистрируем на уборку: created_ids удалит строку в teardown при любом исходе теста
        created_ids.append(row["id"])
        return row

    return _insert


def pytest_collection_modifyitems(items):
    """Маркер db — каждому тесту, которому нужна БД, в том числе через фикстуры."""
    # item.fixturenames — все фикстуры теста, включая зависимости зависимостей
    for item in items:
        if "db" in item.fixturenames:
            item.add_marker(pytest.mark.db)


def pytest_sessionfinish(session):
    """Пишет environment.properties для блока Environment в отчёте Allure.

    Хук вызывается в конце сессии, то есть после --clean-alluredir: файл не сотрётся.
    """
    # allure_report_dir — внутреннее имя (dest) опции --alluredir
    results_dir = session.config.getoption("allure_report_dir", default=None)
    if not results_dir:
        return  # запуск без --alluredir

    env = {
        "BASE_URL": BASE_URL,
        "Python": platform.python_version(),
        "Commit": os.getenv("CI_COMMIT_SHORT_SHA")
        or os.getenv("GITHUB_SHA", "local")[:8],
        "Branch": os.getenv("CI_COMMIT_REF_NAME")
        or os.getenv("GITHUB_REF_NAME", "local"),
        # без паролей и ключей: отчёт может стать публичным
    }
    with open(os.path.join(results_dir, "environment.properties"), "w") as f:
        f.writelines(f"{key}={value}\n" for key, value in env.items())
