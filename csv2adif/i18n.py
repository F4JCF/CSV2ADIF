"""Langue du logiciel : français (textes d'origine) ou anglais.

Les textes sont écrits en français dans le code ; tr() renvoie la traduction anglaise quand l'anglais est choisi.
"""
import locale
import os

LANGS = {"fr": "Français", "en": "English"}
_lang = "fr"


def system_lang():
    try:
        code = (locale.getlocale()[0] or os.environ.get("LANG", "") or "").lower()
        if not code and os.name == "nt":
            import ctypes
            code = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
        return "fr" if code.lower().startswith(("fr", "french")) else "en"
    except Exception:  # noqa: BLE001
        return "fr"


def set_lang(lang):
    global _lang
    _lang = lang if lang in LANGS else "fr"


def get_lang():
    return _lang


def tr(text, **kw):
    if _lang == "en":
        text = EN.get(text, text)
    return text.format(**kw) if kw else text


EN = {
    # --- messages de conversion ---
    "date impossible : « {v} »": "impossible date: “{v}”",
    "date absente": "date missing",
    "date non reconnue : « {v} »": "unrecognised date: “{v}”",
    "heure absente": "time missing",
    "heure non reconnue : « {v} »": "unrecognised time: “{v}”",
    "heure impossible : « {v} »": "impossible time: “{v}”",
    "heure absente dans « {v} »": "no time in “{v}”",
    "fréquence non reconnue : « {v} »": "unrecognised frequency: “{v}”",
    "fréquence impossible : « {v} »": "impossible frequency: “{v}”",
    "bande non reconnue : « {v} »": "unrecognised band: “{v}”",
    "heure de fin ignorée ({v})": "end time ignored ({v})",
    "date de fin ignorée (heure de fin absente)": "end date ignored (no end time)",
    "indicatif absent": "callsign missing",
    "indicatif inhabituel : {v}": "unusual callsign: {v}",
    "fréquence {v} MHz hors des bandes radioamateurs": "frequency {v} MHz outside the amateur bands",
    "bande {a} différente de la fréquence ({v} MHz → {b})": "band {a} does not match the frequency ({v} MHz → {b})",
    "ni bande ni fréquence": "no band or frequency",
    "mode absent": "mode missing",
    "QSO incomplet gardé : {v}": "incomplete QSO kept: {v}",
    "conversion CSV vers ADIF": "CSV to ADIF conversion",
    "Fichier d'origine : {v}": "Source file: {v}",
    # --- champs ADIF ---
    "Indicatif du correspondant": "Contacted station's callsign",
    "Date du QSO": "QSO date",
    "Heure de début": "Start time",
    "Date et heure dans la même colonne": "Date and time in the same column",
    "Heure de fin": "End time",
    "Date de fin": "End date",
    "Fréquence": "Frequency",
    "Fréquence de réception (split)": "Receive frequency (split)",
    "Bande": "Band",
    "Bande de réception": "Receive band",
    "Mode": "Mode",
    "Sous-mode (USB, LSB, FT4…)": "Submode (USB, LSB, FT4…)",
    "Report envoyé": "Report sent",
    "Report reçu": "Report received",
    "Prénom / nom": "Name",
    "Ville (QTH)": "City (QTH)",
    "Locator du correspondant": "Contacted station's locator",
    "Pays": "Country",
    "Numéro DXCC": "DXCC number",
    "Continent": "Continent",
    "Zone CQ": "CQ zone",
    "Zone UIT": "ITU zone",
    "État / région": "State / region",
    "Comté / département": "County",
    "Puissance d'émission (W)": "Transmit power (W)",
    "Puissance du correspondant (W)": "Contacted station's power (W)",
    "Commentaire": "Comment",
    "Notes": "Notes",
    "QSL papier envoyée (Y/N)": "Paper QSL sent (Y/N)",
    "QSL papier reçue (Y/N)": "Paper QSL received (Y/N)",
    "QSL via": "QSL via",
    "LoTW envoyée": "LoTW sent",
    "LoTW reçue": "LoTW received",
    "eQSL envoyée": "eQSL sent",
    "eQSL reçue": "eQSL received",
    "Courriel": "E-mail",
    "Mon indicatif (station)": "My callsign (station)",
    "Opérateur": "Operator",
    "Mon locator": "My locator",
    "Ma ville": "My city",
    "Mon poste": "My rig",
    "Mon antenne": "My antenna",
    "Référence POTA chassée": "Hunted POTA reference",
    "Ma référence POTA": "My POTA reference",
    "Référence WWFF chassée": "Hunted WWFF reference",
    "Ma référence WWFF": "My WWFF reference",
    "Référence SOTA chassée": "Hunted SOTA reference",
    "Ma référence SOTA": "My SOTA reference",
    "Référence IOTA": "IOTA reference",
    "Ma référence IOTA": "My IOTA reference",
    "Programme (SIG) du correspondant": "Contacted station's program (SIG)",
    "Référence (SIG_INFO) du correspondant": "Contacted station's reference (SIG_INFO)",
    "Mon programme (MY_SIG)": "My program (MY_SIG)",
    "Ma référence (MY_SIG_INFO)": "My reference (MY_SIG_INFO)",
    "Concours": "Contest",
    "Numéro de série envoyé": "Serial number sent",
    "Numéro de série reçu": "Serial number received",
    "Échange envoyé": "Exchange sent",
    "Échange reçu": "Exchange received",
    "Propagation (SAT, EME, ES…)": "Propagation (SAT, EME, ES…)",
    "Satellite": "Satellite",
    # --- réglages ---
    "Automatique": "Automatic",
    "JJ/MM/AAAA (français)": "DD/MM/YYYY (European)",
    "MM/JJ/AAAA (américain)": "MM/DD/YYYY (US)",
    "AAAA-MM-JJ (international)": "YYYY-MM-DD (international)",
    # --- fenêtre ---
    "&Fichier": "&File",
    "Ouvrir un fichier CSV…": "Open a CSV file…",
    "Convertir et enregistrer l'ADIF…": "Convert and save the ADIF…",
    "Quitter": "Quit",
    "&Aide": "&Help",
    "Mode d'emploi": "User guide",
    "Rechercher une mise à jour": "Check for updates",
    "Vérifier les mises à jour au démarrage": "Check for updates at startup",
    "À propos": "About",
    "&Langue": "&Language",
    "Conversion de fichiers CSV en ADIF · version {v}": "CSV to ADIF file converter · version {v}",
    "1. Fichier CSV à convertir": "1. CSV file to convert",
    "📂  Ouvrir un fichier CSV…": "📂  Open a CSV file…",
    "<i>Aucun fichier — cliquez sur « Ouvrir » ou glissez un fichier CSV dans la fenêtre.</i>":
        "<i>No file — click “Open” or drop a CSV file onto the window.</i>",
    "Séparateur :": "Separator:",
    "Point-virgule ;": "Semicolon ;",
    "Virgule ,": "Comma ,",
    "Tabulation": "Tab",
    "Barre |": "Pipe |",
    "Encodage :": "Encoding:",
    "Windows (ANSI)": "Windows (ANSI)",
    "1re ligne = titres des colonnes": "1st line = column titles",
    "2. Correspondance des colonnes (proposée automatiquement, modifiable)":
        "2. Column mapping (suggested automatically, editable)",
    "Colonne du CSV": "CSV column",
    "Exemple de contenu": "Sample content",
    "Champ ADIF": "ADIF field",
    "Proposer à nouveau": "Suggest again",
    "Refaire la correspondance automatique d'après les titres des colonnes":
        "Redo the automatic mapping from the column titles",
    "<small>Obligatoires : indicatif, date, heure. Conseillés : bande ou fréquence, mode.</small>":
        "<small>Required: callsign, date, time. Recommended: band or frequency, mode.</small>",
    "3. Réglages": "3. Settings",
    "Format des dates :": "Date format:",
    "UTC (heure TU)": "UTC",
    "Heure locale française (convertie en UTC)": "French local time (converted to UTC)",
    "Heures du fichier :": "Times in the file:",
    "Unité des fréquences :": "Frequency unit:",
    "Supprimer les accents (ADIF strict, conseillé pour LoTW / eQSL)":
        "Remove accents (strict ADIF, recommended for LoTW / eQSL)",
    "Compléter les reports absents (59 en phonie, 599 en CW)": "Fill in missing reports (59 phone, 599 CW)",
    "Garder aussi les QSO incomplets (sinon ils sont ignorés)": "Also keep incomplete QSOs (otherwise skipped)",
    "<b>Valeurs fixes</b> <small>(ajoutées à chaque QSO quand la colonne est vide)</small>":
        "<b>Fixed values</b> <small>(added to every QSO when the column is empty)</small>",
    "Valeur": "Value",
    "+ Ajouter": "+ Add",
    "− Retirer": "− Remove",
    "4. Aperçu du résultat": "4. Result preview",
    "Ligne": "Line",
    "État": "Status",
    "Remarques": "Remarks",
    "💾  Convertir et enregistrer l'ADIF…": "💾  Convert and save the ADIF…",
    "— ne pas convertir —": "— do not convert —",
    "Ouvrir un fichier CSV": "Open a CSV file",
    "Fichiers CSV / texte (*.csv *.txt *.tsv);;Tous les fichiers (*)":
        "CSV / text files (*.csv *.txt *.tsv);;All files (*)",
    "Impossible de lire le fichier :\n{v}": "Cannot read the file:\n{v}",
    "point-virgule": "semicolon", "virgule": "comma", "tabulation": "tab", "barre": "pipe",
    "<b>{f}</b> — {n} lignes, {c} colonnes (séparateur : {d}, encodage : {e})":
        "<b>{f}</b> — {n} lines, {c} columns (separator: {d}, encoding: {e})",
    "✔ prêt": "✔ ready",
    "⚠ à vérifier": "⚠ check",
    "✖ ignorée": "✖ skipped",
    "indicatif": "callsign", "date": "date", "heure": "time",
    "{n} QSO prêts": "{n} QSOs ready",
    "{n} à vérifier": "{n} to check",
    "{n} lignes ignorées": "{n} lines skipped",
    "{n} lignes vides": "{n} empty lines",
    "(aperçu limité aux {n} premières lignes)": "(preview limited to the first {n} lines)",
    "Aucune colonne pour : {v}": "No column for: {v}",
    "choisissez le bon champ ADIF dans la liste (étape 2).": "choose the right ADIF field in the list (step 2).",
    "{e} ligne(s) ne peuvent pas être converties (voir les lignes en rouge dans l'aperçu) et seront ignorées.\n\n"
    "Enregistrer quand même les {n} QSO ?":
        "{e} line(s) cannot be converted (see the red lines in the preview) and will be skipped.\n\n"
        "Save the {n} QSOs anyway?",
    "Enregistrer le fichier ADIF": "Save the ADIF file",
    "Fichier ADIF (*.adi);;Tous les fichiers (*)": "ADIF file (*.adi);;All files (*)",
    "Impossible d'enregistrer le fichier :\n{v}": "Cannot save the file:\n{v}",
    "<b>{n} QSO enregistrés</b> dans :<br>{p}": "<b>{n} QSOs saved</b> to:<br>{p}",
    "{n} QSO portent une remarque (en orange dans l'aperçu) : vérifiez-les dans votre logiciel de trafic.":
        "{n} QSOs have a remark (orange in the preview): check them in your logging software.",
    "Ouvrir le dossier": "Open folder",
    "Mode d'emploi — {v}": "User guide — {v}",
    "<p>Conversion de fichiers CSV (tableur, carnet de trafic, export d'un autre logiciel) en fichiers ADIF 3.1.4.</p>":
        "<p>Converts CSV files (spreadsheet, logbook, export from another program) into ADIF 3.1.4 files.</p>",
    "<p>Réalisé pour F4JCF — logiciel libre sous licence GPL v3.</p>":
        "<p>Made for F4JCF — free software under the GPL v3 licence.</p>",
    "Impossible de vérifier les mises à jour :\n{v}": "Cannot check for updates:\n{v}",
    "Vous avez la dernière version ({v}).": "You have the latest version ({v}).",
    "Mise à jour disponible": "Update available",
    "<b>{a} {v}</b> est disponible (vous avez la version {c}).": "<b>{a} {v}</b> is available (you have version {c}).",
    "Installer maintenant": "Install now",
    "Ouvrir la page de téléchargement": "Open the download page",
    "Plus tard": "Later",
    "Téléchargement de la nouvelle version…": "Downloading the new version…",
    "La mise à jour a échoué :\n{v}": "The update failed:\n{v}",
    "aucune version n'est encore publiée": "no version has been published yet",
    "erreur HTTP {v}": "HTTP error {v}",
    "fichier incomplet": "incomplete file",
    "l'empreinte du fichier ne correspond pas : téléchargement corrompu": "checksum mismatch: corrupted download",
}
