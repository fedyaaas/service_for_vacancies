import time

# если ключей накопилось больше, при следующей записи чистим устаревшие
CLEANUP_THRESHOLD = 10_000


def first_fresh_index(attempts: list[float], border: float) -> int:
    # метки времени в списке идут по возрастанию, поэтому первую метку
    # новее border ищем бинарным поиском за O(log n)
    low = 0
    high = len(attempts)
    while low < high:
        middle = (low + high) // 2
        if attempts[middle] <= border:
            low = middle + 1
        else:
            high = middle
    return low


class SlidingWindowLimiter:
    def __init__(self, max_attempts: int, window_seconds: float) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.attempts: dict[str, list[float]] = {}

    def fresh_attempts(self, key: str, now: float) -> list[float]:
        attempts = self.attempts.get(key, [])
        start = first_fresh_index(attempts, now - self.window_seconds)
        fresh = attempts[start:]
        if fresh:
            self.attempts[key] = fresh
        else:
            self.attempts.pop(key, None)
        return fresh

    def retry_after(self, key: str, now: float | None = None) -> int:
        # 0, если попытка разрешена, иначе сколько целых секунд ждать
        if now is None:
            now = time.monotonic()
        fresh = self.fresh_attempts(key, now)
        if len(fresh) < self.max_attempts:
            return 0
        wait = fresh[0] + self.window_seconds - now
        seconds = int(wait)
        if seconds < wait:
            seconds += 1
        return max(seconds, 1)

    def hit(self, key: str, now: float | None = None) -> None:
        if now is None:
            now = time.monotonic()
        if len(self.attempts) > CLEANUP_THRESHOLD:
            for old_key in list(self.attempts):
                self.fresh_attempts(old_key, now)
        self.attempts.setdefault(key, []).append(now)

    def reset(self, key: str) -> None:
        self.attempts.pop(key, None)

    def clear(self) -> None:
        self.attempts.clear()
