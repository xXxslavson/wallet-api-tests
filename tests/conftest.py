import os
import time
import uuid

import psycopg2
import pytest
import requests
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
        cursor_factory=RealDictCursor
    )
    # по умолчанию psycopg2 открывает транзакцию на первом же запросе и держит её
    # до commit(), а долгоживущее соединение с висящей транзакцией и DELETE
    # без commit() не применится. autocommit=True: каждый запрос применяется сразу
    conn.autocommit = True

    yield conn

    conn.close()  # закрываем один раз, когда прогон закончился

@pytest.fixture(scope="session", autouse=True)  # autouse: сработает перед всеми тестами без явного запроса
def wait_for_api():
    # monotonic() — часы, которые не прыгают при смене системного времени;
    # для замера интервалов использовать нужно их, а не time.time()
    deadline = time.monotonic() + 30
    last_error = None

    while time.monotonic() < deadline:
        try:
            # /wallets ходит в базу, поэтому проверяет сразу api И db.
            # Голый "/" проверил бы только, что жив uvicorn.
            response = requests.get(f"{BASE_URL}/wallets", timeout=2)
            if response.status_code == 200:
                return                      # готово, тесты стартуют
            last_error = f"status {response.status_code}"
        except requests.ConnectionError as e:   # не слушает или reset при старте
            last_error = e
        time.sleep(1)

    # pytest.exit останавливает ВСЮ сессию с одним понятным сообщением
    # вместо шести одинаковых ConnectionError в каждом тесте
    pytest.exit(f"API не готов за 30 с ({BASE_URL}): {last_error}", returncode=1)

@pytest.fixture
def unique_network(db):
    # function-фикстура может зависеть от session-фикстуры (db), а наоборот нельзя:
    # долгоживущая фикстура не может зависеть от короткоживущей
    network = f"net_{uuid.uuid4().hex[:8]}"

    yield network

    # teardown: чистим всё, что тест создал в своей сети, любым способом
    with db.cursor() as cur:
        # значение передаём вторым аргументом, а не через f-строку:
        # LIKE с % на конце: удаляем и саму сеть, и всё, что начинается с её имени
        cur.execute("DELETE FROM wallets WHERE network LIKE %s", (network + "%",))

@pytest.fixture
def wallet(unique_network):
    return create_wallet(unique_network)

def create_wallet(network, address="1", balance=1.1):
    # обычная функция на уровне модуля: вызывай сколько угодно раз и с разными аргументами
    response = requests.post(
        f"{BASE_URL}/wallet",
        json={"address": address, "network": network,
              "balance": balance, "is_active": True},
        timeout=15,
    )
    response.raise_for_status()  # упадёт тут, а не на KeyError три строки ниже
    return response.json()