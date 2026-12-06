from models.wallet import HTTPErrorResponse
import pytest
import allure

pytestmark = [
    allure.epic("Wallets API"),
    allure.feature("Delete wallet"),
]

@allure.title("Удаление кошелька")
@pytest.mark.smoke
@pytest.mark.db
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