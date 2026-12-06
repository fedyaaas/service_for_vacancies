import logging
from collections.abc import AsyncIterator
from datetime import UTC, datetime

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.pagination import Pagination
from app.models import ApplicationStatus
from app.schemas.notification import NotificationRead, NotificationType

logger = logging.getLogger(__name__)
MAX_STORED = 100
PING_SECONDS = 15
STATUS_TEXT = {
    ApplicationStatus.SUBMITTED: "подан",
    ApplicationStatus.IN_REVIEW: "на рассмотрении",
    ApplicationStatus.ACCEPTED: "принят",
    ApplicationStatus.REJECTED: "отклонен",
}


def channel(id_of_users: int) -> str:
    return f"notifications:{id_of_users}"


async def notify(
    redis: Redis | None,
    id_of_users: int,
    kind: NotificationType,
    text: str,
    id_of_vacancies: int,
    id_of_applications: int,
) -> None:
    if redis is None:
        return
    message = NotificationRead(
        type=kind,
        text=text,
        vacancy_id=id_of_vacancies,
        application_id=id_of_applications,
        created_at=datetime.now(UTC),
    )
    payload = message.model_dump_json()
    try:
        async with redis.pipeline(transaction=True) as pipe:
            pipe.lpush(channel(id_of_users), payload)
            pipe.ltrim(channel(id_of_users), 0, MAX_STORED - 1)
            pipe.publish(channel(id_of_users), payload)
            await pipe.execute()
    except (RedisError, OSError):
        logger.warning("Не удалось отправить уведомление пользователю %s", id_of_users)


async def get_notifications(
    redis: Redis, id_of_users: int, page: Pagination
) -> tuple[list[NotificationRead], int]:
    key = channel(id_of_users)
    items = await redis.lrange(key, page.offset, page.offset + page.limit - 1)
    total = await redis.llen(key)
    return [NotificationRead.model_validate_json(item) for item in items], total


async def clear_notifications(redis: Redis, id_of_users: int) -> None:
    await redis.delete(channel(id_of_users))


async def event_stream(
    redis: Redis, id_of_users: int, ping_seconds: float = PING_SECONDS
) -> AsyncIterator[str]:
    name = channel(id_of_users)
    pubsub = redis.pubsub()
    await pubsub.subscribe(name)
    await pubsub.get_message(timeout=5)
    try:
        yield ": connected\n\n"
        while True:
            message = await pubsub.get_message(
                ignore_subscribe_messages=True, timeout=ping_seconds
            )
            if message is None:
                yield ": ping\n\n"
            else:
                yield f"data: {message['data']}\n\n"
    finally:
        await pubsub.unsubscribe(name)
        await pubsub.aclose()
