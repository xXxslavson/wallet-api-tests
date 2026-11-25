from models.wallet import WalletOut, ValidationErrorResponse, HTTPErrorResponse

def test_create_wallet(client, unique_network, db):
    payload = {"address": "1", "network": unique_network, "balance": 1.1, "is_active": True}
    response = client.create_wallet(payload)
    assert response.status_code == 201, response.text
    body = response.json()
    wallet = WalletOut.model_validate(body)
    wallet_id = wallet.id
    with db.cursor() as cur:
        cur.execute("SELECT * FROM wallets WHERE id = %s", (wallet_id,))
        wallet_db = cur.fetchone()
    assert wallet_db is not None, f"wallet {wallet_id} not found in DB"
    # теперь сверяем поля БД с тем, что мы ОТПРАВИЛИ (payload), а не с ответом API
    assert wallet_db["address"] == payload["address"]

def test_get_wallet(client, wallet):
    wallet_id = wallet["id"]
    response = client.get_wallet(wallet_id)
    assert response.status_code == 200, response.text
    body = response.json()
    actual = WalletOut.model_validate(body)
    expected = WalletOut.model_validate(wallet)
    assert actual == expected

def test_get_invalid_wallet(client):
    wallet_id = 0
    response = client.get_wallet(wallet_id)
    assert response.status_code == 404, response.text
    body = response.json()
    err = HTTPErrorResponse.model_validate(body)
    assert err.detail == "wallet not found"
    

def test_delete_wallet(client, wallet):
    wallet_id = wallet["id"]
    response = client.delete_wallet(wallet_id)
    assert response.status_code == 200, response.text
    response = client.delete_wallet(wallet_id)
    assert response.status_code == 404, response.text
    body = response.json()
    err = HTTPErrorResponse.model_validate(body)
    assert err.detail == "wallet not found"
    
def test_get_wallets_filter(client, make_wallet, unique_network):
    network = unique_network
    wal1 = make_wallet(network=network, address="1", balance=1.1)
    wal2 = make_wallet(network=network, address="2", balance=0.1)
    make_wallet(f"{unique_network}_other", address="3")
    response = client.list_wallets(network=network)
    assert response.status_code == 200, response.text
    wallets = [WalletOut.model_validate(w) for w in response.json()]
    # множество id в ответе должно быть РОВНО этими двумя:
    # лишний кошелёк (из другой сети) или недостающий сломают равенство,
    # а порядок элементов не важен, потому что это множество
    assert {w.id for w in wallets} == {wal1["id"], wal2["id"]}

def test_create_invalid_wallet(client, unique_network):
    payload = {"address": "1", "network": unique_network, "balance": "abc", "is_active": True}
    response = client.create_wallet(payload)
    assert response.status_code == 422, response.text
    error = ValidationErrorResponse.model_validate(response.json())
    # ошибок может быть несколько, и порядок не гарантирован —
    # поэтому не detail[0], а «есть ли среди них ошибка про balance»
    assert any(e.loc == ["body", "balance"] for e in error.detail), response.text