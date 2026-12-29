"""A chart, with Chart.js."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from ux_channel.bridge import BridgePlane
from ux_dom.dom import div, input_, p

__all__ = ["chart"]

PACKAGE = "ux-bridges/chart"
TYPES = ("bar", "bubble", "doughnut", "line", "pie", "polarArea", "radar", "scatter")
_bridge = BridgePlane()
_bridge.register(PACKAGE, events=("click",), description="Chart.js")


def chart(
    id: str,
    type: str,
    data: Mapping[str, Any],
    *,
    label: str,
    options: Mapping[str, Any] | None = None,
    on_click: Mapping[str, str] | None = None,
    hint: str = "Press the arrow keys to choose a point and Enter to open it.",
    class_name: str = "",
) -> div:
    """
    ``type``, ``data`` and ``options`` are those of Chart.js, as plain values. An option that
    needs a JavaScript function is not possible, and a Python function raises ``TypeError``.

    ``label`` says what the chart shows, for those who do not see it.

    ``on_click`` is what ``bind(self.open)`` returns. The action gets ``dataset: int`` and
    ``index: int``, the positions in ``data``. They come from the browser: check that they exist.
    """
    if type not in TYPES:
        raise ValueError(f"chart {id!r}: type {type!r} is none of {', '.join(TYPES)}")
    props = {"type": type, "data": data, "options": options or {}, "label": label, "hint": hint, "clicks": on_click is not None}
    json.dumps(props, allow_nan=False)  # the bridge would send a function or a date as its text
    host = _bridge.mount_spec(id, package=PACKAGE, props=props, class_name=class_name).attrs
    # Until the chart is there, and without JavaScript, the label is.
    parts = [div(p(label), **host)]
    if on_click is not None:
        parts.append(input_(**_bridge.event_attrs(id, "click", dict(on_click), package=PACKAGE)))
    return div(*parts)
