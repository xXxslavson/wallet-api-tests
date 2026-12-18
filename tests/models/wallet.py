from typing import Any

from pydantic import BaseModel, ConfigDict


class WalletOut(BaseModel):
    """Ожидаемая форма кошелька в ответах API.

    Описана независимо от модели сервиса: тест сверяет ответ с контрактом,
    а не с текущей реализацией.
    """

    model_config = ConfigDict(strict=True, extra="forbid")

    id: int
    address: str
    network: str
    balance: float
    is_active: bool


class HTTPErrorResponse(BaseModel):
    """Ошибка, выброшенная через HTTPException: {"detail": "<текст>"}."""

    model_config = ConfigDict(strict=True, extra="forbid")

    detail: str


class ValidationErrorItem(BaseModel):
    """Одна ошибка валидации из ответа 422."""

    model_config = ConfigDict(strict=True, extra="forbid")

    type: str
    # loc — «адрес» проблемы: откуда ("body", "query", "path") и какое поле.
    # Бывают и числа: ошибка в 3-м элементе списка → ["body", "items", 2].
    loc: list[str | int]
    msg: str
    # input — то, что прислал клиент: -1, "abc", null, объект... Тип заранее не известен.
    input: Any
    # ctx есть только у ошибок ограничений (например, ge=0 → {"ge": 0.0});
    # необязательный, иначе extra="forbid" уронит модель на таких ошибках
    ctx: dict | None = None


class ValidationErrorResponse(BaseModel):
    """Ответ 422 от FastAPI: {"detail": [<ошибка>, <ошибка>, ...]}."""

    model_config = ConfigDict(strict=True, extra="forbid")

    detail: list[ValidationErrorItem]
