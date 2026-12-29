"""The visitor clicks a point, the action runs: real Chart.js, real mouse and keys, real /action."""
from __future__ import annotations

import json

import pytest
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from ux_channel import Channel, ChannelConfig, Result, morph
from ux_dom.dom import p, section
from ux_dom.plugins import Csp, ux_channel_static
from ux_dom.settings.document import Document

from tests.conftest import until
from ux_bridges import adapters, chart

SRC = "https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.js"
DRAWN = "window.Chart && Chart.getChart(document.querySelector('canvas'))"


class Report:
    def __init__(self) -> None:
        self.app = FastAPI()
        self.ch = Channel.boot(self.app, config=ChannelConfig.development(
            secret="only-for-the-tests-0123456789abcdef", allow_memory_stores=True))
        self.reset()

        @self.ch.registry.action("open")
        def open(dataset: int, index: int) -> Result:
            self.calls.append((dataset, index))
            return Result.success(self.paint())

        document = Document(head=[], body=[]).use(ux_channel_static(bridge=True), adapters("chart"), Csp.auto(debug=False))

        @self.app.get("/", response_class=HTMLResponse)
        def page() -> str:
            return str(document(self.box()))

        document.mount(self.app)

    def reset(self) -> None:
        self.calls, self.type, self.north, self.options = [], "bar", [10, 20, 30], {}
        self.south = [15, 25, 5]

    def box(self) -> section:
        control = {"data-channel-action": "open", "data-channel-args": "{}", "data-channel-cap": self.ch.registry.mint("open", {})}
        data = {"labels": ["Jan", "Feb", "Mar"],
                "datasets": [{"label": "North", "data": self.north}, {"label": "South", "data": self.south}]}
        return section(chart("sales", self.type, data, label="Sales per month", options={"animation": False, **self.options}, on_click=control),
                       p(f"{len(self.calls)} opened", id="count"), id="box")

    def paint(self) -> dict:
        return morph(target="#box", html=str(self.box()))


@pytest.fixture(scope="module")
def site(serve, chrome, npm):
    report = Report()
    chrome.files = {SRC: (npm / "chart.js/dist/chart.umd.js").read_bytes()}
    return report, serve(report.app)


@pytest.fixture
def page(site, chrome):
    report, url = site
    report.reset()
    chrome.open(url)
    chrome.until(f"uxBridge.instances.sales && {DRAWN}")
    return report, chrome


def push(report: Report, chrome) -> None:
    chrome.ev(f"uxChannel.applyResult({json.dumps({'v': '1', 'ok': True, 'ops': [report.paint()]})}).then(() => 1)")


def click(chrome, dataset: int, index: int) -> None:
    x, y = chrome.ev(f"(() => {{ const c = {DRAWN}, b = c.canvas.getBoundingClientRect(),"
                     f" at = c.getDatasetMeta({dataset}).data[{index}].getCenterPoint(); return [b.x + at.x, b.y + at.y]; }})()")
    for what in ("move", "down", "up"):
        chrome.point("mouse", what, x, y)


def test_a_click_sends_the_point(page):
    report, chrome = page
    chrome.ev("window.before = document.querySelector('canvas'); 0")
    click(chrome, 1, 0)
    chrome.until("document.querySelector('#count').textContent.includes('1 opened')")
    assert report.calls == [(1, 0)]
    assert chrome.ev("document.querySelector('canvas') === window.before")


def test_the_keys_choose_a_point_and_open_it(page):
    report, chrome = page
    chrome.ev("document.querySelector('canvas').focus(); 0")
    for name in ("ArrowRight", "ArrowRight", "ArrowDown"):
        chrome.key(name)
    assert chrome.ev("document.querySelector('[role=status]').textContent") == "Feb, South: 25"
    chrome.key("Enter")
    chrome.until("document.querySelector('#count').textContent.includes('1 opened')")
    assert report.calls == [(1, 1)]
    assert chrome.ev("document.activeElement.localName") == "canvas"
    chrome.key("ArrowLeft")  # from there, not from the start
    chrome.key("Enter")
    chrome.until("document.querySelector('#count').textContent.includes('2 opened')")
    assert report.calls == [(1, 1), (1, 0)]


def said(chrome) -> str:
    return chrome.ev("document.querySelector('[role=status]').textContent")


def test_the_keys_pass_over_a_gap(page):
    report, chrome = page
    report.type, report.north = "line", [1, None, 3]
    push(report, chrome)
    chrome.ev("document.querySelector('canvas').focus(); 0")
    heard = []
    for name in ("ArrowRight", "ArrowRight", "ArrowLeft"):
        chrome.key(name)
        heard.append(said(chrome))
    assert heard == ["Jan, North: 1", "Mar, North: 3", "Jan, North: 1"]


def test_the_keys_pass_over_a_hidden_slice(page):
    report, chrome = page
    report.type = "pie"
    push(report, chrome)
    chrome.ev(f"({DRAWN}).toggleDataVisibility(1); ({DRAWN}).update(); document.querySelector('canvas').focus(); 0")
    chrome.key("ArrowRight")
    chrome.key("ArrowRight")
    assert said(chrome).startswith("Mar")


def test_the_tooltip_of_the_keys_closes_with_the_focus(page):
    _, chrome = page
    chrome.ev("document.querySelector('canvas').focus(); 0")
    chrome.key("ArrowRight")
    assert chrome.ev(f"({DRAWN}).tooltip.getActiveElements().length") == 1
    chrome.ev("document.activeElement.blur(); 0")
    assert chrome.ev(f"({DRAWN}).tooltip.getActiveElements().length") == 0


def test_after_a_click_the_point_of_the_keys_does_not_come_back(page):
    report, chrome = page
    chrome.ev("document.querySelector('canvas').focus(); 0")
    chrome.key("ArrowRight")
    click(chrome, 0, 2)
    chrome.until("document.querySelector('#count').textContent.includes('1 opened')")
    assert report.calls == [(0, 2)]
    assert chrome.ev(f"({DRAWN}).tooltip.title") != ["Jan"]


def test_an_answer_does_not_replay_the_animation(page):
    report, chrome = page
    report.options = {"animation": {"duration": 400}}
    push(report, chrome)  # nothing moves: it was drawn without an animation
    top = f"({DRAWN}).getDatasetMeta(0).data[2].y"
    chrome.ev(f"window.tops = []; (function look() {{ window.tops.push({top}); if (window.tops.length < 40) requestAnimationFrame(look); }})(); 0")
    click(chrome, 0, 2)
    chrome.until("window.tops.length === 40 && document.querySelector('#count').textContent.includes('1 opened')")
    assert chrome.ev("Math.max(...window.tops) - Math.min(...window.tops)") < 1


def test_a_chosen_point_that_is_gone_is_not_sent(page):
    report, chrome = page
    chrome.ev("document.querySelector('canvas').focus(); 0")
    for _ in range(3):
        chrome.key("ArrowRight")
    report.type, report.north, report.south = "line", [1], [2]
    push(report, chrome)
    assert chrome.ev("document.querySelector('[role=status]').textContent") == "Jan, North: 1"
    chrome.key("Enter")
    until(lambda: chrome.ev("1") and report.calls, "the action ran")
    assert report.calls == [(0, 0)]


def test_new_data_reaches_the_same_chart(page):
    report, chrome = page
    chrome.ev(f"window.before = {DRAWN}; 0")
    report.north = [1, 2, 3, 4]
    push(report, chrome)
    assert chrome.ev(f"{DRAWN} === window.before && window.before.data.datasets[0].data") == [1, 2, 3, 4]


def test_a_dataset_that_the_visitor_has_hidden_stays_hidden(page):
    report, chrome = page
    chrome.ev(f"({DRAWN}).hide(1); 0")
    report.north = [1, 2, 3]
    push(report, chrome)
    assert chrome.ev(f"[({DRAWN}).data.datasets[0].data[0], ({DRAWN}).isDatasetVisible(1)]") == [1, False]
    data = "{datasets: [{label: 'South', data: [1]}, {label: 'West', data: [2]}]}"
    chrome.ev(f"uxBridge.apply({{op: 'bridge.update', id: 'sales', props: {{data: {data}}}}}); 0")
    chrome.until(f"({DRAWN}).data.datasets[1].label === 'West'")
    assert chrome.ev(f"[0, 1].map((i) => ({DRAWN}).isDatasetVisible(i))") == [False, True]


def test_another_type_draws_a_new_chart(page):
    report, chrome = page
    report.type = "line"
    push(report, chrome)
    assert chrome.ev(f"[{DRAWN}.config.type, Object.keys(Chart.instances).length]") == ["line", 1]


def test_an_update_of_one_property_starts_from_the_servers_data(page):
    """Chart.js writes its colours into the data: one for the bars, but a doughnut has one for each slice."""
    _, chrome = page
    chrome.ev("uxBridge.apply({op: 'bridge.update', id: 'sales', props: {type: 'doughnut'}}); 0")
    chrome.until(f"({DRAWN}).config.type === 'doughnut'")
    assert len(chrome.ev(f"[].concat(({DRAWN}).data.datasets[0].backgroundColor)")) == 3


def test_a_paint_with_the_same_data_changes_nothing(page):
    """Chart.js writes into its data and options. That must not count as a change by the server."""
    report, chrome = page
    chrome.ev(f"({DRAWN}).update = () => {{ window.updated = true; }}; 0")
    push(report, chrome)
    assert chrome.ev("window.updated") is None


def test_a_string_is_never_run(page):
    report, chrome = page
    code = "(() => { window.ran = 1; return 'x'; })()"
    report.options = {"onClick": code, "onHover": code, "plugins": {"title": {"display": True, "text": code}},
                      "scales": {"y": {"ticks": {"callback": code}}}}
    push(report, chrome)
    click(chrome, 0, 2)
    until(lambda: chrome.ev("1") and report.calls, "the action ran")
    assert report.calls == [(0, 2)] and chrome.ev("window.ran") is None


def test_the_format_of_numbers_needs_no_function(page):
    report, chrome = page
    report.options = {"locale": "en-IN", "scales": {"y": {"ticks": {"format": {"style": "currency", "currency": "INR"}}}}}
    push(report, chrome)
    assert "\u20b9" in chrome.ev(f"{DRAWN}.scales.y.ticks[1].label")


def test_the_label_stays_without_the_library(site, chrome):
    report, url = site
    chrome.files, files = {}, chrome.files
    try:
        chrome.open(url)
        chrome.until(f"window.refused === {SRC!r} && uxBridge.instances.sales")
    finally:
        chrome.files = files
    assert chrome.ev("document.querySelector('[data-channel-bridge-id]').textContent.trim()") == "Sales per month"


def test_an_element_named_like_the_library_is_not_the_library(page):
    report, chrome = page
    chrome.ev("delete window.Chart; document.body.insertAdjacentHTML('beforeend', '<p id=Chart></p>'); 0")
    assert chrome.ev(f"uxBridges.library('Chart', {SRC!r}, '').then((found) => typeof found)") == "function"
