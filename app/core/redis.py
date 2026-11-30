from typing import Annotated

from fastapi import Depends, Request
from redis.asyncio import Redis


def get_redis(request: Request) -> Redis | None:
    """Возвращает клиент Redis или None, если Redis не настроен"""
    return getattr(request.app.state, "redis", None)


RedisDep = Annotated[Redis | None, Depends(get_redis)]
