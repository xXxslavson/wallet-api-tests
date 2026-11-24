import requests

class WalletsClient:
    """Тонкая обёртка над HTTP API сервиса кошельков.

    Только транспорт: собирает URL, отправляет запрос, возвращает Response.
    Ничего не проверяет — проверки живут в тестах.
    """

    def __init__(self, base_url: str, timeout: float = 15):
        # base_url приходит СНАРУЖИ (из conftest), клиент сам env не читает:
        # так тот же клиент пойдёт и на локальный docker, и на стейдж
        # rstrip("/"): "http://host:8000/" + "/wallet" не превратится в "//wallet"
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        # Session переиспользует TCP-соединение между запросами (keep-alive)
        # и хранит общие настройки. Для CFS сюда один раз ляжет
        # self.session.headers["X-API-Key"] = api_key — и каждый запрос пойдёт с ключом
        self.session = requests.Session()

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        # единая точка для ВСЕХ запросов клиента. Сейчас тут только таймаут,
        # потом в одном месте добавятся логирование и шаги Allure.
        # **kwargs — все именованные аргументы (json=, params=...) пачкой.
        # setdefault ставит timeout, только если его НЕ передали явно:
        # тест при желании может переопределить
        kwargs.setdefault("timeout", self.timeout)
        return self.session.request(method, f"{self.base_url}{path}", **kwargs)

    def create_wallet(self, payload: dict) -> requests.Response:
        # payload целиком приходит снаружи, а не address=, network=...:
        # негативным тестам нужно слать и кривые типы, и неполные тела
        return self._request("POST", "/wallet", json=payload)

    def get_wallet(self, wallet_id: int) -> requests.Response:
        return self._request("GET", f"/wallet/{wallet_id}")

    def delete_wallet(self, wallet_id: int) -> requests.Response:
        return self._request("DELETE", f"/wallet/{wallet_id}")

    def list_wallets(self, network: str | None = None) -> requests.Response:
        return self._request("GET", "/wallets", params={"network": network})

    def close(self) -> None:
        self.session.close()