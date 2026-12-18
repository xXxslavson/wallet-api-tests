import json

import allure
import requests


class WalletsClient:
    """Тонкая обёртка над HTTP API сервиса кошельков.

    Только транспорт: собирает URL, отправляет запрос, возвращает Response.
    Ничего не проверяет — проверки живут в тестах.
    """

    def __init__(self, base_url: str, timeout: float = 15):
        # base_url передаётся снаружи, клиент сам env не читает:
        # тот же клиент работает и с локальным docker, и со стендом.
        # rstrip — чтобы при склейке с path не получился двойной слэш
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        # Session переиспользует соединение (keep-alive) и хранит общие заголовки —
        # например, ключ авторизации задаётся один раз на клиента
        self.session = requests.Session()

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        # Единая точка всех запросов: таймаут по умолчанию и шаги/вложения Allure.
        # setdefault не перезаписывает timeout, если тест передал свой
        kwargs.setdefault("timeout", self.timeout)
        url = f"{self.base_url}{path}"
        with allure.step(f"{method} {path}"):
            if "json" in kwargs:
                allure.attach(
                    # ensure_ascii=False — кириллица как есть, а не \u0430\u0434...
                    json.dumps(kwargs["json"], ensure_ascii=False, indent=2),
                    name="request body",
                    attachment_type=allure.attachment_type.JSON,
                )
            response = self.session.request(method, url, **kwargs)
            allure.attach(
                response.url,  # итоговый адрес с query-строкой — то, что реально ушло
                name="request url",
                attachment_type=allure.attachment_type.TEXT,
            )
            allure.attach(
                response.text,
                name=f"response {response.status_code}",
                attachment_type=allure.attachment_type.JSON,
            )
        return response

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
