from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query, Request, Response


@dataclass
class Pagination:
    limit: int
    offset: int


def get_pagination(
    limit: Annotated[
        int, Query(ge=1, le=100, description="Сколько записей вернуть")
    ] = 50,
    offset: Annotated[int, Query(ge=0, description="Сколько записей пропустить")] = 0,
) -> Pagination:
    return Pagination(limit, offset)


PaginationDep = Annotated[Pagination, Depends(get_pagination)]


def set_page_headers(
    request: Request, response: Response, page: Pagination, total: int
) -> None:
    response.headers["X-Total-Count"] = str(total)
    links = []

    def add_link(rel: str, offset: int) -> None:
        url = request.url.include_query_params(limit=page.limit, offset=offset)
        links.append(f'<{url}>; rel="{rel}"')

    add_link("first", 0)
    if page.offset > 0:
        add_link("prev", max(page.offset - page.limit, 0))
    if page.offset + page.limit < total:
        add_link("next", page.offset + page.limit)
    if total > 0:
        # начало последней страницы: наибольшее кратное limit, которое меньше total
        add_link("last", (total - 1) // page.limit * page.limit)
    response.headers["Link"] = ", ".join(links)
