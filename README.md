# Glimmer

A Spotlight-style launcher for Linux Mint Cinnamon, part of the MacMint family (WaveDock · GlassDeck · Glimmer).

Press the shortcut (default **Super+Space**), type, press Enter.

| Type | You get |
|---|---|
| `fire` | apps, ranked by how well they match and how often you use them |
| `2+3*4`, `sqrt(16)`, `15% of 200` | a calculator; Enter copies the answer |
| `sleep`, `lock`, `dark` | system actions (Lock, Sleep, Log Out, Restart, Shut Down, Dark Mode) |
| a window's name | switch to that window (needs `wmctrl`) |
| a file or folder name | files under your home folder (depth 5, no hidden folders) |
| `> command` | run a shell command in a terminal |
| anything else | search the web (DuckDuckGo by default) |

Keys: ↑ ↓ / Tab move · Enter opens · Ctrl+1…9 opens that row · Esc clears, then closes.

## Use
```
glimmer                  # start in the background (add --autostart to start at login)
glimmer --toggle         # open / close
glimmer --bind "<Super>space"   # set the shortcut (refuses one already in use); glimmer --shortcut shows it
glimmer --unbind
glimmer --autostart | --no-autostart
glimmer --query "text"   # open with text typed in
```
Settings live in `~/.config/glimmer/config.json` (`files`, `windows`, `system`, `web`, `calc`, `max_results`, `engine`, `width`, `background` = `white`|`system`|`dark`|`custom` with `bg_color`/`bg_opacity`, `border` = `accent`|`custom`|`none` with `border_color`/`border_opacity`, `shadow` = `macmint`|`custom`|`off` with `shadow_size`/`shadow_offset`/`shadow_opacity`, `exclude_ext`). With MacMint installed, change them in MacMint Settings → Features → Glimmer (arrow); the shadow follows MacMint's window shadow by default.
Everything stays on your machine; the only network use is the web search you choose to run.

MIT licence.
