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


def channel(user_id: int) -> str:
    """Имя канала и списка уведомлений пользователя"""
    return f"notifications:{user_id}"


async def notify(
    redis: Redis | None,
    user_id: int,
    kind: NotificationType,
    text: str,
    vacancy_id: int,
    application_id: int,
) -> None:
    """Сохраняет уведомление в списке пользователя и публикует его в канал

    Ошибки Redis не мешают основной работе сервиса
    """
    if redis is None:
        return
    message = NotificationRead(
        type=kind,
        text=text,
        vacancy_id=vacancy_id,
        application_id=application_id,
        created_at=datetime.now(UTC),
    )
    payload = message.model_dump_json()
    try:
        async with redis.pipeline(transaction=True) as pipe:
            pipe.lpush(channel(user_id), payload)
            pipe.ltrim(channel(user_id), 0, MAX_STORED - 1)
            pipe.publish(channel(user_id), payload)
            await pipe.execute()
    except (RedisError, OSError):
        logger.warning("Не удалось отправить уведомление пользователю %s", user_id)


async def get_notifications(
    redis: Redis, user_id: int, page: Pagination
) -> tuple[list[NotificationRead], int]:
    """Возвращает страницу уведомлений, новые первыми, и общее число"""
    key = channel(user_id)
    items = await redis.lrange(key, page.offset, page.offset + page.limit - 1)
    total = await redis.llen(key)
    return [NotificationRead.model_validate_json(item) for item in items], total


async def clear_notifications(redis: Redis, user_id: int) -> None:
    """Удаляет все уведомления пользователя"""
    await redis.delete(channel(user_id))


async def event_stream(
    redis: Redis, user_id: int, ping_seconds: float = PING_SECONDS
) -> AsyncIterator[str]:
    """Отдает уведомления пользователя в формате server-sent events"""
    name = channel(user_id)
    pubsub = redis.pubsub()
    await pubsub.subscribe(name)
    # первое сообщение это подтверждение подписки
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
