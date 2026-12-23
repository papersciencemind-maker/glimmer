# Glimmer

A Spotlight-style launcher for Linux Mint Cinnamon, part of the MacMint family (WaveDock · GlassDeck · Glimmer).

Press the shortcut (default **Super+Space**), type, press Enter.

| Type | You get |
|---|---|
| `fire` | apps, ranked by how well they match and how often you use them |
| `2+3*4`, `sqrt(16)`, `15% of 200` | a calculator; Enter copies the answer |
| `10 km`, `5 cm to inch`, `100 f`, `60 km/h sang mph` | unit conversion (length, weight, temperature, volume, speed, area, data, time…); Enter copies the number |
| `sleep`, `lock`, `dark` | system actions (Lock, Sleep, Log Out, Restart, Shut Down, Dark Mode) |
| a window's name | switch to that window (needs `wmctrl`) |
| a file or folder name | files under your home folder (depth 5, no hidden folders) |
| a mistyped or related word | `firefx` finds Firefox; `image` also lists photo viewers and editors, `music` players, `browser` browsers… (matched on typos, app descriptions and app categories) |
| `> command` | run a shell command in a terminal |
| `yt cats`, `fb name`, `gh repo`… | a keyword, a space, then the text: searches that site directly (YouTube, Facebook, Google `g`, Maps `gm`, Wikipedia `wiki`, GitHub `gh`, Stack Overflow `so`, X `x`, Instagram `ig`, TikTok `tt`, Reddit `rd`, LinkedIn `li`, Amazon `az`, Shopee `sp`, Spotify `mp`, Translate `tr`…) |
| anything else | search the web (DuckDuckGo by default) |

Keys: ↑ ↓ / Tab move · Enter opens · F1…F12 (shown on each row; hold Fn if your laptop needs it) or Ctrl+1…9 opens that row · Esc clears, then closes.

## Use
```
glimmer                  # start in the background (add --autostart to start at login)
glimmer --toggle         # open / close
glimmer --bind "<Super>space"   # set the shortcut (refuses one already in use); glimmer --shortcut shows it
glimmer --unbind
glimmer --autostart | --no-autostart
glimmer --query "text"   # open with text typed in
```
Settings live in `~/.config/glimmer/config.json` (`files`, `windows`, `system`, `web`, `calc`, `max_results`, `engine`, `bangs` (your own keywords: `{"nf": ["Netflix", "https://www.netflix.com/search?q={q}"]}`; set one to `null` to remove it), `width`, `top` (8–50, % of the screen height from the top where the bar opens, default 28), `scale` (80–160, size of the search bar text, icons and rows in %), `fn_keys` = `plain`|`fn` (hints read "F1" or "Fn F1"), `background` = `white`|`system`|`dark`|`custom` with `bg_color`/`bg_opacity`, `border` = `accent`|`custom`|`none` with `border_color`/`border_opacity`, `exclude_ext`). With MacMint installed, change them in MacMint Settings → Features → Glimmer (arrow).
Everything stays on your machine; the only network use is the web search you choose to run.

MIT licence.
