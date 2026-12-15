#!/usr/bin/env bash
# Open clipmenu clipboard history in Everforest Rofi (compact 150%-scaled layout)

export CM_LAUNCHER=rofi
export CM_HISTLENGTH=20

exec clipmenu -i -p "Clipboard" -theme-str '* {font: "Roboto 10";} window {width: 540px;} listview {lines: 8;} element {padding: 5px 10px; border-radius: 10px;} entry {placeholder: "Search clipboard...";}'
