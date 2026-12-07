#!/usr/bin/env bash
# Construit la version Linux : AppImage (un seul fichier à lancer) et paquet .deb (Linux Mint / Ubuntu).
# Exécuté par GitHub Actions sur Ubuntu 22.04 (compatible Linux Mint 21 et 22).
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(python3 -c "import re;print(re.search(r'VERSION = \"(.+?)\"', open('csv2adif/__init__.py').read())[1])")
rm -rf build dist out
mkdir -p out build

# 1) Application autonome (Python + Qt embarqués : rien à installer)
pyinstaller --noconfirm --clean --windowed --name csv2adif --paths . \
  --add-data "csv2adif/icon.png:csv2adif" \
  --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets \
  --exclude-module PySide6.Qt3DCore --exclude-module PySide6.QtQuick --exclude-module PySide6.QtQml \
  --exclude-module PySide6.QtMultimedia --exclude-module PySide6.QtCharts --exclude-module PySide6.QtPdf \
  --exclude-module tkinter \
  packaging/run.py
APP=dist/csv2adif
# Bibliothèque nécessaire à Qt 6 sur certaines Linux Mint
cp -L /usr/lib/x86_64-linux-gnu/libxcb-cursor.so.0 "$APP/_internal/" 2>/dev/null || true

# 2) AppImage
APPDIR=build/AppDir
mkdir -p "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/256x256/apps"
cp -a "$APP" "$APPDIR/usr/lib-csv2adif"
cp packaging/csv2adif.desktop "$APPDIR/"
cp packaging/csv2adif.desktop "$APPDIR/usr/share/applications/"
cp packaging/csv2adif.png "$APPDIR/csv2adif.png"
cp packaging/csv2adif.png "$APPDIR/usr/share/icons/hicolor/256x256/apps/"
cat > "$APPDIR/AppRun" <<'RUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib-csv2adif/csv2adif" "$@"
RUN
chmod +x "$APPDIR/AppRun"
if [ ! -x build/appimagetool ]; then
  wget -q -O build/appimagetool \
    https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x build/appimagetool
fi
ARCH=x86_64 build/appimagetool --appimage-extract-and-run "$APPDIR" "out/CSV2ADIF-x86_64.AppImage"

# 3) Paquet .deb (menu des applications, double-clic sur les fichiers CSV)
DEB=build/deb
mkdir -p "$DEB/DEBIAN" "$DEB/opt" "$DEB/usr/bin" "$DEB/usr/share/applications" \
         "$DEB/usr/share/icons/hicolor/256x256/apps"
cp -a "$APP" "$DEB/opt/csv2adif"
ln -s /opt/csv2adif/csv2adif "$DEB/usr/bin/csv2adif"
cp packaging/csv2adif.desktop "$DEB/usr/share/applications/"
cp packaging/csv2adif.png "$DEB/usr/share/icons/hicolor/256x256/apps/"
SIZE=$(du -sk "$DEB" | cut -f1)
cat > "$DEB/DEBIAN/control" <<CTRL
Package: csv2adif
Version: $VERSION
Section: hamradio
Priority: optional
Architecture: amd64
Depends: libxcb-cursor0, libegl1, libxkbcommon-x11-0
Installed-Size: $SIZE
Maintainer: F4JCF
Homepage: https://github.com/F4JCF/CSV2ADIF
Description: Convertisseur CSV vers ADIF pour radioamateurs
 Convertit un carnet de trafic au format CSV (tableur, autre logiciel)
 en fichier ADIF importable dans les logiciels de trafic, LoTW, eQSL.
CTRL
cat > "$DEB/DEBIAN/postinst" <<'POST'
#!/bin/sh
command -v update-desktop-database >/dev/null && update-desktop-database -q || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q /usr/share/icons/hicolor || true
exit 0
POST
chmod 755 "$DEB/DEBIAN/postinst"
dpkg-deb --root-owner-group --build "$DEB" "out/csv2adif_amd64.deb"
cp exemples/exemple.csv out/exemple.csv
ls -lh out
