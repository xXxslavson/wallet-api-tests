import allure
import pytest
from models.wallet import ValidationErrorResponse, WalletOut

pytestmark = [
    allure.epic("Wallets API"),
    allure.feature("Create wallet"),
]


class _Missing:
    """Маркер «поле отсутствует в payload» (не путать с None = null)."""

    def __repr__(self) -> str:
        # читаемое значение параметра в отчётах pytest и Allure
        return "<MISSING>"


MISSING = _Missing()  # сравнивать через is


@allure.title("Создание кошелька с валидными данными")
@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param({}, id="typical", marks=pytest.mark.smoke),
        pytest.param({"balance": 0}, id="balance-zero"),
        pytest.param({"address": "a"}, id="1-symbol-address"),
        pytest.param({"network": "ab"}, id="2-char-network"),
        pytest.param({"address": "a" * 128}, id="128-symbol-address"),
    ],
)
def test_create_wallet(client, created_ids, unique_network, db, overrides):
    payload = {
        "address": "1",
        "network": unique_network,
        "balance": 1.1,
        "is_active": True,
        **overrides,
    }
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
    # сверяем БД с отправленным payload, а не с ответом API
    db_fields = {key: wallet_db[key] for key in payload}
    assert db_fields == payload, f"БД: {db_fields}, отправляли: {payload}"


@pytest.mark.parametrize(
    ("field", "value", "error_type"),
    [
        pytest.param("balance", -0.01, "greater_than_equal", id="balance-negative"),
        pytest.param("balance", "abc", "float_parsing", id="balance-not-number"),
        pytest.param("address", MISSING, "missing", id="missing-address"),
        pytest.param("address", "a" * 129, "string_too_long", id="address-too-long"),
        pytest.param("network", "a", "string_pattern_mismatch", id="network-too-short"),
        pytest.param("address", "", "string_too_short", id="address-too-short"),
        pytest.param(
            "network", "bad!net", "string_pattern_mismatch", id="network-forbidden-char"
        ),
    ],
)
@allure.title("Отклонение при создании: {field} = {value!r} → {error_type}")
def test_create_invalid_wallet(db, client, unique_network, field, value, error_type):
    payload = {
        "address": "1",
        "network": unique_network,
        "balance": 1.1,
        "is_active": True,
    }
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
        cur.execute(
            "SELECT count(*) FROM wallets WHERE network = %s", (payload["network"],)
        )
        rows_count = cur.fetchone()["count"]
    assert rows_count == 0, (
        f"после 422 в БД появилось строк: {rows_count} (network={payload['network']})"
    )
