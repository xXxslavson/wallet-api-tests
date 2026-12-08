from typing import Any

from pydantic import BaseModel, ConfigDict


class WalletOut(BaseModel):
    """Ожидаемая форма кошелька в ответах API."""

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
    # str | int — «строка ИЛИ число»
    loc: list[str | int]
    msg: str
    # input — то, что прислал клиент: -1, "abc", null, объект... Тип заранее не известен.
    # Any — «любой тип, не проверять»
    input: Any
    # ctx появляется у ошибок ограничений: например, при balance: float = Field(ge=0)
    # придёт "ctx": {"ge": 0}. Сейчас его нет, но на этапе 4 появится, а с
    # extra="forbid" незнакомое поле уронит модель. Поэтому объявляем заранее
    # как необязательное: | None = None — «может не быть, тогда None»
    ctx: dict | None = None


class ValidationErrorResponse(BaseModel):
    """Ответ 422 от FastAPI: {"detail": [<ошибка>, <ошибка>, ...]}."""

    model_config = ConfigDict(strict=True, extra="forbid")

    # list[ValidationErrorItem] — «список, каждый элемент которого проверь моделью ValidationErrorItem».
    # Pydantic сам пройдёт по списку и провалидирует каждый элемент.
    detail: list[ValidationErrorItem]
