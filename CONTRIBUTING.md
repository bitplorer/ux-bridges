# Contributing

```bash
python3.14 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
mkdir ../ux-bridges-npm
npm install --prefix ../ux-bridges-npm --ignore-scripts sortablejs@1.15.2 chart.js@4.4.1
UX_BRIDGES_NPM=../ux-bridges-npm/node_modules pytest
ruff check .
```

The browser tests need Chrome 155 or newer. They fail without it; they do not skip.

- One library is one module in `src/ux_bridges/` and one adapter in `src/ux_bridges/static/`.
- An adapter names its library with an exact version and the hash of the file. A new version
  changes both, and the version in `.github/workflows/ci.yml` and above.
- What a visitor can do with the mouse also works with the keyboard.
- No components, no transport: those belong to ux-components and ux-channel.
- `pyproject.toml` pins ux-dom and ux-channel at the commits that ux-compose pins.
- CI installs only PyPI releases that are at least 14 days old.
- Work in a branch; never commit to `main` directly.
