# Security

Report a problem in a
[GitHub Security Advisory](https://github.com/bitplorer/ux-bridges/security/advisories/new)
or to **bitplorer@outlook.com**, not in a public issue.

Before 1.0 only the newest commit gets fixes.

- An adapter loads its library from a CDN at one exact version and only with the right
  hash. If the page has loaded the library already, the adapter takes that one.
- What a visitor does in a widget reaches the action as unsigned values, like the fields
  of a form. The action checks them.
- Who may run an action is decided by ux-channel, see
  [its repository](https://github.com/bitplorer/ux-channel).
