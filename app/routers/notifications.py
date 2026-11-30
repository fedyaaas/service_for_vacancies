from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.deps import CurrentUser
from app.core.pagination import PaginationDep
from app.core.redis import RedisDep
from app.schemas.notification import NotificationRead
from app.services import notification as service

router = APIRouter(prefix="/notifications", tags=["Уведомления"])


def require_redis(redis: RedisDep) -> Redis:
    """Возвращает Redis или отвечает 503, если уведомления отключены"""
    if redis is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Уведомления отключены"
        )
    return redis


ActiveRedis = Annotated[Redis, Depends(require_redis)]


@router.get("/", response_model=list[NotificationRead])
async def list_notifications(
    user: CurrentUser, redis: ActiveRedis, page: PaginationDep, response: Response
):
    """Мои уведомления, новые первыми"""
    try:
        items, total = await service.get_notifications(redis, user.id, page)
    except RedisError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Redis недоступен"
        ) from None
    response.headers["X-Total-Count"] = str(total)
    return items


@router.delete("/", status_code=status.HTTP_204_NO_CONTENT)
async def clear_notifications(user: CurrentUser, redis: ActiveRedis) -> None:
    """Удаление всех моих уведомлений"""
    try:
        await service.clear_notifications(redis, user.id)
    except RedisError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Redis недоступен"
        ) from None


@router.get("/stream")
async def stream_notifications(user: CurrentUser, redis: ActiveRedis):
    """Поток уведомлений в реальном времени (server-sent events)"""
    return StreamingResponse(
        service.event_stream(redis, user.id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )
