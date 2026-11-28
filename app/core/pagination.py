from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query


@dataclass
class Pagination:
    """Параметры постраничного вывода"""

    limit: int
    offset: int


def get_pagination(
    limit: Annotated[
        int, Query(ge=1, le=100, description="Сколько записей вернуть")
    ] = 50,
    offset: Annotated[int, Query(ge=0, description="Сколько записей пропустить")] = 0,
) -> Pagination:
    """Читает limit и offset из запроса"""
    return Pagination(limit, offset)


PaginationDep = Annotated[Pagination, Depends(get_pagination)]
