# -*- coding: utf-8 -*-
import time
import datetime

from aiocron import asyncio
from aiocron import crontab
import pytest


class CustomError(Exception):
    pass


def test_str():
    loop = asyncio.new_event_loop()

    @crontab("* * * * *", loop=loop)
    def t():
        pass

    assert "* * * * *" in str(t)


def test_cron():
    loop = asyncio.new_event_loop()

    future = asyncio.Future(loop=loop)

    @crontab("* * * * *", start=False, loop=loop)
    def t():
        future.set_result(1)

    t.start()
    loop.run_until_complete(future)
    t.stop()
    assert future.result() == 1


def test_raise():
    loop = asyncio.new_event_loop()

    future = asyncio.Future(loop=loop)

    @crontab("* * * * *", start=False, loop=loop)
    def t():
        loop.call_later(1, future.set_result, 1)
        raise ValueError()

    t.start()
    loop.run_until_complete(future)
    t.stop()
    assert future.result() == 1


def test_next():
    loop = asyncio.new_event_loop()

    def t():
        return 1

    t = crontab("* * * * *", func=t, loop=loop)

    future = asyncio.ensure_future(t.next(), loop=loop)

    loop.run_until_complete(future)
    assert future.result() == 1


def test_null_callback():
    loop = asyncio.new_event_loop()

    t = crontab("* * * * *", loop=loop)

    assert t.handle is None  # not started

    future = asyncio.ensure_future(t.next(4), loop=loop)

    loop.run_until_complete(future)
    assert future.result() == (4,)


def test_next_raise():
    loop = asyncio.new_event_loop()

    @crontab("* * * * *", loop=loop)
    def t():
        raise CustomError()

    future = asyncio.ensure_future(t.next(), loop=loop)

    with pytest.raises(CustomError):
        loop.run_until_complete(future)


def test_coro_next():
    loop = asyncio.new_event_loop()

    @crontab("* * * * *", loop=loop)
    async def t():
        return 1

    future = asyncio.ensure_future(t.next(), loop=loop)

    loop.run_until_complete(future)
    assert future.result() == 1


def test_coro_next_raise():
    loop = asyncio.new_event_loop()

    @crontab("* * * * *", loop=loop)
    async def t():
        raise CustomError()

    future = asyncio.ensure_future(t.next(), loop=loop)

    with pytest.raises(CustomError):
        loop.run_until_complete(future)


def test_overlapping_next(monkeypatch):
    async def run():
        loop = asyncio.get_running_loop()
        release = asyncio.Event()

        @crontab("* * * * *", start=False, loop=loop)
        async def task(value):
            if value == "slow":
                await release.wait()
                raise CustomError()
            return value

        monkeypatch.setattr(task, "get_next", loop.time)
        slow = asyncio.create_task(task.next("slow"))
        fast = asyncio.create_task(task.next("fast"))
        assert await asyncio.wait_for(fast, 1) == "fast"
        release.set()
        with pytest.raises(CustomError):
            await asyncio.wait_for(slow, 1)

    asyncio.run(run())


def test_stop_cancels_queued_next_calls():
    async def run():
        task = crontab("* * * * *", start=False)
        waiters = [asyncio.create_task(task.next()) for _ in range(2)]
        await asyncio.sleep(0)
        task.stop()
        await asyncio.sleep(0)
        assert all(waiter.cancelled() for waiter in waiters)

    asyncio.run(run())


def test_next_dst(monkeypatch):
    now = datetime.datetime.now()

    class mydatetime:
        @classmethod
        def now(cls, tzinfo=None):
            return datetime.datetime(2018, 10, 29, 2, 58, 58, tzinfo=tzinfo)

    monkeypatch.setattr("aiocron.datetime", mydatetime)
    monkeypatch.setattr("dateutil.tz.time.timezone", -3600)
    monkeypatch.setattr("dateutil.tz.time.altzone", -7200)
    monkeypatch.setattr("dateutil.tz.time.daylight", 1)
    monkeypatch.setattr("dateutil.tz.time.tzname", ("CET", "CEST"))

    loop = asyncio.new_event_loop()
    t = crontab("* * * * *", loop=loop)
    t.initialize()

    # last hit in DST
    a = t.get_next()
    time.sleep(3)
    # first hit after DST
    b = t.get_next()

    assert int(b - a) == 60
