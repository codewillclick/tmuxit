#!/usr/bin/env python3
"""tmuxit — initialize tmux sessions from a config file."""

import json
import os
import subprocess
import sys

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


STARTER_CONFIG = """\
session: my-project
windows:
  - name: editor
    layout: "v ( . h )"
    panes:
      - dir: ~
        commands:
          - vim .
      - .
      - dir: /tmp
  - name: server
    panes:
      - dir: ~/git
        commands:
          - echo wut up, foo
"""


# ── Layout parser ──────────────────────────────────────────────────────────────

class ParseError(Exception):
    pass


def tokenize(s):
    tokens = []
    for ch in s:
        if ch in ' \t\n':
            continue
        if ch in ('v', 'h', '.', '(', ')'):
            tokens.append(ch)
        else:
            raise ParseError(f"Unknown character in layout: {ch!r}")
    return tokens


def parse_layout(layout_str):
    """Parse layout string into a tree: (direction, left, right) | None for '.'."""
    if not layout_str or not layout_str.strip():
        return None

    tokens = tokenize(layout_str)
    pos = [0]

    def peek():
        return tokens[pos[0]] if pos[0] < len(tokens) else None

    def consume(expected=None):
        if pos[0] >= len(tokens):
            raise ParseError("Unexpected end of layout string")
        tok = tokens[pos[0]]
        if expected is not None and tok != expected:
            raise ParseError(f"Expected {expected!r}, got {tok!r}")
        pos[0] += 1
        return tok

    def parse_body():
        tok = peek()
        if tok == '.':
            consume()
            return None
        if tok in ('v', 'h'):
            return parse_expr()
        raise ParseError(f"Expected body ('.' or split), got {tok!r}")

    def parse_expr():
        direction = consume()
        left, right = None, None
        if peek() == '(':
            consume('(')
            left = parse_body()
            right = parse_body()
            consume(')')
        return (direction, left, right)

    tree = parse_expr()
    if pos[0] < len(tokens):
        raise ParseError(f"Unexpected token after expression: {tokens[pos[0]]!r}")
    return tree


# ── Tmux interface ─────────────────────────────────────────────────────────────

def tmux(*args):
    r = subprocess.run(['tmux'] + list(args), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"tmux {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()


def session_exists(name):
    return subprocess.run(
        ['tmux', 'has-session', '-t', name], capture_output=True
    ).returncode == 0


def unique_session_name(base):
    if not session_exists(base):
        return base
    i = 1
    while session_exists(f"{base}-{i}"):
        i += 1
    return f"{base}-{i}"


def get_initial_pane_id(session, window_idx):
    return tmux(
        'list-panes', '-t', f'{session}:{window_idx}', '-F', '#{pane_id}'
    ).splitlines()[0]


def resolve_dir(path, base):
    """Resolve path against base; absolute paths and ~ expand in place."""
    if not path:
        return None
    expanded = os.path.expanduser(path)
    if os.path.isabs(expanded):
        return expanded
    return os.path.normpath(os.path.join(base, path))


def list_panes_by_index(session, window_idx):
    """Return [(index, pane_id), ...] sorted by index."""
    out = tmux(
        'list-panes', '-t', f'{session}:{window_idx}', '-F', '#{pane_index} #{pane_id}'
    )
    pairs = []
    for line in out.splitlines():
        if line.strip():
            idx_str, pid = line.split()
            pairs.append((int(idx_str), pid))
    pairs.sort()
    return pairs


def execute_splits(node, pane_id):
    """Walk the layout tree and execute splits. Side-effects only."""
    if node is None:
        return
    direction, left, right = node
    flag = '-v' if direction == 'v' else '-h'
    new_pane_id = tmux('split-window', flag, '-t', pane_id, '-P', '-F', '#{pane_id}')
    execute_splits(left, pane_id)
    execute_splits(right, new_pane_id)


def apply_pane_config(target, cfg):
    if cfg.get('dir'):
        tmux('send-keys', '-t', target, f"cd {cfg['dir']}", 'Enter')
    if cfg.get('resize'):
        tmux('resize-pane', '-t', target, *cfg['resize'].split())
    for cmd in cfg.get('commands') or []:
        tmux('send-keys', '-t', target, cmd, 'Enter')


def setup_window(session, window_idx, window_cfg, cwd):
    import time
    tree = parse_layout(window_cfg.get('layout', ''))
    pane_cfgs = window_cfg.get('panes', [])

    window_dir = resolve_dir(window_cfg.get('dir'), cwd)
    base_dir = window_dir or cwd

    initial_pane = get_initial_pane_id(session, window_idx)
    if tree is not None:
        execute_splits(tree, initial_pane)

    time.sleep(0.1)  # let shells start before sending keys

    for idx, pane_id in list_panes_by_index(session, window_idx):
        if idx < len(pane_cfgs):
            cfg = pane_cfgs[idx]
            if cfg is None or cfg == '.':
                continue
        else:
            cfg = {}
        effective_dir = resolve_dir(cfg.get('dir'), base_dir) if cfg.get('dir') else window_dir
        if effective_dir:
            cfg = {**cfg, 'dir': effective_dir}
        if not cfg:
            continue
        target = f'{session}:{window_idx}.{idx}'
        apply_pane_config(target, cfg)


# ── Config loading ─────────────────────────────────────────────────────────────

def load_config(path):
    with open(path) as f:
        content = f.read()
    if path.endswith('.json'):
        return json.loads(content)
    if HAS_YAML:
        return yaml.safe_load(content)
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        sys.exit("pyyaml not installed; provide a .json config or: pip install pyyaml")


def collect_dirs(cfg, cwd):
    dirs = []
    for win in cfg.get('windows', []):
        window_dir = resolve_dir(win.get('dir'), cwd)
        base_dir = window_dir or cwd
        if window_dir:
            dirs.append(window_dir)
        for pane in win.get('panes', []):
            if isinstance(pane, dict) and pane.get('dir'):
                dirs.append(resolve_dir(pane['dir'], base_dir))
    return dirs


def check_dirs(dirs, verbose):
    missing = []
    for d in dirs:
        exists = os.path.isdir(d)  # already absolute after resolve_dir
        if verbose:
            print(f"  {'✓' if exists else '✗'} {d}")
        if not exists:
            missing.append(d)
    return missing


# ── Entry point ────────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'init':
        print(STARTER_CONFIG, end='')
        return

    import argparse
    parser = argparse.ArgumentParser(description='Initialize a tmux session from a config file.')
    parser.add_argument('config', nargs='?', default='tmuxit.yaml')
    parser.add_argument('--strict', action='store_true', help='Abort if any configured dir is missing')
    parser.add_argument('--verbose', action='store_true', help='Print directory existence checklist')
    args = parser.parse_args()

    cfg = load_config(args.config)
    cwd = os.getcwd()

    if args.strict or args.verbose:
        dirs = collect_dirs(cfg, cwd)
        if args.verbose:
            print("Directories:")
        missing = check_dirs(dirs, args.verbose)
        if missing:
            if not args.verbose:
                for d in missing:
                    print(f"  ✗ {d}", file=sys.stderr)
            sys.exit(1)

    session = unique_session_name(cfg.get('session', 'tmuxit'))
    windows = cfg.get('windows', [])
    if not windows:
        sys.exit("No windows defined in config")

    first = windows[0]
    tmux('new-session', '-d', '-s', session, '-n', first.get('name', 'main'))
    setup_window(session, 0, first, cwd)

    for i, win in enumerate(windows[1:], start=1):
        tmux('new-window', '-t', session, '-n', win.get('name', f'window{i}'))
        setup_window(session, i, win, cwd)

    tmux('select-window', '-t', f'{session}:0')

    if os.environ.get('TMUX'):
        print(f"Session '{session}' created. Attach with: tmux attach -t {session}")
    else:
        os.execlp('tmux', 'tmux', 'attach-session', '-t', session)


if __name__ == '__main__':
    main()
