from dotenv import load_dotenv
import requests
from conftest import BASE_URL
from conftest import create_wallet

# Читает .env из текущей папки и кладёт пары в os.environ.
# Если переменная УЖЕ задана в окружении (в CI, через export), .env её НЕ перезапишет:
# так в CI можно подставить другие адреса, не трогая файл.
# Если файла .env нет, load_dotenv молча ничего не делает.
load_dotenv()

# Без fallback: забыл переменную — KeyError до первого теста.
# Защита от ловушки «тихо ушли в Homebrew-базу».



def test_create_wallet(unique_network, db):
    payload = {"address": "1", "network": unique_network, "balance": 1.1, "is_active": True}
    response = requests.post(
                    f"{BASE_URL}/wallet",
                    json=payload,
                    timeout=15
                )
    assert response.status_code == 201, response.text
    body = response.json()
    wallet_id = body.get("id")
    with db.cursor() as cur:
            # значение передаём вторым аргументом, а не через f-строку:
            # так psycopg2 экранирует его сам (ты так делал в KPI_loader)
        cur.execute("SELECT * FROM wallets  WHERE id = %s", (wallet_id,))
        wallet_db = cur.fetchone()
    assert wallet_db is not None, f"wallet {wallet_id} not found in DB"
    # теперь сверяем поля БД с тем, что мы ОТПРАВИЛИ (payload), а не с ответом API
    assert wallet_db["address"] == payload["address"]

def test_get_wallet(wallet):
    wallet_id = wallet["id"]
    response = requests.get(
                        f"{BASE_URL}/wallet/{wallet_id}",
                        timeout=15
                    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == wallet_id
    assert body["address"] == wallet["address"]

def test_get_invalid_wallet():
    response = requests.get(
                        f"{BASE_URL}/wallet/0",
                        timeout=15
                    )
    assert response.status_code == 404, response.text
    body = response.json()
    assert body["detail"] == "wallet not found"

def test_delete_wallet(wallet):
    wallet_id = wallet["id"]
    response = requests.delete(
                        f"{BASE_URL}/wallet/{wallet_id}",
                        timeout=15
                    )
    assert response.status_code == 200, response.text
    response = requests.delete(
                            f"{BASE_URL}/wallet/{wallet_id}",
                            timeout=15
                        )
    assert response.status_code == 404, response.text

def test_get_wallets_filter(unique_network):
    network = unique_network
    wal1 = create_wallet(network=network, address="1", balance=1.1)
    wal2 = create_wallet(network=network, address="2", balance=0.1)
    network_unique = f"{unique_network}_other"
    wal_unique = create_wallet(network=network_unique, address="3", balance=10)
    response = requests.get(
                        f"{BASE_URL}/wallets",
                        params={"network": unique_network},
                        timeout=15
                    )
    assert response.status_code == 200, response.text
    body = response.json()
        # множество id в ответе должно быть РОВНО этими двумя:
        # лишний кошелёк (из другой сети) или недостающий сломают равенство,
        # а порядок элементов не важен, потому что это множество
    assert {w["id"] for w in body} == {wal1["id"], wal2["id"]}

def test_create_invalid_wallet(unique_network):
    payload = {"address": "1", "network": unique_network, "balance": "abc", "is_active": True}
    response = requests.post(
                    f"{BASE_URL}/wallet",
                    json=payload,
                    timeout=15
                )
    assert response.status_code == 422, response.text