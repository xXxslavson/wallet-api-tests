from models.wallet import WalletOut, ValidationErrorResponse, HTTPErrorResponse
import pytest

MISSING = object()

@pytest.mark.parametrize("overrides", [
    pytest.param({}, id="typical"),                  # ничего не меняем — типичный случай
    pytest.param({"balance": 0}, id="balance-zero"),
    pytest.param({"address": "a"}, id="1-symbol-address"),
    pytest.param({"network": "ab"}, id="2-char-network"),
    pytest.param({"address": "a"*128}, id="128-symbol-address"),
])
def test_create_wallet(client, created_ids, unique_network, db, overrides):
    payload = {"address": "1", "network": unique_network, "balance": 1.1, "is_active": True, **overrides}
    response = client.create_wallet(payload)
    assert response.status_code == 201, response.text
    body = response.json()
    created_ids.append(body["id"])
    created = WalletOut.model_validate(body)
    wallet_id = created.id
    with db.cursor() as cur:
        cur.execute("SELECT * FROM wallets WHERE id = %s", (wallet_id,))
        wallet_db = cur.fetchone()
    assert wallet_db is not None, f"wallet {wallet_id} not found in DB"
    # теперь сверяем поля БД с тем, что мы ОТПРАВИЛИ (payload), а не с ответом API
    db_fields = {key: wallet_db[key] for key in payload}
    assert db_fields == payload, f"БД: {db_fields}, отправляли: {payload}"

def test_get_wallet(client, wallet):
    wallet_id = wallet["id"]
    response = client.get_wallet(wallet_id)
    assert response.status_code == 200, response.text
    body = response.json()
    actual = WalletOut.model_validate(body)
    expected = WalletOut.model_validate(wallet)
    assert actual == expected

@pytest.mark.xfail(
    reason="БД допускает NULL в balance, модель ответа API — нет: GET отдаёт 500. "
           "Ожидаемое поведение не определено — вопрос команде",
    strict=True,
)
def test_get_wallet_with_null_balance(client, insert_wallet, unique_network):
    inserted = insert_wallet(unique_network, balance=None)   # NULL в базе
    response = client.get_wallet(inserted["id"])
    assert response.status_code == 200, response.text
    body = response.json()
    actual = WalletOut.model_validate(body)
    expected = WalletOut.model_validate(inserted)
    assert actual == expected

def test_get_invalid_wallet(client):
    wallet_id = 0
    response = client.get_wallet(wallet_id)
    assert response.status_code == 404, response.text
    body = response.json()
    err = HTTPErrorResponse.model_validate(body)
    assert err.detail == "wallet not found"
    
def test_delete_wallet(db, client, wallet):
    wallet_id = wallet["id"]
    response = client.delete_wallet(wallet_id)
    assert response.status_code == 200, response.text
    response = client.delete_wallet(wallet_id)
    assert response.status_code == 404, response.text
    body = response.json()
    err = HTTPErrorResponse.model_validate(body)
    assert err.detail == "wallet not found"
    with db.cursor() as cur:
            cur.execute("SELECT * FROM wallets WHERE id = %s", (wallet_id,))
            wallet_db = cur.fetchone()
    assert wallet_db is None, f"wallet {wallet_id} found in DB"
    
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

@pytest.mark.parametrize((
    "field", "value", "error_type"),
    [pytest.param("balance", -0.01, "greater_than_equal", id="balance-negative"),
    pytest.param("balance", "abc", "float_parsing", id="balance-not-number"),
    pytest.param("address", MISSING, "missing", id="missing-address"),
    pytest.param("address", "a"*129, "string_too_long", id="address-too-long"),
    pytest.param("network", "a", "string_pattern_mismatch", id="invalid-network"),
    pytest.param("address", "", "string_too_short", id="address-too-short"),
    pytest.param("network", "bad!net", "string_pattern_mismatch", id="network-forbidden-char"),
    ]
)
def test_create_invalid_wallet(db, client, unique_network, field, value, error_type):
    payload = {"address": "1", "network": unique_network, "balance": 1.1, "is_active": True}
    if value is MISSING:
        del payload[field]
    else:
        payload[field] = value
    response = client.create_wallet(payload)
    assert response.status_code == 422, response.text
    error = ValidationErrorResponse.model_validate(response.json())
    assert len(error.detail) == 1, response.text
    assert error.detail[0].loc == ["body", field], response.text
    assert error.detail[0].type == error_type, response.text
    with db.cursor() as cur:
        cur.execute("SELECT count(*) from wallets WHERE network = %s", (payload["network"],))
        rows_count = cur.fetchone()["count"]
    assert rows_count == 0, f"после 422 в БД появилось строк: {rows_count} (network={payload['network']})"

def test_get_wallet_from_db(client, insert_wallet, unique_network):
    inserted = insert_wallet(unique_network, address="xmr_addr", balance=42.5)
    response = client.get_wallet(inserted["id"])
    assert response.status_code == 200, response.text
    body = response.json()
    actual = WalletOut.model_validate(body)
    expected = WalletOut.model_validate(inserted)
    assert actual == expected
