"""A single UI actor per dedicated profile, adapted from CapCraft's Flow order loop.

This module does not launch a browser, switch profiles or select an endpoint.
The caller owns the browser lifetime and acknowledges batches after durable storage.
"""
import asyncio
from contextlib import contextmanager
from dataclasses import dataclass
import json
import os

from x_reader import Stopped


@contextmanager
def claim(directory):
    """Advisory, crash-safe exclusive lock, acquired before opening the profile."""
    directory.mkdir(exist_ok=True, parents=True)
    with (directory / "reader.lock").open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Stopped("profile_in_use") from None
        if (directory / "attention.json").exists():
            raise Stopped("attention_required")
        yield


@dataclass(frozen=True)
class Order:
    query: str
    replies: bool = True
    scrolls: int | None = 1


@dataclass(frozen=True)
class Result:
    state: str
    posts: int = 0
    links: int = 0


class Lane:
    """All navigations on one tab are sequential. Submissions may come concurrently."""

    def __init__(self, reader, directory, checkpoint, *, deadline):
        self.reader = reader
        self.directory = directory
        self.checkpoint = checkpoint
        self.deadline = deadline  # absolute loop.time(), includes queueing
        self.pending = asyncio.Queue()
        self.tickets = {}
        self.done = {}
        self.reason = None
        self.worker = None
        self.current = None
        self.trace = []

    async def __aenter__(self):
        if self.worker or self.reason:
            raise Stopped("lane_closed")
        if (self.directory / "attention.json").exists():
            raise Stopped("attention_required")
        self.worker = asyncio.create_task(self._loop())
        return self

    async def __aexit__(self, *_):
        await self.stop()

    async def send(self, order):
        if not self.worker:
            raise Stopped("lane_not_started")
        if self.reason:
            return Result("held_back")
        if order in self.done:
            return self.done[order]
        if order not in self.tickets:
            self.tickets[order] = asyncio.get_running_loop().create_future()
            self.pending.put_nowait(order)
        # Cancellation of a waiter must not cancel other callers of the same order.
        return await asyncio.shield(self.tickets[order])

    def _finish(self, order, result):
        self.tickets.pop(order).set_result(result)
        if result.state in ("read", "empty"):
            self.done[order] = result
        self.trace.append(result.state)

    def _hold(self, reason):
        self.reason = reason
        if reason in ("http_401", "http_403", "http_429", "login", "verification", "rate_limit"):
            path = self.directory / "attention.json"
            if path.exists():
                return
            with path.open("x", encoding="utf-8") as out:
                json.dump(dict(source="X", reason=reason, http=self.reader.http,
                               evidence=getattr(self.reader,"evidence",{})), out)

    async def _run(self, order):
        if self.deadline is not None and asyncio.get_running_loop().time() >= self.deadline:
            raise Stopped("deadline")
        async with asyncio.timeout_at(self.deadline):
            if self.done:
                await self.reader.rest()
            self.reader.posts.clear()
            state = await self.reader.sample(order.query, scrolls=order.scrolls, replies=order.replies)
            rows = tuple(self.reader.posts.values())
            # Acknowledge before moving the tab. A missing ACK leaves the work uncommitted.
            if not await self.checkpoint(order, rows):
                raise Stopped("checkpoint_refused")
            return Result(state, len(rows), len({link for row in rows for link in row["items"]}))

    async def _loop(self):
        try:
            while not self.reason:
                self.current = await self.pending.get()
                try:
                    result = await self._run(self.current)
                except Stopped as error:
                    code = str(error)
                    result = Result(code)
                    if code not in ("empty","no_posts","missing_post_identity"):
                        self._hold(code)
                except TimeoutError:
                    self._hold("deadline")
                    result = Result("deadline")
                except Exception:
                    self._hold("worker_error")
                    result = Result("worker_error")
                self._finish(self.current, result)
                self.current = None
        finally:
            self.reason = self.reason or "stopped"
            for order in list(self.tickets):
                self._finish(order, Result(self.reason if order == self.current else "held_back"))

    async def stop(self):
        if getattr(self.reader, "blocked", None):
            self._hold(self.reader.blocked)
        self.reason = self.reason or "stopped"
        if self.worker and not self.worker.done():
            self.worker.cancel()
            try:
                await self.worker
            except asyncio.CancelledError:
                pass
        # Also cover cancellation before the actor's first turn.
        for order in list(self.tickets):
            self._finish(order, Result("held_back"))
