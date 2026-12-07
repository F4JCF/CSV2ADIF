"""Mises à jour depuis les « Releases » GitHub (comme JCF Portable et CAT Pilot).

Chaque version publiée par l'action GitHub (étiquette vX.Y.Z) porte CSV2ADIF.exe. Le logiciel compare son numéro
de version à la dernière publication, télécharge l'exe, vérifie son empreinte SHA-256, puis un petit script le met
en place une fois le logiciel fermé et le relance.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request

from PySide6.QtCore import QObject, Signal

from csv2adif import VERSION
from csv2adif.i18n import tr

REPO = "F4JCF/CSV2ADIF"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGE = f"https://github.com/{REPO}/releases/latest"
HEADERS = {"User-Agent": f"CSV2ADIF/{VERSION}", "Accept": "application/vnd.github+json"}
EXE_ASSET = "CSV2ADIF.exe"
APPIMAGE_ASSET = "CSV2ADIF-x86_64.AppImage"


def parse_version(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:3]) or (0,)


def is_newer(remote, local=VERSION):
    return parse_version(remote) > parse_version(local)


def appimage_path():
    """Chemin de l'AppImage en cours d'exécution (Linux), ou ""."""
    p = os.environ.get("APPIMAGE", "")
    return p if p and os.path.isfile(p) else ""


def install_kind():
    """'exe' (Windows), 'appimage' (Linux) ou '' (paquet .deb ou sources : mise à jour par la page web)."""
    if not getattr(sys, "frozen", False):
        return ""
    if sys.platform == "win32":
        return "exe"
    p = appimage_path()
    return "appimage" if p and os.access(os.path.dirname(p), os.W_OK) else ""


def can_self_update():
    return bool(install_kind())


def wanted_asset():
    return {"exe": EXE_ASSET, "appimage": APPIMAGE_ASSET}.get(install_kind())


class Updater(QObject):
    checked = Signal(object, bool)        # infos de la dernière version (ou exception), vérification manuelle ?
    progress = Signal(int, int)
    downloaded = Signal(object)           # chemin du fichier téléchargé (ou exception)

    def check(self, manual=False):
        threading.Thread(target=self._check, args=(manual,), daemon=True).start()

    def _check(self, manual):
        try:
            req = urllib.request.Request(API, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=15) as r:
                rel = json.loads(r.read().decode("utf-8"))
            name = wanted_asset()
            asset = next((a for a in rel.get("assets", []) if a.get("name") == name), None) if name else None
            self.checked.emit({"version": rel.get("tag_name", "").lstrip("v"), "title": rel.get("name") or "",
                               "notes": rel.get("body") or "", "page": rel.get("html_url") or PAGE,
                               "url": asset and asset.get("browser_download_url"),
                               "size": asset and asset.get("size"),
                               "sha256": (asset.get("digest") or "").replace("sha256:", "") if asset else ""},
                              manual)
        except urllib.error.HTTPError as e:
            msg = tr("aucune version n'est encore publiée") if e.code == 404 else tr("erreur HTTP {v}", v=e.code)
            self.checked.emit(RuntimeError(msg), manual)
        except Exception as e:  # noqa: BLE001
            self.checked.emit(e, manual)

    def download(self, info):
        threading.Thread(target=self._download, args=(info,), daemon=True).start()

    def _download(self, info):
        try:
            if install_kind() == "appimage":
                dest = os.path.join(os.path.dirname(appimage_path()), f".CSV2ADIF_{info['version']}.part")
            else:
                dest = os.path.join(tempfile.gettempdir(), f"CSV2ADIF_{info['version']}.exe")
            req = urllib.request.Request(info["url"], headers={"User-Agent": HEADERS["User-Agent"]})
            h = hashlib.sha256()
            with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as f:
                total = int(r.headers.get("Content-Length") or info.get("size") or 0)
                done = 0
                while chunk := r.read(256 * 1024):
                    f.write(chunk)
                    h.update(chunk)
                    done += len(chunk)
                    self.progress.emit(done, total)
            if total and done != total:
                raise RuntimeError(tr("fichier incomplet"))
            if info.get("sha256") and h.hexdigest().lower() != info["sha256"].lower():
                raise RuntimeError(tr("l'empreinte du fichier ne correspond pas : téléchargement corrompu"))
            self.downloaded.emit(dest)
        except Exception as e:  # noqa: BLE001
            self.downloaded.emit(e)


def _clean_env():
    """Environnement d'une NOUVELLE instance (sinon l'exe relancé réutilise le dossier temporaire supprimé)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_MEI", "_PYI"))}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def install_and_restart(new_file):
    """Script qui attend la fermeture du logiciel, remplace l'exe (ou l'AppImage) et le relance."""
    if install_kind() == "appimage":
        target = appimage_path()
        os.chmod(new_file, 0o755)
        script = (f"while kill -0 {os.getpid()} 2>/dev/null; do sleep 0.5; done\n"
                  f'mv -f "{new_file}" "{target}" && chmod +x "{target}"\nexec "{target}"')
        subprocess.Popen(["sh", "-c", script], env=_clean_env(), start_new_session=True, close_fds=True)
        return
    exe = sys.executable
    image = os.path.basename(exe)
    bat = os.path.join(tempfile.gettempdir(), "csv2adif_maj.bat")
    body = "@echo off\n"
    for pid in sorted({os.getpid(), os.getppid()}):
        body += (f":attente{pid}\n"
                 f'tasklist /FI "PID eq {pid}" /FI "IMAGENAME eq {image}" 2>nul | find " {pid} " >nul && '
                 f"(ping -n 2 127.0.0.1 >nul & goto attente{pid})\n")
    body += f"""ping -n 2 127.0.0.1 >nul
set essai=0
:copie
move /y "{new_file}" "{exe}" >nul 2>&1 && goto relance
set /a essai+=1
if %essai% lss 20 (ping -n 2 127.0.0.1 >nul & goto copie)
:relance
start "" "{exe}"
del "%~f0"
"""
    with open(bat, "w", encoding="mbcs") as f:
        f.write(body)
    flags = 0x08000000 | 0x00000200          # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    try:
        subprocess.Popen(["cmd", "/c", bat], env=_clean_env(), creationflags=flags | 0x01000000, close_fds=True)
    except OSError:
        subprocess.Popen(["cmd", "/c", bat], env=_clean_env(), creationflags=flags, close_fds=True)
