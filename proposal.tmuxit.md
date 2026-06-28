# tmuxit — Implementation Proposal

> Source of truth for implementation. Design intent lives in `doc.tmuxit.md`.


## Overview

A Python CLI that reads a config file (JSON or YAML) and initializes a fresh tmux session with a specified window/pane layout, working directories, and startup commands.


## CLI

```
tmuxit [config]           # run config file (default: tmuxit.yaml in cwd)
tmuxit init               # write a starter config to stdout
tmuxit @                  # list available named profiles
tmuxit @<name>            # run conf.<name>.yaml from the tmuxit install directory
```

Flags:

| Flag | Description |
|------|-------------|
| `--strict` | Abort if any configured directory does not exist |
| `--verbose` | Print a checklist of directory existence checks |


## Config Format

YAML or JSON. Top level:

```yaml
session: my-project
windows:
  - name: editor
    dir: ~/project
    layout: "v ( . h )"
    panes:
      - commands: [nvim .]
      - .
      - dir: ~/project/api
        resize: "-L 20"
```


## Config Schema

### Top level

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `session` | string | yes | tmux session name |
| `windows` | list | yes | ordered list of windows |

### Window

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `name` | string | yes | window name |
| `dir` | string | no | default working directory for all panes in this window |
| `layout` | string | no | split shorthand (see below); omit for single pane |
| `panes` | list | no | pane config entries (see below) |

### Pane entry

Each entry corresponds to a pane by tmux index order (the order shown by `prefix + q`). Entries are applied iteratively; trailing panes with no entry receive no configuration. Use `"."` to skip a pane in the middle.

| Key | Type | Required | Description |
|-----|------|----------|-------------|
| `dir` | string | no | working directory for this pane; overrides window-level `dir` |
| `note` | string | no | message displayed via `clear; echo -e "...\n"` before any commands run |
| `commands` | list of strings | no | commands sent to pane in order |
| `resize` | string | no | tmux resize argument, e.g. `"-L 30"` or `"-U 10"` |


## Layout Shorthand

A string that describes the pane split tree for a window.

### Tokens

| Token | Meaning |
|-------|---------|
| `v` | Split the current pane vertically (left / right) |
| `h` | Split the current pane horizontally (top / bottom) |
| `( ... )` | Enter scope of the pair produced by the preceding split |
| `.` | Skip this pane — do nothing to it |

### Pair ordering inside `( ... )`

Every split produces a pair. Inside the parens, the **first** token refers to the left or top pane; the **second** token refers to the right or bottom pane.

### Example: `v ( . h )`

```
Step 1 — start:     [ A ]
Step 2 — v:         [ A | B ]
Step 3 — ( . h ):
  . → skip A
  h → split B:      [ A | B ]
                         [ B | C ]

Final layout:
  +-------+---+
  |       | B |
  |   A   +---+
  |       | C |
  +-------+---+

Pane indices (cmd+b+q order): A=0, B=1, C=2
```

### Notes

- A split token with no following `( )` means neither resulting pane is further split.
- `( . . )` is valid but a no-op — both panes are skipped.
- Nesting is unlimited: `v ( h ( v . ) . )` is legal.


## Session Handling

- Always creates a **fresh** session — this is an initializer, not a state manager.
- If a session named `<session>` already exists, the new session is named `<session>-1`, `<session>-2`, etc.


## Strict Mode & Directory Checks

When `--strict` is set, all `dir` values across all panes are resolved and checked **before** any tmux commands run.

- **`--verbose`**: print a checklist to stdout (✓ exists / ✗ missing) then abort if any are missing.
- **Without `--verbose`**: print only the missing paths and abort.
- Without `--strict`: missing directories are not checked; tmux will simply open panes in the fallback directory.


## Implementation Notes

- Use `subprocess` to invoke `tmux` directly — no third-party tmux library.
- Parse YAML with `pyyaml`; JSON with stdlib `json`.
- The layout string is parsed with a recursive descent parser over the token stream.
- Pane indexing must be derived from the split tree in the same order tmux assigns indices, so the pane array lines up correctly.
