# ux-bridges

JavaScript libraries, used from Python. You write no JavaScript. The page is a
[ux-compose](https://github.com/bitplorer/ux-compose) or
[ux-channel](https://github.com/bitplorer/ux-channel) app, and what the visitor does in the
widget runs an action of yours.

| Function | Library | Sends |
|----------|---------|-------|
| `chart` | [Chart.js](https://www.chartjs.org) 4.4.1 | `click`: the point |
| `sortable` | [SortableJS](https://github.com/SortableJS/Sortable) 1.15.2 | `change`: the new order |

## Install

Python 3.14 or newer. Not on PyPI. Take `<commit>` from the
[list of commits](https://github.com/bitplorer/ux-bridges/commits/main):

```bash
pip install "ux-bridges @ git+https://github.com/bitplorer/ux-bridges.git@<commit>"
```

It brings ux-dom and ux-channel at the commits in `pyproject.toml`. pip refuses it next to a
ux-compose with other ones, so take commits of the two from about the same time.

Load the bridge and the adapters that you use, in this order, in `document.py`:

```python
from ux_bridges import adapters

document.use(Channel.optional(bridge=True), adapters("chart", "sortable"))
```

## A list that the visitor sorts

`routes/tasks.py`:

```python
from ux_bridges import sortable
from ux_compose import Component, MorphState, action, bind, section, update_with

TASKS = {"a": "Buy linen", "b": "Cut the cloth", "c": "Sew"}


class Tasks(Component):
    id = "tasks"
    order = MorphState(["a", "b", "c"])

    @action
    def reorder(self, order: list[str]):
        if sorted(order) == sorted(TASKS):  # it comes from the browser
            self.order = order
        return update_with(self)

    def render(self):
        items = [(key, TASKS[key]) for key in self.order]
        return section(sortable("task-list", items, on_change=bind(self.reorder), label="Tasks"), id=self.id)
```

- The visitor drags an item with the mouse or a finger, or focuses it and presses Alt with the
  up or down arrow.
- `reorder` runs once for each move. What it paints is shown. If it refuses, the old order
  comes back.
- New items from the server appear at once, or after the drag if the visitor is in one.
- Texts are shown as text, never as HTML. Style the list with `class_name` and `item_class`.
- Without `on_change` the list cannot be sorted. With it, it has at most 500 items: more raise
  `ValueError`, because ux-channel takes no longer list in one call.
- For another language set `hint` and `moved`, which a screen reader says.

## A chart

`routes/sales.py`:

```python
from ux_bridges import chart
from ux_compose import Component, MorphState, action, bind, p, section, update_with

MONTHS = ["Jan", "Feb", "Mar"]
SALES = [12000, 18500, 9900]


class Sales(Component):
    id = "sales"
    month = MorphState("")

    @action
    def open(self, dataset: int, index: int):
        if 0 <= index < len(MONTHS):  # it comes from the browser
            self.month = MONTHS[index]
        return update_with(self)

    def render(self):
        return section(
            chart(
                "sales-chart",
                "bar",
                {"labels": MONTHS, "datasets": [{"label": "Sales", "data": SALES}]},
                options={"scales": {"y": {"ticks": {"format": {"style": "currency", "currency": "INR"}}}}},
                label="Sales per month, highest in February",
                on_click=bind(self.open),
            ),
            p(self.month or "Choose a month"),
            id=self.id,
        )
```

- Type, data and options are those of the [Chart.js documentation](https://www.chartjs.org/docs/4.4.1/),
  as Python values. New data moves the chart that is there.
- `label` is what a screen reader says, and what shows until the chart is there. Put the
  message of the chart into it.
- With `on_click` the visitor clicks a point, or chooses one with the arrow keys and presses
  Enter. Leave it out for a chart that is only looked at.

**What is not possible:** an option that needs a JavaScript function. A Python function raises
`TypeError`, and a string is never run as code. That leaves out:

- tooltip and axis texts of your own. For numbers, `ticks.format` takes the options of
  `Intl.NumberFormat`, and `locale` sets the language.
- colours by function. Give a list with one colour for each point.
- gradients, plugins of others and the time axis, which needs one more library.

## Where the library comes from

From jsDelivr, at the version in the table, and only if its hash is right. The CSP of
ux-dom's `Csp.auto()` allows that. To serve it yourself, load your own copy in a script tag
of the page: an adapter takes the library that is there.

## What belongs here

| What | Where |
|------|-------|
| One adapter and one Python function for each JavaScript library | here |
| `ux-bridge.js`, the wire format, signed actions | [ux-channel](https://github.com/bitplorer/ux-channel) |
| `Component`, state, `bind` | [ux-compose](https://github.com/bitplorer/ux-compose) |
| Components without a JavaScript library | [ux-components](https://github.com/bitplorer/ux-components) |

## License

[MIT](LICENSE)
