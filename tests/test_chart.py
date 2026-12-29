"""The markup of chart(), and what it refuses."""
from __future__ import annotations

import datetime

import pytest

from ux_bridges import chart

DATA = {"labels": ["Jan", "</script><b>Feb"], "datasets": [{"label": "Sales", "data": [3, 5]}]}


def test_the_label_is_there_without_javascript_and_nothing_is_markup():
    html = str(chart("sales", "bar", DATA, label="Sales <i>per month"))
    assert "Sales &lt;i&gt;per month</p>" in html.replace("\n", "").replace("  ", "")
    assert "<input" not in html and "<b>" not in html and "<i>" not in html


def test_the_control_of_a_click():
    html = str(chart("sales", "bar", DATA, label="Sales", on_click={"data-channel-action": "open"}))
    assert 'id="sales--click"' in html and 'data-channel-action="open"' in html


def test_a_type_that_chart_js_does_not_have_raises():
    with pytest.raises(ValueError, match="polarArea"):
        chart("sales", "donut", DATA, label="Sales")


@pytest.mark.parametrize("value", [lambda ctx: "red", datetime.date(2026, 1, 1), float("nan")])
def test_a_value_that_is_not_plain_raises(value):
    with pytest.raises((TypeError, ValueError)):
        chart("sales", "bar", {"datasets": [{"data": [value]}]}, label="Sales")
