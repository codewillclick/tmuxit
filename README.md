# tmuxit

I think I'm getting a knack for claude dev; still prefer context engineering over full agentic akimbo.

---

**tmuxit** launches a tmux session from a config file. Stops your sessions from dying.

```
tmuxit [config]      # default: tmuxit.yaml in cwd
tmuxit init          # print a starter config to stdout
tmuxit @             # list named profiles
tmuxit @myproject    # run conf.myproject.yaml from the tmuxit install dir
```


## Basic example

```yaml
session: myproject
windows:
  - name: editor
    dir: ~/git/myproject
    panes:
      - commands:
          - nvim .
      - .
```

This creates a session called `myproject` with one window, two panes (from the `h` split), and opens nvim in the first. The second pane (`.`) is left alone.


## Layout

The `layout:` key describes how to split the window using a mini-language.

| Token | Meaning |
|-------|---------|
| `v` | split vertically (left / right) |
| `h` | split horizontally (top / bottom) |
| `( )` | scope into the pair produced by the preceding split |
| `.` | skip this pane |

Every split makes a pair. Inside `( )`, the first token is the left/top pane, the second is the right/bottom.

### `h ( v . )`

```
Start:      [ A ]
h:          [ A ]
            [ B ]
( v . ):
  v → split A:   [ A | C ]
                 [ B     ]
  . → skip B

Result:
  +---+---+
  | A | C |
  +---+---+
  |   B   |
  +-------+

Pane order (prefix+q): A=0, C=1, B=2
```

The `panes:` list maps to panes in that index order.


## Pane options

```yaml
panes:
  - note: "run the dev server here"   # displayed before commands, like a label
    dir: ~/git/myproject/api          # overrides the window-level dir
    commands:
      - source venv/bin/activate
      - python app.py
    resize: "-L 20"                   # passed to tmux resize-pane
  - .                                 # skip this pane entirely
```

`note:` clears the pane and prints the string — handy for reminding yourself what a pane is for. It runs before `commands:`.


## Full example

```yaml
session: webdev
windows:
  - name: frontend
    layout: h ( v . )
    dir: ~/git/myapp
    panes:
      - note: "editor"
        commands:
          - nvim .
      - note: "run claude"
        commands:
          - source venv/bin/activate
      - commands:
          - npm run dev

  - name: backend
    layout: v ( . h )
    dir: ~/git/myapp/api
    panes:
      - commands:
          - source venv/bin/activate
          - python app.py
      - .
      - commands:
          - source venv/bin/activate
```


## Named profiles

Put config files named `conf.<name>.yaml` in the tmuxit install directory and run them with `@`:

```
tmuxit @              # list available profiles
tmuxit @webdev        # runs conf.webdev.yaml
```


## Flags

| Flag | Effect |
|------|--------|
| `--strict` | abort before doing anything if any `dir` doesn't exist |
| `--verbose` | print a ✓/✗ checklist of all dirs (implies checking them) |


## Notes

- Always creates a **fresh** session — it's an initializer, not a state manager.
- If a session named `foo` already exists, the new one becomes `foo-1`, `foo-2`, etc.
- Requires `pyyaml` for YAML configs (`pip install pyyaml`); JSON works without it.
