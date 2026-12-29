"""A list that the visitor sorts, by dragging (SortableJS) or with the keyboard."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from ux_channel.bridge import BridgePlane
from ux_dom.dom import div, input_, li, ul

__all__ = ["sortable"]

PACKAGE = "ux-bridges/sortable"
_bridge = BridgePlane()
_bridge.register(PACKAGE, events=("change",), description="SortableJS list")


def sortable(
    id: str,
    items: Iterable[str | tuple[str, str]],
    *,
    on_change: Mapping[str, str] | None = None,
    label: str = "",
    hint: str = "Press Alt and an arrow key to move the item.",
    moved: str = "{item}: {place} of {count}",
    class_name: str = "",
    item_class: str = "",
) -> div:
    """
    ``items`` are ``(id, text)``, or only the text if it is the id too.

    ``on_change`` is what ``bind(self.reorder)`` returns. The action gets ``order: list[str]``, the
    ids in their new order. They come from the browser: compare them with the ids that you have.
    Without ``on_change`` the visitor sees the list and cannot sort it.

    ``hint`` and ``moved`` are for screen readers.
    """
    pairs = [(item, item) if isinstance(item, str) else (str(item[0]), str(item[1])) for item in items]
    if len({key for key, _ in pairs}) != len(pairs):
        raise ValueError(f"sortable {id!r}: two items have the same id")
    if on_change is not None and len(pairs) > 500:
        raise ValueError(f"sortable {id!r}: ux-channel takes at most 500 ids in one call, not {len(pairs)}")
    props = {
        "items": [{"id": key, "text": text} for key, text in pairs],
        "disabled": on_change is None,
        "label": label,
        "hint": hint,
        "moved": moved,
        "itemClass": item_class,
    }
    host = _bridge.mount_spec(id, package=PACKAGE, props=props, class_name=class_name).attrs
    # Without JavaScript the list is there, only not sortable.
    parts = [div(ul(*(li(text, class_=item_class) for _, text in pairs)), **host)]
    if on_change is not None:
        parts.append(input_(**_bridge.event_attrs(id, "change", dict(on_change), package=PACKAGE)))
    return div(*parts)
