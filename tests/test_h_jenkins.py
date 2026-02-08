# -*- coding: utf-8 -*-
import re

from aiocron import _resolve_spec_for_func


def _is_number(tok):
    return re.match(r"^\d+$", tok) is not None


def test_resolve_H_plain_minute_hour():
    spec = "H H * * *"
    out = _resolve_spec_for_func(spec, "module.func")
    parts = out.split()
    assert len(parts) == 5
    # minute and hour should be numeric
    assert _is_number(parts[0])
    assert 0 <= int(parts[0]) <= 59
    assert _is_number(parts[1])
    assert 0 <= int(parts[1]) <= 23


def test_resolve_H_with_step():
    spec = "H/15 H/6 * * *"
    out = _resolve_spec_for_func(spec, "module.func")
    parts = out.split()
    # minute should be like N/15 where 0 <= N < 15
    assert re.match(r"^\d+/15$", parts[0])
    start = int(parts[0].split("/")[0])
    assert 0 <= start < 15
    # hour should be like N/6 where 0 <= N < 6
    assert re.match(r"^\d+/6$", parts[1])
    start_h = int(parts[1].split("/")[0])
    assert 0 <= start_h < 6


def test_resolve_H_in_list_and_mixed():
    spec = "1,H,10 H/2,3 * * *"
    out = _resolve_spec_for_func(spec, "another.module:Fn")
    parts = out.split()
    # minute tokens should preserve existing numbers and resolve H
    minute_tokens = parts[0].split(",")
    assert minute_tokens[0] == "1"
    assert _is_number(minute_tokens[1])
    assert minute_tokens[2] == "10"
    # hour tokens should resolve H/2 into N/2 or preserve numbers
    hour_tokens = parts[1].split(",")
    assert re.match(r"^\d+/2$", hour_tokens[0])
    assert hour_tokens[1] == "3"


def test_resolve_is_stable_for_same_identifier():
    spec = "H H * * *"
    out1 = _resolve_spec_for_func(spec, "stable.name")
    out2 = _resolve_spec_for_func(spec, "stable.name")
    assert out1 == out2
