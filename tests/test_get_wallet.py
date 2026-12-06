from models.wallet import WalletOut, HTTPErrorResponse
import pytest
import allure

pytestmark = [
    allure.epic("Wallets API"),
    allure.feature("Get wallet"),
]

@allure.title("Получить кошелек")
@pytest.mark.smoke
@pytest.mark.db
def test_get_wallet(client, wallet):
    wallet_id = wallet["id"]
    response = client.get_wallet(wallet_id)
    assert response.status_code == 200, response.text
    body = response.json()
    actual = WalletOut.model_validate(body)
    expected = WalletOut.model_validate(wallet)
    assert actual == expected

@allure.title("Проверка записи кошелька в БД")
@pytest.mark.db
def test_get_wallet_from_db(client, insert_wallet, unique_network):
    inserted = insert_wallet(unique_network, address="xmr_addr", balance=42.5)
    response = client.get_wallet(inserted["id"])
    assert response.status_code == 200, response.text
    body = response.json()
    actual = WalletOut.model_validate(body)
    expected = WalletOut.model_validate(inserted)
    assert actual == expected

@allure.title("Проверка записи кошелька с нулевым балансом")
@pytest.mark.xfail(
    reason="БД допускает NULL в balance, модель ответа API — нет: GET отдаёт 500. "
           "Ожидаемое поведение не определено — вопрос команде",
    strict=True,
)
@pytest.mark.db
def test_get_wallet_with_null_balance(client, insert_wallet, unique_network):
    inserted = insert_wallet(unique_network, balance=None)   # NULL в базе
    response = client.get_wallet(inserted["id"])
    assert response.status_code == 200, response.text
    body = response.json()
    actual = WalletOut.model_validate(body)
    expected = WalletOut.model_validate(inserted)
    assert actual == expected

@allure.title("Получить несуществующий кошелек")
def test_get_invalid_wallet(client):
    wallet_id = 0
    response = client.get_wallet(wallet_id)
    assert response.status_code == 404, response.text
    body = response.json()
    err = HTTPErrorResponse.model_validate(body)
    assert err.detail == "wallet not found"