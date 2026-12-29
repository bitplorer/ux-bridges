"""The markup of sortable(), and which file its adapter loads."""
from __future__ import annotations

import base64
import hashlib
import json
import re
from importlib.resources import files

import pytest

from ux_bridges import adapters, sortable

CONTROL = {"data-channel-action": "reorder", "data-channel-args": "{}", "data-channel-cap": "cap"}


def test_the_control_is_next_to_the_host():
    html = str(sortable("tasks", ["a", ("b", "<b>Bee</b>")], on_change=CONTROL))
    host, control = html.index("data-channel-bridge-id"), html.index("<input")
    assert host < html.index("</ul>") < html.index("</div>", host) < control
    assert 'id="tasks--change"' in html and 'data-channel-cap="cap"' in html
    assert "<b>" not in html


def test_without_on_change_the_list_is_not_sortable():
    html = str(sortable("tasks", ["a"]))
    assert "<input" not in html and "&quot;disabled&quot;:true" in html.replace(" ", "")


def test_two_items_with_one_id_raise():
    with pytest.raises(ValueError, match="same id"):
        sortable("tasks", [("a", "one"), ("a", "two")])


def test_more_items_than_ux_channel_takes_raise():
    many = [str(number) for number in range(501)]
    sortable("tasks", many)
    sortable("tasks", many[1:], on_change=CONTROL)
    with pytest.raises(ValueError, match="at most 500"):
        sortable("tasks", many, on_change=CONTROL)


def test_the_document_plugin_serves_the_adapter():
    plugin = adapters("sortable")
    addresses = ["/ux-pkg/ux-bridges/static/common.js", "/ux-pkg/ux-bridges/static/sortable.js"]
    assert [file.url for file in plugin.served_files()] == addresses
    html = plugin.scripts_html()
    assert -1 < html.find(addresses[0]) < html.find(addresses[1])


def test_every_library_has_an_exact_version_and_its_hash(npm):
    found = 0
    for adapter in (files("ux_bridges") / "static").iterdir():
        text = adapter.read_text("utf-8")
        for address in re.findall(r"https?://[^\"']+", text):
            package, version, file = re.fullmatch(
                r"https://cdn\.jsdelivr\.net/npm/((?:@[^/]+/)?[^@/]+)@(\d+\.\d+\.\d+)/(.+)", address).groups()
            folder = npm / package
            assert json.loads((folder / "package.json").read_text("utf-8"))["version"] == version
            digest = base64.b64encode(hashlib.sha256((folder / file).read_bytes()).digest()).decode()
            assert f'"sha256-{digest}"' in text, address
            found += 1
    assert found
