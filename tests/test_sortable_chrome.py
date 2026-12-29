"""The visitor sorts, the action runs: real SortableJS, real mouse and keys, real /action."""
from __future__ import annotations

import json

import pytest
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from ux_channel import Channel, ChannelConfig, Result, morph
from ux_dom.dom import section
from ux_dom.plugins import Csp, ux_channel_static
from ux_dom.settings.document import Document

from tests.conftest import until
from ux_bridges import adapters, sortable

SRC = "https://cdn.jsdelivr.net/npm/sortablejs@1.15.2/Sortable.min.js"


class Board:
    """An app with one list. ``saved`` is what the action wrote."""

    def __init__(self) -> None:
        self.app = FastAPI()
        self.ch = Channel.boot(self.app, config=ChannelConfig.development(
            secret="only-for-the-tests-0123456789abcdef", allow_memory_stores=True))
        self.reset()

        @self.ch.registry.action("reorder")
        def reorder(order: list[str]) -> Result:
            self.calls.append(order)
            if self.refuse or sorted(order) != sorted(self.saved):
                return Result.fail("Not saved", code="validation")
            self.saved = order
            return Result.success(self.paint()) if self.paints else Result.success()

        document = Document(head=[], body=[]).use(ux_channel_static(bridge=True), adapters("sortable"), Csp.auto(debug=False))

        @self.app.get("/", response_class=HTMLResponse)
        def page() -> str:
            return str(document(self.box()))

        document.mount(self.app)

    def reset(self) -> None:
        self.saved, self.calls, self.refuse, self.paints = ["a", "b", "c"], [], False, True
        self.fixed = False

    def box(self) -> section:
        control = {"data-channel-action": "reorder", "data-channel-args": "{}", "data-channel-cap": self.ch.registry.mint("reorder", {})}
        return section(
            sortable("tasks", [(key, f"Task {key}") for key in self.saved], on_change=None if self.fixed else control, label="Tasks", item_class="item"),
            id="box")

    def paint(self) -> dict:
        return morph(target="#box", html=str(self.box()))


@pytest.fixture(scope="module")
def site(serve, chrome, npm):
    board = Board()
    chrome.files = {SRC: (npm / "sortablejs/Sortable.min.js").read_bytes()}
    return board, serve(board.app)


def start(site, chrome, ready="window.Sortable && Sortable.get(document.querySelector('ul'))"):
    board, url = site
    board.reset()
    chrome.open(url)
    chrome.until(f"uxBridge.instances.tasks && {ready}")
    return board, chrome


@pytest.fixture
def page(site, chrome):
    return start(site, chrome)


def item(key: str) -> str:
    return f'li[data-id="{key}"]'


def shown(chrome) -> list[str]:
    return chrome.ev("[...document.querySelectorAll('ul > li:not(.sortable-fallback)')].map((item) => item.dataset.id)")


def key(chrome, of: str, name: str) -> None:
    chrome.ev(f"document.querySelector('{item(of)}').focus(); 0")
    chrome.key(name, alt=True)


def answered(board: Board, chrome, calls: int = 1) -> None:
    until(lambda: chrome.ev("1") and len(board.calls) == calls, f"{calls} calls of the action")
    chrome.until("!document.querySelector('.ux-busy, [aria-busy=true]')")


def test_a_key_moves_the_item_and_the_action_gets_the_order(page):
    board, chrome = page
    key(chrome, "a", "ArrowDown")
    answered(board, chrome)
    assert board.calls == [["b", "a", "c"]]
    assert shown(chrome) == ["b", "a", "c"]
    assert chrome.ev("document.activeElement.dataset.id") == "a"
    assert chrome.ev("document.querySelector('[role=status]').textContent") == "Task a: 2 of 3"


def test_a_key_at_the_end_of_the_list_sends_nothing(page):
    board, chrome = page
    key(chrome, "a", "ArrowUp")
    key(chrome, "c", "ArrowUp")
    answered(board, chrome)
    assert board.calls == [["a", "c", "b"]]


@pytest.mark.parametrize("pointer", ["mouse", "touch"])
def test_a_drag_sends_the_order_once(page, pointer):
    board, chrome = page
    chrome.drag(item("a"), item("c"), pointer=pointer)
    answered(board, chrome)
    assert board.calls == [["b", "c", "a"]]
    assert shown(chrome) == ["b", "c", "a"]


def test_a_refused_order_goes_back(page):
    board, chrome = page
    board.refuse = True
    key(chrome, "a", "ArrowDown")
    answered(board, chrome)
    chrome.until(f"document.querySelector('ul').firstElementChild.matches('{item('a')}')")
    assert shown(chrome) == ["a", "b", "c"]


def test_an_action_that_paints_nothing_leaves_the_order(page):
    board, chrome = page
    board.paints = False
    key(chrome, "a", "ArrowDown")
    answered(board, chrome)
    key(chrome, "a", "ArrowDown")
    answered(board, chrome, 2)
    assert board.calls == [["b", "a", "c"], ["b", "c", "a"]] and shown(chrome) == ["b", "c", "a"]


def push(board: Board, chrome) -> None:
    chrome.ev(f"uxChannel.applyResult({json.dumps({'v': '1', 'ok': True, 'ops': [board.paint()]})}).then(() => 1)")


def test_new_items_wait_for_the_end_of_a_drag(page):
    board, chrome = page
    chrome.drag(item("a"), item("a"), pointer="touch", drop=False)
    assert chrome.ev("!!Sortable.active")
    board.saved = ["a", "b", "c", "d"]
    push(board, chrome)
    assert shown(chrome) == ["a", "b", "c"]
    chrome.drop("touch")
    chrome.until(f"document.querySelector('{item('d')}')")
    assert board.calls == [] and shown(chrome) == ["a", "b", "c", "d"]


def test_an_order_without_a_new_item_is_refused_and_the_item_shows(page):
    board, chrome = page
    chrome.drag(item("a"), item("c"), pointer="touch", drop=False)
    board.saved = ["a", "b", "c", "d"]
    push(board, chrome)
    chrome.drop("touch")
    answered(board, chrome)
    chrome.until(f"document.querySelector('{item('d')}')")
    assert board.calls == [["b", "c", "a"]] and shown(chrome) == ["a", "b", "c", "d"]


def update(chrome, props: str) -> None:
    chrome.ev(f"uxBridge.apply({{op: 'bridge.update', id: 'tasks', props: {props}}}); 0")


def test_a_list_that_is_fixed_during_a_drag_is_the_servers(page):
    board, chrome = page
    chrome.drag(item("a"), item("c"), pointer="touch", drop=False)
    board.fixed = True
    push(board, chrome)
    chrome.drop("touch")
    chrome.until("!document.querySelector('ul > li[tabindex]')")
    assert shown(chrome) == ["a", "b", "c"] and board.calls == []


def test_an_update_of_another_property_keeps_the_new_order(page):
    board, chrome = page
    board.paints = False
    chrome.drag(item("a"), item("c"), pointer="touch", drop=False)
    update(chrome, "{label: 'During'}")
    chrome.drop("touch")
    answered(board, chrome)
    chrome.until("document.querySelector('ul').getAttribute('aria-label') === 'During'")
    assert shown(chrome) == ["b", "c", "a"]
    update(chrome, "{label: 'Later'}")
    chrome.until("document.querySelector('ul').getAttribute('aria-label') === 'Later'")
    assert shown(chrome) == ["b", "c", "a"]


def test_the_neighbour_gets_the_focus_of_a_removed_item(page):
    board, chrome = page
    chrome.ev(f"document.querySelector('{item('b')}').focus(); 0")
    board.saved = ["a", "c"]
    push(board, chrome)
    chrome.until(f"!document.querySelector('{item('b')}')")
    assert chrome.ev("document.activeElement.dataset.id") == "c"


def test_the_list_without_on_change_takes_no_key(page):
    board, chrome = page
    chrome.ev("uxBridge.apply({op: 'bridge.update', id: 'tasks', props: {disabled: true}}); 0")
    chrome.until("!document.querySelector('ul > li[tabindex]')")
    chrome.ev(f"document.querySelector('{item('a')}').dispatchEvent("
              "new KeyboardEvent('keydown', {key: 'ArrowDown', altKey: true, bubbles: true})); 0")
    assert shown(chrome) == ["a", "b", "c"]


def test_the_keys_work_without_the_library(site, chrome):
    chrome.files, files = {}, chrome.files
    try:
        board, chrome = start(site, chrome, ready=f"window.refused === {SRC!r}")
        key(chrome, "a", "ArrowDown")
        answered(board, chrome)
    finally:
        chrome.files = files
    assert chrome.asked == [SRC] and board.calls == [["b", "a", "c"]]


def test_a_changed_library_does_not_run(site, chrome):
    chrome.files, files = {SRC: b"window.Sortable = window.changed = 1;"}, chrome.files
    try:
        start(site, chrome, ready=f"window.refused === {SRC!r}")
    finally:
        chrome.files = files
    assert chrome.ev("window.changed") is None
