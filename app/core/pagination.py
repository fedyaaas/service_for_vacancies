from typing import Annotated

from fastapi import Depends, Query, Request, Response

HEX_DIGITS = "0123456789ABCDEF"
SAFE_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.~"


class Pagination:
    def __init__(self, limit: int, offset: int) -> None:
        self.limit = limit
        self.offset = offset

    def __repr__(self) -> str:
        return f"Pagination(limit={self.limit}, offset={self.offset})"


def get_pagination(
    limit: Annotated[
        int, Query(ge=1, le=100, description="Сколько записей вернуть")
    ] = 50,
    offset: Annotated[int, Query(ge=0, description="Сколько записей пропустить")] = 0,
) -> Pagination:
    return Pagination(limit, offset)


PaginationDep = Annotated[Pagination, Depends(get_pagination)]


def percent_encode(text: str) -> str:
    # кодирование для адресной строки (RFC 3986): безопасные символы как есть,
    # остальные побайтово в UTF-8 как %XX
    result = []
    for char in text:
        if char in SAFE_CHARS:
            result.append(char)
            continue
        for byte in char.encode("utf-8"):
            result.append("%" + HEX_DIGITS[byte // 16] + HEX_DIGITS[byte % 16])
    return "".join(result)


def build_query(params: list[tuple[str, str]]) -> str:
    parts = []
    for name, value in params:
        parts.append(percent_encode(name) + "=" + percent_encode(value))
    return "&".join(parts)


def set_page_headers(
    request: Request, response: Response, page: Pagination, total: int
) -> None:
    response.headers["X-Total-Count"] = str(total)
    # параметры запроса, кроме limit и offset, переносим в ссылки без изменений
    other_params = []
    for name, value in request.query_params.multi_items():
        if name not in ("limit", "offset"):
            other_params.append((name, value))
    base = f"{request.url.scheme}://{request.url.netloc}{request.url.path}"
    links = []

    def add_link(rel: str, offset: int) -> None:
        params = [*other_params, ("limit", str(page.limit)), ("offset", str(offset))]
        links.append(f'<{base}?{build_query(params)}>; rel="{rel}"')

    add_link("first", 0)
    if page.offset > 0:
        add_link("prev", max(page.offset - page.limit, 0))
    if page.offset + page.limit < total:
        add_link("next", page.offset + page.limit)
    if total > 0:
        # начало последней страницы: наибольшее кратное limit, которое меньше total
        add_link("last", (total - 1) // page.limit * page.limit)
    response.headers["Link"] = ", ".join(links)
