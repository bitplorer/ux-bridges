# Changelog

## 0.2.0

The first number with a changelog. It needs ux-channel `f207b12` and ux-dom `4251606`, as ux-compose does.

- `sortable`: a list that the visitor sorts, with SortableJS. The new order runs an action of yours.
- `chart`: a chart with Chart.js, and an action for a click on a point.
- **Breaking, from ux-channel:** a Channel starts with `Channel(app)`; `Channel.boot(app)` is gone.
- **Breaking, from ux-channel:** a paint changes the elements that are there, on every page. A chart and a list stay when the page around them is painted.
