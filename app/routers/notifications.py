from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.deps import CurrentUser
from app.core.pagination import PaginationDep, set_page_headers
from app.core.redis import RedisDep
from app.schemas.notification import NotificationRead
from app.services import notification as service

router = APIRouter(prefix="/notifications", tags=["Уведомления"])


def require_redis(redis: RedisDep) -> Redis:
    if redis is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Уведомления отключены"
        )
    return redis


ActiveRedis = Annotated[Redis, Depends(require_redis)]


@router.get("/", response_model=list[NotificationRead])
async def list_notifications(
    user: CurrentUser,
    redis: ActiveRedis,
    page: PaginationDep,
    request: Request,
    response: Response,
):
    try:
        items, total = await service.get_notifications(redis, user.id, page)
    except RedisError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Redis недоступен"
        ) from None
    set_page_headers(request, response, page, total)
    return items


@router.delete("/", status_code=status.HTTP_204_NO_CONTENT)
async def clear_notifications(user: CurrentUser, redis: ActiveRedis) -> None:
    try:
        await service.clear_notifications(redis, user.id)
    except RedisError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Redis недоступен"
        ) from None


@router.get("/stream")
async def stream_notifications(user: CurrentUser, redis: ActiveRedis):
    return StreamingResponse(
        service.event_stream(redis, user.id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )
