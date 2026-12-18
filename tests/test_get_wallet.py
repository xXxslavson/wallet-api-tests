import allure
import pytest
from models.wallet import HTTPErrorResponse, WalletOut

pytestmark = [
    allure.epic("Wallets API"),
    allure.feature("Get wallet"),
]


@allure.title("Получение кошелька по id")
@pytest.mark.smoke
def test_get_wallet(client, wallet):
    wallet_id = wallet["id"]
    response = client.get_wallet(wallet_id)
    assert response.status_code == 200, response.text
    body = response.json()
    actual = WalletOut.model_validate(body)
    expected = WalletOut.model_validate(wallet)
    assert actual == expected


@allure.title("Чтение кошелька, созданного напрямую в БД")
def test_get_wallet_from_db(client, insert_wallet, unique_network):
    inserted = insert_wallet(unique_network, address="xmr_addr", balance=42.5)
    response = client.get_wallet(inserted["id"])
    assert response.status_code == 200, response.text
    body = response.json()
    actual = WalletOut.model_validate(body)
    expected = WalletOut.model_validate(inserted)
    assert actual == expected


@allure.title("Чтение кошелька с balance = NULL в БД")
@pytest.mark.xfail(
    reason="БД допускает NULL в balance, модель ответа API — нет: GET отдаёт 500. "
    "Ожидаемое поведение не определено — вопрос команде",
    strict=True,
)
def test_get_wallet_with_null_balance(client, insert_wallet, unique_network):
    inserted = insert_wallet(unique_network, balance=None)  # NULL в базе
    response = client.get_wallet(inserted["id"])
    assert response.status_code == 200, response.text
    body = response.json()
    actual = WalletOut.model_validate(body)
    expected = WalletOut.model_validate(inserted)
    assert actual == expected


@allure.title("Запрос несуществующего кошелька → 404")
def test_get_invalid_wallet(client):
    wallet_id = 0
    response = client.get_wallet(wallet_id)
    assert response.status_code == 404, response.text
    body = response.json()
    err = HTTPErrorResponse.model_validate(body)
    assert err.detail == "wallet not found"
