#!/usr/bin/env bash
# Build dist/glimmer_<version>_all.deb
set -euo pipefail
umask 022
SRC="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="$(python3 -c "import sys; sys.path.insert(0, '$SRC'); import glimmer; print(glimmer.__version__)")"
BUILD="$(mktemp -d)"; ROOT="$BUILD/glimmer"; trap 'rm -rf "$BUILD"' EXIT
install -d "$ROOT/DEBIAN" "$ROOT/usr/lib/glimmer" "$ROOT/usr/bin" "$ROOT/usr/share/applications" \
  "$ROOT/usr/share/icons/hicolor/scalable/apps" "$ROOT/usr/share/doc/glimmer"
cp -r "$SRC/glimmer" "$SRC/bin" "$ROOT/usr/lib/glimmer/"
find "$ROOT/usr/lib/glimmer" -name '__pycache__' -prune -exec rm -rf {} +
chmod 755 "$ROOT/usr/lib/glimmer/bin/glimmer"; find "$ROOT/usr/lib/glimmer/glimmer" -type f -exec chmod 644 {} +
ln -s ../lib/glimmer/bin/glimmer "$ROOT/usr/bin/glimmer"
install -m644 "$SRC/data/glimmer.svg" "$ROOT/usr/share/icons/hicolor/scalable/apps/"
install -m644 "$SRC/README.md" "$ROOT/usr/share/doc/glimmer/README.md"
cat > "$ROOT/usr/share/doc/glimmer/copyright" <<TXT
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: glimmer

Files: *
License: MIT
TXT
cat > "$ROOT/usr/share/applications/glimmer.desktop" <<TXT
[Desktop Entry]
Type=Application
Name=Glimmer
Comment=Spotlight-style launcher
Exec=glimmer --toggle
Icon=glimmer
Categories=Utility;
Keywords=search;launcher;spotlight;
StartupNotify=false
TXT
SIZE="$(du -sk "$ROOT/usr" | awk '{print $1}')"
cat > "$ROOT/DEBIAN/control" <<TXT
Package: glimmer
Version: $VERSION
Section: utils
Priority: optional
Architecture: all
Installed-Size: $SIZE
Depends: python3 (>= 3.8), python3-gi, python3-gi-cairo, python3-cairo, gir1.2-gtk-3.0
Recommends: wmctrl
Maintainer: Glimmer <noreply@example.invalid>
Homepage: https://github.com/papersciencemind-maker/glimmer
Description: Spotlight-style launcher for Linux Mint Cinnamon
 Type to open apps, switch windows, find files, do quick maths, run system actions
 or search the web. Squircle glass look that follows dark/light and your accent colour.
TXT
cat > "$ROOT/DEBIAN/postinst" <<'TXT'
#!/bin/sh
# an upgrade must not leave the old version running in the background; it starts again on the next use
pkill -f '/usr/bin/glimmer' 2>/dev/null || true
exit 0
TXT
chmod 755 "$ROOT/DEBIAN/postinst"
mkdir -p "$SRC/dist"
dpkg-deb --root-owner-group --build "$ROOT" "$SRC/dist/glimmer_${VERSION}_all.deb" >/dev/null
echo "built $SRC/dist/glimmer_${VERSION}_all.deb"
