"""Bridges to JavaScript libraries, through ux-channel. One module and one adapter for each library."""

from ux_dom.plugins import PackageStaticContribution, static_from_package

from ux_bridges.chart import chart
from ux_bridges.sortable import sortable

__all__ = ["adapters", "chart", "sortable"]


def adapters(*names: str) -> PackageStaticContribution:
    """Document plugin that loads the adapters a page uses: ``adapters("sortable")``.

    It goes after the plugin that loads ``ux-bridge.js``.
    """
    return static_from_package("ux-bridges", "ux_bridges", [f"{name}.js" for name in ("common", *names)])
