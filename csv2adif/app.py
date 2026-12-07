"""Fenêtre principale de JCF CSV2ADIF."""
import json
import os
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QKeySequence, QPalette
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QMainWindow,
                               QMessageBox, QProgressDialog, QPushButton, QSplitter, QTableWidget,
                               QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget)

from csv2adif import APP_NAME, VERSION, core, i18n, updater
from csv2adif.i18n import tr

HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
ICON = HERE / "csv2adif" / "icon.png"
BLUE = "#1f5fa8"

STYLE = f"""
QMainWindow, QDialog, QMessageBox {{ background: #f3f6fa; color: #1b1b1b; }}
QMessageBox QLabel {{ color: #1b1b1b; }}
QGroupBox {{ font-weight: bold; color: {BLUE}; border: 1px solid #c9d6e6; border-radius: 6px;
            margin-top: 10px; padding: 8px 6px 6px 6px; background: white; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; }}
QPushButton {{ padding: 5px 12px; }}
QPushButton#big {{ background: {BLUE}; color: white; font-weight: bold; font-size: 11pt; padding: 8px 18px;
                  border-radius: 5px; border: none; }}
QPushButton#big:disabled {{ background: #9fb5cf; }}
QPushButton#big:hover {{ background: #2a72c4; }}
QHeaderView::section {{ background: #e4ecf6; padding: 3px; border: none; border-right: 1px solid #c9d6e6; }}
"""

PREVIEW_COLS = ["CALL", "QSO_DATE", "TIME_ON", "BAND", "FREQ", "MODE", "SUBMODE", "RST_SENT", "RST_RCVD"]
DEFAULT_FIXED = ["STATION_CALLSIGN", "OPERATOR", "MY_GRIDSQUARE", "TX_PWR"]
PREVIEW_MAX = 1000


def config_dir():
    base = os.environ.get("APPDATA") or os.path.join(Path.home(), ".config")
    p = Path(base) / "JCF-CSV2ADIF"
    p.mkdir(parents=True, exist_ok=True)
    return p


class Config(dict):
    def __init__(self):
        super().__init__()
        self.path = config_dir() / "config.json"
        try:
            self.update(json.loads(self.path.read_text("utf-8")))
        except Exception:  # noqa: BLE001
            pass

    def save(self):
        try:
            self.path.write_text(json.dumps(self, ensure_ascii=False, indent=1), "utf-8")
        except OSError:
            pass


def field_combo(value="", allow_datetime=True, parent=None):
    """Liste des champs ADIF (modifiable : un autre nom de champ peut être tapé)."""
    cb = QComboBox(parent)
    cb.setEditable(True)
    cb.setInsertPolicy(QComboBox.NoInsert)
    cb.addItem(tr("— ne pas convertir —"), core.IGNORE)
    for name, label in core.ADIF_FIELDS:
        if name == core.DATETIME and not allow_datetime:
            continue
        cb.addItem(f"{name} — {tr(label)}", name)
    set_combo_field(cb, value)
    cb.lineEdit().setCursorPosition(0)
    return cb


def set_combo_field(cb, value):
    i = cb.findData(value)
    if i >= 0:
        cb.setCurrentIndex(i)
    else:
        cb.setEditText(value)


def combo_field(cb):
    text = cb.currentText().strip()
    i = cb.currentIndex()
    if i >= 0 and cb.itemText(i) == text:
        return cb.itemData(i)
    return core.clean_field_name(text)


class MainWindow(QMainWindow):
    def __init__(self, start_file=None, check_updates=True):
        super().__init__()
        self.cfg = Config()
        self.data = None
        self.path = None
        self.result = None
        self.mapping_widgets = []
        self.setWindowTitle(f"{APP_NAME} {VERSION}")
        if ICON.exists():
            self.setWindowIcon(QIcon(str(ICON)))
        self.setAcceptDrops(True)
        self.resize(1250, 820)
        self._timer = QTimer(self, singleShot=True, interval=250, timeout=self.refresh_preview)
        self._build()
        self._load_options()
        self.updater = updater.Updater()
        self.updater.checked.connect(self._on_checked)
        self.updater.progress.connect(self._on_progress)
        self.updater.downloaded.connect(self._on_downloaded)
        if check_updates and self.cfg.get("check_updates", True) and "--test-start" not in sys.argv:
            QTimer.singleShot(2500, lambda: self.updater.check(False))
        if start_file:
            QTimer.singleShot(0, lambda: self.open_file(start_file))

    # ------------------------------------------------------------------ construction
    def _build(self):
        m = self.menuBar()
        fm = m.addMenu(tr("&Fichier"))
        a = QAction(tr("Ouvrir un fichier CSV…"), self, shortcut=QKeySequence.Open, triggered=self.choose_file)
        fm.addAction(a)
        self.act_save = QAction(tr("Convertir et enregistrer l'ADIF…"), self, shortcut=QKeySequence.Save,
                                triggered=self.save_adif, enabled=False)
        fm.addAction(self.act_save)
        fm.addSeparator()
        fm.addAction(QAction(tr("Quitter"), self, shortcut=QKeySequence.Quit, triggered=self.close))
        lm = m.addMenu(tr("&Langue") + (" / Language" if i18n.get_lang() == "fr" else " / Langue"))
        for code, name in i18n.LANGS.items():
            act = QAction(name, self, checkable=True, checked=(code == i18n.get_lang()))
            act.triggered.connect(lambda _=False, c=code: self.change_language(c))
            lm.addAction(act)
        hm = m.addMenu(tr("&Aide"))
        hm.addAction(QAction(tr("Mode d'emploi"), self, shortcut=QKeySequence.HelpContents, triggered=self.show_help))
        hm.addAction(QAction(tr("Rechercher une mise à jour"), self, triggered=lambda: self.updater.check(True)))
        self.act_auto = QAction(tr("Vérifier les mises à jour au démarrage"), self, checkable=True,
                                checked=self.cfg.get("check_updates", True), toggled=self._toggle_auto)
        hm.addAction(self.act_auto)
        hm.addSeparator()
        hm.addAction(QAction(tr("À propos"), self, triggered=self.about))

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(8, 0, 8, 8)

        banner = QLabel(f"<span style='font-size:17pt;font-weight:bold'>JCF CSV2ADIF</span>"
                        "&nbsp;&nbsp;<span style='font-size:10pt'>" + tr("Conversion de fichiers CSV en ADIF · version {v}", v=VERSION)
                        + "</span>")
        banner.setStyleSheet(f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {BLUE}, stop:1 #4f8fd8);"
                             "color: white; padding: 10px 14px; margin: 0 -8px 4px -8px;")
        root.addWidget(banner)

        # 1. Fichier
        g1 = QGroupBox(tr("1. Fichier CSV à convertir"))
        l1 = QHBoxLayout(g1)
        b = QPushButton(tr("📂  Ouvrir un fichier CSV…"))
        b.clicked.connect(self.choose_file)
        l1.addWidget(b)
        self.lbl_file = QLabel(tr("<i>Aucun fichier — cliquez sur « Ouvrir » ou glissez un fichier CSV dans la "
                                  "fenêtre.</i>"))
        self.lbl_file.setTextInteractionFlags(Qt.TextSelectableByMouse)
        l1.addWidget(self.lbl_file, 1)
        l1.addWidget(QLabel(tr("Séparateur :")))
        self.cb_delim = QComboBox()
        for label, d in (("Automatique", "auto"), ("Point-virgule ;", ";"), ("Virgule ,", ","),
                         ("Tabulation", "\t"), ("Barre |", "|")):
            self.cb_delim.addItem(tr(label), d)
        l1.addWidget(self.cb_delim)
        l1.addWidget(QLabel(tr("Encodage :")))
        self.cb_enc = QComboBox()
        for label, e in (("Automatique", "auto"), ("UTF-8", "utf-8"), ("Windows (ANSI)", "cp1252"),
                         ("ISO-8859-1", "latin-1")):
            self.cb_enc.addItem(tr(label), e)
        l1.addWidget(self.cb_enc)
        self.chk_header = QCheckBox(tr("1re ligne = titres des colonnes"), checked=True)
        l1.addWidget(self.chk_header)
        for w in (self.cb_delim, self.cb_enc):
            w.currentIndexChanged.connect(self.reload)
        self.chk_header.toggled.connect(self.reload)
        root.addWidget(g1)

        split = QSplitter(Qt.Vertical)
        top = QSplitter(Qt.Horizontal)

        # 2. Correspondance
        g2 = QGroupBox(tr("2. Correspondance des colonnes (proposée automatiquement, modifiable)"))
        l2 = QVBoxLayout(g2)
        self.tbl_map = QTableWidget(0, 3)
        self.tbl_map.setHorizontalHeaderLabels([tr("Colonne du CSV"), tr("Exemple de contenu"), tr("Champ ADIF")])
        hh = self.tbl_map.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.Fixed)
        self.tbl_map.setColumnWidth(2, 330)
        self.tbl_map.verticalHeader().setVisible(False)
        self.tbl_map.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tbl_map.setSelectionMode(QAbstractItemView.NoSelection)
        l2.addWidget(self.tbl_map)
        hl = QHBoxLayout()
        b = QPushButton(tr("Proposer à nouveau"))
        b.setToolTip(tr("Refaire la correspondance automatique d'après les titres des colonnes"))
        b.clicked.connect(lambda: self._fill_mapping(core.guess_mapping(self.data.headers, self.data.rows))
                          if self.data else None)
        hl.addWidget(b)
        hl.addStretch(1)
        hl.addWidget(QLabel(tr("<small>Obligatoires : indicatif, date, heure. Conseillés : bande ou fréquence, "
                               "mode.</small>")))
        l2.addLayout(hl)
        top.addWidget(g2)

        # 3. Réglages
        g3 = QGroupBox(tr("3. Réglages"))
        l3 = QVBoxLayout(g3)
        form = QFormLayout()
        self.cb_date = QComboBox()
        for k, v in core.DATE_ORDERS.items():
            self.cb_date.addItem(tr(v), k)
        form.addRow(tr("Format des dates :"), self.cb_date)
        self.cb_tz = QComboBox()
        self.cb_tz.addItem(tr("UTC (heure TU)"), False)
        self.cb_tz.addItem(tr("Heure locale française (convertie en UTC)"), True)
        form.addRow(tr("Heures du fichier :"), self.cb_tz)
        self.cb_freq = QComboBox()
        for k, v in core.FREQ_UNITS.items():
            self.cb_freq.addItem(tr(v), k)
        form.addRow(tr("Unité des fréquences :"), self.cb_freq)
        l3.addLayout(form)
        self.chk_ascii = QCheckBox(tr("Supprimer les accents (ADIF strict, conseillé pour LoTW / eQSL)"), checked=True)
        self.chk_rst = QCheckBox(tr("Compléter les reports absents (59 en phonie, 599 en CW)"))
        self.chk_keep = QCheckBox(tr("Garder aussi les QSO incomplets (sinon ils sont ignorés)"))
        for c in (self.chk_ascii, self.chk_rst, self.chk_keep):
            l3.addWidget(c)
        l3.addWidget(QLabel(tr("<b>Valeurs fixes</b> <small>(ajoutées à chaque QSO quand la colonne est vide)"
                               "</small>")))
        self.tbl_fixed = QTableWidget(0, 2)
        self.tbl_fixed.setHorizontalHeaderLabels([tr("Champ ADIF"), tr("Valeur")])
        self.tbl_fixed.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tbl_fixed.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tbl_fixed.verticalHeader().setVisible(False)
        self.tbl_fixed.setMinimumHeight(150)
        self.tbl_fixed.itemChanged.connect(self.schedule)
        l3.addWidget(self.tbl_fixed, 1)
        hl = QHBoxLayout()
        b = QPushButton(tr("+ Ajouter"))
        b.clicked.connect(lambda: self._add_fixed("", ""))
        hl.addWidget(b)
        b = QPushButton(tr("− Retirer"))
        b.clicked.connect(self._remove_fixed)
        hl.addWidget(b)
        hl.addStretch(1)
        l3.addLayout(hl)
        for w in (self.cb_date, self.cb_tz, self.cb_freq):
            w.currentIndexChanged.connect(self.schedule)
        for c in (self.chk_ascii, self.chk_rst, self.chk_keep):
            c.toggled.connect(self.schedule)
        top.addWidget(g3)
        top.setSizes([760, 470])
        split.addWidget(top)

        # 4. Aperçu
        g4 = QGroupBox(tr("4. Aperçu du résultat"))
        l4 = QVBoxLayout(g4)
        self.tbl_prev = QTableWidget(0, len(PREVIEW_COLS) + 3)
        self.tbl_prev.setHorizontalHeaderLabels([tr("Ligne"), tr("État")] + PREVIEW_COLS + [tr("Remarques")])
        self.tbl_prev.horizontalHeader().setStretchLastSection(True)
        self.tbl_prev.verticalHeader().setVisible(False)
        self.tbl_prev.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tbl_prev.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl_prev.setAlternatingRowColors(True)
        l4.addWidget(self.tbl_prev)
        split.addWidget(g4)
        split.setSizes([430, 330])
        root.addWidget(split, 1)

        bottom = QHBoxLayout()
        self.lbl_sum = QLabel("")
        self.lbl_sum.setWordWrap(True)
        bottom.addWidget(self.lbl_sum, 1)
        self.btn_save = QPushButton(tr("💾  Convertir et enregistrer l'ADIF…"), objectName="big", enabled=False)
        self.btn_save.clicked.connect(self.save_adif)
        bottom.addWidget(self.btn_save)
        root.addLayout(bottom)

    # ------------------------------------------------------------------ options
    def _load_options(self):
        o = self.cfg.get("options", {})
        for cb, key in ((self.cb_date, "date_order"), (self.cb_freq, "freq_unit"), (self.cb_tz, "local_time")):
            i = cb.findData(o.get(key))
            if i >= 0:
                cb.setCurrentIndex(i)
        self.chk_ascii.setChecked(o.get("ascii_only", True))
        self.chk_rst.setChecked(o.get("default_rst", False))
        self.chk_keep.setChecked(o.get("keep_incomplete", False))
        fixed = self.cfg.get("fixed") or [[f, ""] for f in DEFAULT_FIXED]
        self.tbl_fixed.blockSignals(True)
        for f, v in fixed:
            self._add_fixed(f, v)
        self.tbl_fixed.blockSignals(False)

    def options(self):
        fixed = {}
        for r in range(self.tbl_fixed.rowCount()):
            f = combo_field(self.tbl_fixed.cellWidget(r, 0))
            it = self.tbl_fixed.item(r, 1)
            v = it.text().strip() if it else ""
            if f and f != core.DATETIME and v:
                fixed[f] = v
        return core.Options(date_order=self.cb_date.currentData(), freq_unit=self.cb_freq.currentData(),
                            local_time=bool(self.cb_tz.currentData()), ascii_only=self.chk_ascii.isChecked(),
                            default_rst=self.chk_rst.isChecked(), keep_incomplete=self.chk_keep.isChecked(),
                            fixed=fixed)

    def _save_options(self):
        o = self.options()
        self.cfg["options"] = {"date_order": o.date_order, "freq_unit": o.freq_unit, "local_time": o.local_time,
                               "ascii_only": o.ascii_only, "default_rst": o.default_rst,
                               "keep_incomplete": o.keep_incomplete}
        rows = []
        for r in range(self.tbl_fixed.rowCount()):
            it = self.tbl_fixed.item(r, 1)
            rows.append([combo_field(self.tbl_fixed.cellWidget(r, 0)), it.text() if it else ""])
        self.cfg["fixed"] = rows
        if self.data:
            self.cfg.setdefault("mappings", {})[self._signature()] = self.mapping()
        self.cfg.save()

    def _add_fixed(self, f, v):
        r = self.tbl_fixed.rowCount()
        self.tbl_fixed.insertRow(r)
        cb = field_combo(f, allow_datetime=False)
        cb.currentTextChanged.connect(self.schedule)
        self.tbl_fixed.setCellWidget(r, 0, cb)
        self.tbl_fixed.setItem(r, 1, QTableWidgetItem(v))

    def _remove_fixed(self):
        r = self.tbl_fixed.currentRow()
        if r < 0:
            r = self.tbl_fixed.rowCount() - 1
        if r >= 0:
            self.tbl_fixed.removeRow(r)
            self.schedule()

    def change_language(self, lang):
        """Change la langue et reconstruit la fenêtre (le fichier ouvert et les réglages sont conservés)."""
        if lang == i18n.get_lang():
            return
        self._save_options()
        self.cfg["lang"] = lang
        self.cfg.save()
        i18n.set_lang(lang)
        w = MainWindow(self.path, check_updates=False)
        w.setGeometry(self.geometry())
        w.show()
        QApplication.instance().main_window = w
        self._closing_for_lang = True
        self.close()

    def _toggle_auto(self, on):
        self.cfg["check_updates"] = on
        self.cfg.save()

    # ------------------------------------------------------------------ fichier
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if urls:
            self.open_file(urls[0])

    def choose_file(self):
        start = self.cfg.get("last_dir", str(Path.home()))
        p, _ = QFileDialog.getOpenFileName(self, tr("Ouvrir un fichier CSV"), start,
                                           tr("Fichiers CSV / texte (*.csv *.txt *.tsv);;Tous les fichiers (*)"))
        if p:
            self.open_file(p)

    def open_file(self, p):
        self.path = p
        self.cfg["last_dir"] = str(Path(p).parent)
        self.reload(remember=True)

    def _signature(self):
        return "|".join(core._norm(h) for h in self.data.headers) if self.data else ""

    def reload(self, *_args, remember=False):
        if not self.path:
            return
        old = self.mapping() if self.data and not remember else None
        old_headers = self.data.headers if self.data else None
        try:
            self.data = core.read_csv(self.path, self.cb_delim.currentData(), self.cb_enc.currentData(),
                                      self.chk_header.isChecked())
        except Exception as e:  # noqa: BLE001
            self.data = None
            QMessageBox.warning(self, APP_NAME, tr("Impossible de lire le fichier :\n{v}", v=e))
            return
        d = self.data
        names = {";": tr("point-virgule"), ",": tr("virgule"), "\t": tr("tabulation"), "|": tr("barre")}
        self.lbl_file.setText(tr("<b>{f}</b> — {n} lignes, {c} colonnes (séparateur : {d}, encodage : {e})",
                                 f=Path(self.path).name, n=len(d.rows), c=len(d.headers),
                                 d=names.get(d.delimiter, d.delimiter), e=d.encoding))
        saved = self.cfg.get("mappings", {}).get(self._signature())
        if old and old_headers == d.headers:
            mapping = old
        elif saved and len(saved) == len(d.headers):
            mapping = saved
        else:
            mapping = core.guess_mapping(d.headers, d.rows)
        self._fill_mapping(mapping)

    def _fill_mapping(self, mapping):
        d = self.data
        self.tbl_map.setRowCount(0)
        self.mapping_widgets = []
        for i, h in enumerate(d.headers):
            self.tbl_map.insertRow(i)
            self.tbl_map.setItem(i, 0, QTableWidgetItem(h))
            ex = [r[i].strip() for r in d.rows[:200] if i < len(r) and r[i].strip()][:3]
            self.tbl_map.setItem(i, 1, QTableWidgetItem("   |   ".join(ex)))
            cb = field_combo(mapping[i] if i < len(mapping) else "")
            cb.currentTextChanged.connect(self.schedule)
            self.tbl_map.setCellWidget(i, 2, cb)
            self.mapping_widgets.append(cb)
        self.refresh_preview()

    def mapping(self):
        return [combo_field(cb) for cb in self.mapping_widgets]

    # ------------------------------------------------------------------ aperçu
    def schedule(self, *_):
        self._timer.start()

    def refresh_preview(self):
        if not self.data:
            return
        opts = self.options()
        mapping = self.mapping()
        for i, cb in enumerate(self.mapping_widgets):          # colonnes non converties en gris
            item = self.tbl_map.item(i, 0)
            item.setForeground(QColor("#999") if not mapping[i] else QColor("#000"))
        self.result = r = core.convert(self.data, mapping, opts)
        warn = {}
        for ln, msg in r.warnings:
            warn.setdefault(ln, []).append(msg)
        rows = [(ln, "warn" if ln in warn else "ok", q, warn.get(ln, [])) for ln, q in r.qsos]
        rows += [(ln, "err", {}, [msg]) for ln, msg in r.errors]
        rows.sort(key=lambda x: x[0])
        t = self.tbl_prev
        t.setUpdatesEnabled(False)
        t.setRowCount(0)
        t.setRowCount(min(len(rows), PREVIEW_MAX))
        colors = {"ok": None, "warn": QColor("#fff1d6"), "err": QColor("#fadbd8")}
        status = {"ok": tr("✔ prêt"), "warn": tr("⚠ à vérifier"), "err": tr("✖ ignorée")}
        for i, (ln, st, q, msgs) in enumerate(rows[:PREVIEW_MAX]):
            vals = [str(ln), status[st]] + [q.get(c, "") for c in PREVIEW_COLS] + ["; ".join(msgs)]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if colors[st]:
                    it.setBackground(colors[st])
                t.setItem(i, c, it)
        t.resizeColumnsToContents()
        t.setUpdatesEnabled(True)
        n, ne, nw = len(r.qsos), len(r.errors), len(warn)
        missing = [tr(f) for f, ok in (("indicatif", "CALL" in mapping or "CALL" in opts.fixed),
                                   ("date", {"QSO_DATE", core.DATETIME} & set(mapping)),
                                   ("heure", {"TIME_ON", core.DATETIME} & set(mapping))) if not ok]
        txt = "<b style='color:#1d7a33'>" + tr("{n} QSO prêts", n=n) + "</b>"
        if nw:
            txt += " · <b style='color:#b06a00'>" + tr("{n} à vérifier", n=nw) + "</b>"
        if ne:
            txt += " · <b style='color:#b3261e'>" + tr("{n} lignes ignorées", n=ne) + "</b>"
        if r.empty:
            txt += " · " + tr("{n} lignes vides", n=r.empty)
        if len(rows) > PREVIEW_MAX:
            txt += " <small>" + tr("(aperçu limité aux {n} premières lignes)", n=PREVIEW_MAX) + "</small>"
        if missing:
            txt += ("<br><b style='color:#b3261e'>" + tr("Aucune colonne pour : {v}", v=", ".join(missing)) + "</b> — "
                    + tr("choisissez le bon champ ADIF dans la liste (étape 2)."))
        self.lbl_sum.setText(txt)
        self.btn_save.setEnabled(n > 0)
        self.act_save.setEnabled(n > 0)

    # ------------------------------------------------------------------ enregistrement
    def save_adif(self):
        self._timer.stop()
        self.refresh_preview()
        if not self.result or not self.result.qsos:
            return
        r = self.result
        if r.errors:
            ans = QMessageBox.question(
                self, APP_NAME, tr("{e} ligne(s) ne peuvent pas être converties (voir les lignes en rouge dans l'aperçu) "
                                  "et seront ignorées.\n\nEnregistrer quand même les {n} QSO ?",
                                  e=len(r.errors), n=len(r.qsos)))
            if ans != QMessageBox.Yes:
                return
        src = Path(self.path)
        default = str(Path(self.cfg.get("save_dir", src.parent)) / (src.stem + ".adi"))
        p, _ = QFileDialog.getSaveFileName(self, tr("Enregistrer le fichier ADIF"), default,
                                           tr("Fichier ADIF (*.adi);;Tous les fichiers (*)"))
        if not p:
            return
        if not Path(p).suffix:
            p += ".adi"
        try:
            n = core.write_adif(p, r.qsos, self.options(), src.name)
        except OSError as e:
            QMessageBox.critical(self, APP_NAME, tr("Impossible d'enregistrer le fichier :\n{v}", v=e))
            return
        self.cfg["save_dir"] = str(Path(p).parent)
        self._save_options()
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Information)
        box.setText(tr("<b>{n} QSO enregistrés</b> dans :<br>{p}", n=n, p=p))
        if r.warnings:
            box.setInformativeText(tr("{n} QSO portent une remarque (en orange dans l'aperçu) : vérifiez-les dans "
                                      "votre logiciel de trafic.", n=len({ln for ln, _ in r.warnings})))
        folder = box.addButton(tr("Ouvrir le dossier"), QMessageBox.ActionRole)
        box.addButton(QMessageBox.Ok)
        box.exec()
        if box.clickedButton() is folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(p).parent)))

    def closeEvent(self, e):
        self._save_options()
        super().closeEvent(e)

    # ------------------------------------------------------------------ aide
    def show_help(self):
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Mode d'emploi — {v}", v=APP_NAME))
        dlg.resize(760, 640)
        lay = QVBoxLayout(dlg)
        tb = QTextBrowser()
        tb.setOpenExternalLinks(True)
        tb.setHtml(HELP_HTML_EN if i18n.get_lang() == "en" else HELP_HTML)
        lay.addWidget(tb)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        dlg.exec()

    def about(self):
        QMessageBox.about(self, APP_NAME,
                          f"<h3>{APP_NAME} {VERSION}</h3>"
                          + tr("<p>Conversion de fichiers CSV (tableur, carnet de trafic, export d'un autre "
                               "logiciel) en fichiers ADIF 3.1.4.</p>")
                          + tr("<p>Réalisé pour F4JCF — logiciel libre sous licence GPL v3.</p>")
                          + f"<p><a href='https://github.com/{updater.REPO}'>github.com/{updater.REPO}</a></p>")

    # ------------------------------------------------------------------ mises à jour
    def _on_checked(self, info, manual):
        if isinstance(info, Exception):
            if manual:
                QMessageBox.information(self, APP_NAME, tr("Impossible de vérifier les mises à jour :\n{v}", v=info))
            return
        if not updater.is_newer(info["version"]):
            if manual:
                QMessageBox.information(self, APP_NAME, tr("Vous avez la dernière version ({v}).", v=VERSION))
            return
        box = QMessageBox(self)
        box.setWindowTitle(tr("Mise à jour disponible"))
        box.setIcon(QMessageBox.Information)
        box.setText(tr("<b>{a} {v}</b> est disponible (vous avez la version {c}).", a=APP_NAME, v=info["version"], c=VERSION))
        box.setDetailedText(info.get("notes") or "")
        box.setInformativeText((info.get("notes") or "")[:600])
        auto = updater.can_self_update() and info.get("url")
        go = box.addButton(tr("Installer maintenant") if auto else tr("Ouvrir la page de téléchargement"),
                           QMessageBox.AcceptRole)
        box.addButton(tr("Plus tard"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is not go:
            return
        if not auto:
            QDesktopServices.openUrl(QUrl(info.get("page") or updater.PAGE))
            return
        self._progress = QProgressDialog(tr("Téléchargement de la nouvelle version…"), None, 0, 100, self)
        self._progress.setWindowTitle(APP_NAME)
        self._progress.setWindowModality(Qt.WindowModal)
        self._progress.show()
        self.updater.download(info)

    def _on_progress(self, done, total):
        if getattr(self, "_progress", None) and total:
            self._progress.setValue(int(done * 100 / total))

    def _on_downloaded(self, res):
        if getattr(self, "_progress", None):
            self._progress.close()
        if isinstance(res, Exception):
            QMessageBox.warning(self, APP_NAME, tr("La mise à jour a échoué :\n{v}", v=res))
            return
        self._save_options()
        updater.install_and_restart(res)
        QApplication.quit()


HELP_HTML = """
<h2>JCF CSV2ADIF — mode d'emploi</h2>
<p>Ce logiciel transforme un fichier <b>CSV</b> (tableau exporté d'Excel, de LibreOffice, d'un carnet de trafic
saisi à la main ou d'un autre logiciel) en fichier <b>ADIF</b> (.adi), le format d'échange de tous les logiciels
de trafic radioamateur (JCFLog, Log4OM, QLog, LoTW, eQSL, Club Log, QRZ.com…).</p>

<h3>1. Ouvrir le fichier CSV</h3>
<p>Cliquez sur <b>Ouvrir un fichier CSV</b> ou glissez le fichier dans la fenêtre. Le séparateur (point-virgule,
virgule, tabulation) et l'encodage des accents sont reconnus tout seuls ; vous pouvez les forcer si l'aperçu
paraît faux. Si votre fichier n'a pas de ligne de titres, décochez <i>1re ligne = titres des colonnes</i>.</p>
<p><b>Depuis Excel ou LibreOffice :</b> Fichier → Enregistrer sous → type <i>CSV (séparateur : point-virgule)</i>.</p>

<h3>2. Vérifier la correspondance des colonnes</h3>
<p>Pour chaque colonne du CSV, le logiciel propose le champ ADIF correspondant d'après son titre (Indicatif →
CALL, Date → QSO_DATE, Heure → TIME_ON, Fréquence → FREQ…). Corrigez avec la liste déroulante si besoin, ou
choisissez <i>— ne pas convertir —</i>. Vous pouvez aussi taper le nom de n'importe quel autre champ ADIF.</p>
<ul>
<li><b>Obligatoires :</b> indicatif (CALL), date (QSO_DATE) et heure (TIME_ON) — ou une seule colonne
<i>DATE + HEURE</i> si les deux sont ensemble (« 07/12/2026 20:30 »).</li>
<li><b>Conseillés :</b> bande (BAND) ou fréquence (FREQ), et mode (MODE).</li>
</ul>
<p>La correspondance est mémorisée : la prochaine fois qu'un fichier avec les mêmes colonnes est ouvert, elle est
reprise telle quelle.</p>

<h3>3. Réglages</h3>
<ul>
<li><b>Format des dates :</b> en automatique, 07/12/2026 est lu « 7 décembre » (ordre français). Choisissez
MM/JJ/AAAA pour un fichier américain. Sont aussi reconnus : 2026-12-07, 20261207, 7 déc. 2026, dates Excel.</li>
<li><b>Heures :</b> l'ADIF est toujours en UTC. Si votre carnet est en heure française, choisissez
<i>Heure locale française</i> : le logiciel retire 1 h (hiver) ou 2 h (été), en changeant la date si besoin.</li>
<li><b>Fréquences :</b> en automatique, 14.074 = MHz, 14074 = kHz, 14074000 = Hz. La bande est calculée à partir
de la fréquence quand elle manque.</li>
<li><b>Modes :</b> USB/LSB deviennent SSB + sous-mode, FT4 devient MFSK/FT4, PSK31 devient PSK/PSK31, C4FM et DMR
deviennent DIGITALVOICE, comme le demande la norme ADIF.</li>
<li><b>Supprimer les accents :</b> conseillé, certains sites (LoTW, eQSL) refusent les accents.</li>
<li><b>Valeurs fixes :</b> ajoutées à chaque QSO dont la colonne est vide — par exemple votre indicatif
(STATION_CALLSIGN), votre locator (MY_GRIDSQUARE), votre puissance (TX_PWR) ou une référence POTA
(MY_POTA_REF). Laissez la valeur vide pour ne rien ajouter.</li>
</ul>

<h3>4. Contrôler l'aperçu puis enregistrer</h3>
<p>Chaque ligne du CSV apparaît avec son état : <b>prêt</b> (blanc), <b>à vérifier</b> (orange : par exemple
bande différente de la fréquence, mode absent) ou <b>ignorée</b> (rouge : indicatif, date ou heure manquant ou
illisible). Le numéro de ligne correspond à celui du fichier CSV ouvert dans un tableur, pour corriger facilement.</p>
<p>Cliquez enfin sur <b>Convertir et enregistrer l'ADIF</b>, puis importez le fichier .adi dans votre logiciel
de trafic.</p>

<h3>Sous Linux (Linux Mint, Ubuntu…)</h3>
<p>Deux possibilités : le fichier <b>CSV2ADIF-x86_64.AppImage</b> (clic droit → Propriétés → Permissions →
cocher <i>Autoriser l'exécution</i>, puis double-clic), qui se met à jour tout seul ; ou le paquet
<b>csv2adif_amd64.deb</b> (double-clic pour l'installer), qui ajoute le logiciel au menu des applications.</p>

<h3>Langue et mises à jour</h3>
<p>Le menu <b>Langue</b> permet de choisir le français ou l'anglais. Au démarrage, le logiciel vérifie s'il existe une nouvelle version et propose de l'installer
(menu Aide → Rechercher une mise à jour).</p>
"""


HELP_HTML_EN = """
<h2>JCF CSV2ADIF — user guide</h2>
<p>This program turns a <b>CSV</b> file (a table exported from Excel or LibreOffice, a hand-typed logbook or
an export from another program) into an <b>ADIF</b> file (.adi), the exchange format understood by every amateur
radio logging program (JCFLog, Log4OM, QLog…) and by LoTW, eQSL, Club Log and QRZ.com.</p>

<h3>1. Open the CSV file</h3>
<p>Click <b>Open a CSV file</b> or drop the file onto the window. The separator (semicolon, comma, tab) and the
character encoding are detected automatically; you can force them if the preview looks wrong. If your file has no
title line, untick <i>1st line = column titles</i>.</p>
<p><b>From Excel or LibreOffice:</b> File → Save as → type <i>CSV</i>.</p>

<h3>2. Check the column mapping</h3>
<p>For each CSV column, the program suggests the matching ADIF field from its title (Call → CALL, Date →
QSO_DATE, Time → TIME_ON, Frequency → FREQ…), in English or French. Correct it with the drop-down list if needed,
or choose <i>— do not convert —</i>. You can also type the name of any other ADIF field.</p>
<ul>
<li><b>Required:</b> callsign (CALL), date (QSO_DATE) and time (TIME_ON) — or a single <i>DATE + HEURE</i>
column when both are together (“2026-12-07 20:30”).</li>
<li><b>Recommended:</b> band (BAND) or frequency (FREQ), and mode (MODE).</li>
</ul>
<p>The mapping is remembered: the next time a file with the same columns is opened, it is reused as is.</p>

<h3>3. Settings</h3>
<ul>
<li><b>Date format:</b> in automatic mode, 07/12/2026 is read as 7 December (European order). Choose
MM/DD/YYYY for a US file. Also recognised: 2026-12-07, 20261207, 7 Dec 2026, Excel dates.</li>
<li><b>Times:</b> ADIF is always in UTC. If your log uses French local time, choose <i>French local time</i>:
1 hour (winter) or 2 hours (summer) are subtracted, changing the date if needed.</li>
<li><b>Frequencies:</b> in automatic mode, 14.074 = MHz, 14074 = kHz, 14074000 = Hz. The band is computed from
the frequency when it is missing.</li>
<li><b>Modes:</b> USB/LSB become SSB + submode, FT4 becomes MFSK/FT4, PSK31 becomes PSK/PSK31, C4FM and DMR become
DIGITALVOICE, as the ADIF standard requires.</li>
<li><b>Remove accents:</b> recommended, some sites (LoTW, eQSL) reject accented characters.</li>
<li><b>Fixed values:</b> added to every QSO whose column is empty — for example your callsign
(STATION_CALLSIGN), your locator (MY_GRIDSQUARE), your power (TX_PWR) or a POTA reference (MY_POTA_REF).
Leave the value empty to add nothing.</li>
</ul>

<h3>4. Check the preview and save</h3>
<p>Each CSV line is shown with its status: <b>ready</b> (white), <b>check</b> (orange: for example band not
matching the frequency, mode missing) or <b>skipped</b> (red: callsign, date or time missing or unreadable). The
line number is the one shown when the CSV is opened in a spreadsheet, for easy correction.</p>
<p>Finally click <b>Convert and save the ADIF</b>, then import the .adi file into your logging program.</p>

<h3>On Linux (Linux Mint, Ubuntu…)</h3>
<p>Two options: the <b>CSV2ADIF-x86_64.AppImage</b> file (right-click → Properties → Permissions → tick
<i>Allow executing</i>, then double-click), which updates itself; or the <b>csv2adif_amd64.deb</b> package
(double-click to install), which adds the program to the applications menu.</p>

<h3>Language and updates</h3>
<p>The <b>Language</b> menu switches between English and French. At startup, the program checks for a new
version and offers to install it (Help → Check for updates).</p>
"""


def force_light_theme(app):
    """Couleurs claires lisibles même quand Windows est en mode sombre (sinon texte blanc sur fond clair)."""
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)          # Qt 6.8 et plus
    except Exception:  # noqa: BLE001
        pass
    pal = QPalette()
    dark, light = QColor("#1b1b1b"), QColor("#ffffff")
    for role, color in ((QPalette.Window, QColor("#f3f6fa")), (QPalette.WindowText, dark),
                        (QPalette.Base, light), (QPalette.AlternateBase, QColor("#eef3f9")),
                        (QPalette.Text, dark), (QPalette.Button, QColor("#e9eef5")), (QPalette.ButtonText, dark),
                        (QPalette.ToolTipBase, QColor("#ffffe1")), (QPalette.ToolTipText, dark),
                        (QPalette.PlaceholderText, QColor("#777777")), (QPalette.BrightText, QColor("#c00000")),
                        (QPalette.Highlight, QColor(BLUE)), (QPalette.HighlightedText, light),
                        (QPalette.Link, QColor(BLUE)), (QPalette.LinkVisited, QColor("#5b3fa8"))):
        pal.setColor(role, color)
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor("#9a9a9a"))
    app.setPalette(pal)


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    force_light_theme(app)
    app.setStyleSheet(STYLE)
    cfg = Config()
    i18n.set_lang(cfg.get("lang") or i18n.system_lang())
    if ICON.exists():
        app.setWindowIcon(QIcon(str(ICON)))
    start = next((a for a in sys.argv[1:] if not a.startswith("-") and os.path.isfile(a)), None)
    w = MainWindow(start)
    w.show()
    app.main_window = w
    if "--test-start" in sys.argv:          # vérification automatique de la compilation
        QTimer.singleShot(3000, app.quit)
    return app.exec()
