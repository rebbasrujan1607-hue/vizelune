"""Bound concurrency; speech and rendering run exclusively."""
import asyncio
from contextlib import asynccontextmanager


class Resources:
    def __init__(self, concurrency):
        self.limit = concurrency
        self.active = 0
        self.heavy = False
        self.peak = 0
        self.condition = asyncio.Condition()

    @asynccontextmanager
    async def reserve(self, category):
        heavy = category in {"speech", "render"}
        async with self.condition:
            await self.condition.wait_for(lambda: self.active < self.limit and not self.heavy
                                          and (not heavy or self.active == 0))
            self.active += 1
            self.heavy = heavy
            self.peak = max(self.peak, self.active)
        try:
            yield
        finally:
            async with self.condition:
                self.active -= 1
                self.heavy = False
                self.condition.notify_all()
