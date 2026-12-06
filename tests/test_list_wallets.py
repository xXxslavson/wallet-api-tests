from models.wallet import WalletOut, ValidationErrorResponse, HTTPErrorResponse
import pytest
import allure

pytestmark = [
    allure.epic("Wallets API"),
    allure.feature("Get wallet with filter"),
]

@allure.title("Получить кошелек, используя фильтр")
@pytest.mark.smoke
@pytest.mark.db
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