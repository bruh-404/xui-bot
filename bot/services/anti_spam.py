import time
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    notify: bool
    retry_after: int = 0


class SlidingWindowRateLimiter:
    def __init__(self) -> None:
        self._hits: dict[int, deque[float]] = {}
        self._muted_until: dict[int, float] = {}
        self._notified_for_mute: dict[int, float] = {}

    def check(
        self,
        user_id: int,
        max_requests: int,
        window_seconds: int,
        ban_seconds: int,
        now: float | None = None,
    ) -> RateLimitResult:
        current = time.monotonic() if now is None else now
        window = max(1, int(window_seconds))
        limit = max(1, int(max_requests))
        ban = max(1, int(ban_seconds))

        muted_until = self._muted_until.get(user_id, 0.0)
        if muted_until > current:
            retry_after = max(1, int(muted_until - current + 0.999))
            already_notified = self._notified_for_mute.get(user_id, 0.0) == muted_until
            if not already_notified:
                self._notified_for_mute[user_id] = muted_until
                return RateLimitResult(allowed=False, notify=True, retry_after=retry_after)
            return RateLimitResult(allowed=False, notify=False, retry_after=retry_after)

        if user_id in self._muted_until:
            self._muted_until.pop(user_id, None)
            self._notified_for_mute.pop(user_id, None)

        timestamps = self._hits.get(user_id)
        if timestamps is None:
            timestamps = deque()
            self._hits[user_id] = timestamps

        cutoff = current - window
        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()

        if len(timestamps) >= limit:
            until = current + ban
            self._muted_until[user_id] = until
            self._notified_for_mute[user_id] = until
            timestamps.clear()
            return RateLimitResult(allowed=False, notify=True, retry_after=ban)

        timestamps.append(current)
        if len(self._hits) > 5000:
            stale = [uid for uid, dq in self._hits.items() if not dq or dq[-1] <= cutoff]
            for uid in stale[:1000]:
                if self._muted_until.get(uid, 0.0) <= current:
                    self._hits.pop(uid, None)
                    self._muted_until.pop(uid, None)
                    self._notified_for_mute.pop(uid, None)

        return RateLimitResult(allowed=True, notify=False, retry_after=0)
