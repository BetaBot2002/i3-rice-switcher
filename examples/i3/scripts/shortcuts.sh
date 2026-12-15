#!/usr/bin/env bash
# Dynamically parse ~/.config/i3/config (following include directives) and show shortcuts in Rofi

CONFIG="${1:-$HOME/.config/i3/config}"

python3 - "$CONFIG" <<'PY' | rofi -dmenu -i -markup-rows -no-custom -p "Shortcuts" -theme-str '* {font: "Maple Mono 11";} window {width: 960px;} listview {lines: 14;} entry {placeholder: "Search shortcuts...";} element selected.normal {background-color: #01497c; border: 1px; border-color: #61a5c2; text-color: #a9d6e5;}'
import html, os, re, sys

def read_config_lines(path, seen=None):
    if seen is None:
        seen = set()
    real = os.path.realpath(os.path.expanduser(path))
    if real in seen or not os.path.isfile(real):
        return []
    seen.add(real)
    out = []
    for line in open(real, encoding="utf-8").read().splitlines():
        m_inc = re.match(r'^\s*include\s+(.+)$', line)
        if m_inc:
            inc_path = m_inc.group(1).strip().strip('"').strip("'")
            out.extend(read_config_lines(inc_path, seen))
        else:
            out.append(line)
    return out

lines = read_config_lines(sys.argv[1])
variables = {}
for raw in lines:
    m_set = re.match(r'^\s*set\s+(\$\S+)\s+(.+)$', raw)
    if m_set:
        variables[m_set.group(1)] = m_set.group(2).strip()

mode = None
entries = []
for raw in lines:
    line = raw.strip()
    if not line or line.startswith("#"):
        continue
    m_mode = re.match(r'^mode\s+"([^"]+)"\s*\{', line)
    if m_mode:
        mode = m_mode.group(1)
        continue
    if line == "}":
        mode = None
        continue
    m = re.match(r'^bindsym\s+(?:--\S+\s+)*(\S+)\s+(.+)$', line)
    if not m:
        continue
    key, cmd = m.group(1), m.group(2)
    key = key.replace("$mod", "Super").replace("semicolon", ";").replace("slash", "/")
    cmd = re.sub(r'^exec\s+(?:--no-startup-id\s+)?', '', cmd)
    for k, v in variables.items():
        if k != "$mod":
            cmd = cmd.replace(k, v)
    cmd = re.sub(r'^env\s+\S+\s+', '', cmd)
    if len(cmd) > 68:
        cmd = cmd[:65] + "..."
    prefix = f"[{mode}] " if mode else ""
    entries.append(
        f"<span foreground='#89c2d9' weight='bold'>{html.escape(prefix + key):<28}</span>  "
        f"<span foreground='#a9d6e5'>{html.escape(cmd)}</span>"
    )

print("\n".join(entries))
PY
