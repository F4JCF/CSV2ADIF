"""Cœur de la conversion CSV → ADIF (sans interface graphique, testé automatiquement).

Étapes :
  1. read_csv()      : lit le fichier (encodage et séparateur détectés automatiquement) ;
  2. guess_mapping() : propose pour chaque colonne le champ ADIF correspondant (d'après son titre) ;
  3. convert()       : transforme chaque ligne en QSO ADIF (dates, heures, fréquences, bandes, modes…) ;
  4. write_adif()    : écrit le fichier .adi (ADIF 3.1.4).
"""
import csv
import io
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone

from csv2adif import APP_NAME, PROGRAM_ID, VERSION
from csv2adif.i18n import tr

IGNORE = ""                 # colonne non convertie
DATETIME = "DATE + HEURE"   # pseudo-champ : une colonne contenant à la fois la date et l'heure

# Champs ADIF proposés dans les listes (nom, description en français).
# N'importe quel autre nom de champ ADIF peut aussi être tapé à la main.
ADIF_FIELDS = [
    ("CALL", "Indicatif du correspondant"),
    ("QSO_DATE", "Date du QSO"),
    ("TIME_ON", "Heure de début"),
    (DATETIME, "Date et heure dans la même colonne"),
    ("TIME_OFF", "Heure de fin"),
    ("QSO_DATE_OFF", "Date de fin"),
    ("FREQ", "Fréquence"),
    ("FREQ_RX", "Fréquence de réception (split)"),
    ("BAND", "Bande"),
    ("BAND_RX", "Bande de réception"),
    ("MODE", "Mode"),
    ("SUBMODE", "Sous-mode (USB, LSB, FT4…)"),
    ("RST_SENT", "Report envoyé"),
    ("RST_RCVD", "Report reçu"),
    ("NAME", "Prénom / nom"),
    ("QTH", "Ville (QTH)"),
    ("GRIDSQUARE", "Locator du correspondant"),
    ("COUNTRY", "Pays"),
    ("DXCC", "Numéro DXCC"),
    ("CONT", "Continent"),
    ("CQZ", "Zone CQ"),
    ("ITUZ", "Zone UIT"),
    ("STATE", "État / région"),
    ("CNTY", "Comté / département"),
    ("TX_PWR", "Puissance d'émission (W)"),
    ("RX_PWR", "Puissance du correspondant (W)"),
    ("COMMENT", "Commentaire"),
    ("NOTES", "Notes"),
    ("QSL_SENT", "QSL papier envoyée (Y/N)"),
    ("QSL_RCVD", "QSL papier reçue (Y/N)"),
    ("QSL_VIA", "QSL via"),
    ("LOTW_QSL_SENT", "LoTW envoyée"),
    ("LOTW_QSL_RCVD", "LoTW reçue"),
    ("EQSL_QSL_SENT", "eQSL envoyée"),
    ("EQSL_QSL_RCVD", "eQSL reçue"),
    ("EMAIL", "Courriel"),
    ("STATION_CALLSIGN", "Mon indicatif (station)"),
    ("OPERATOR", "Opérateur"),
    ("MY_GRIDSQUARE", "Mon locator"),
    ("MY_CITY", "Ma ville"),
    ("MY_RIG", "Mon poste"),
    ("MY_ANTENNA", "Mon antenne"),
    ("POTA_REF", "Référence POTA chassée"),
    ("MY_POTA_REF", "Ma référence POTA"),
    ("WWFF_REF", "Référence WWFF chassée"),
    ("MY_WWFF_REF", "Ma référence WWFF"),
    ("SOTA_REF", "Référence SOTA chassée"),
    ("MY_SOTA_REF", "Ma référence SOTA"),
    ("IOTA", "Référence IOTA"),
    ("MY_IOTA", "Ma référence IOTA"),
    ("SIG", "Programme (SIG) du correspondant"),
    ("SIG_INFO", "Référence (SIG_INFO) du correspondant"),
    ("MY_SIG", "Mon programme (MY_SIG)"),
    ("MY_SIG_INFO", "Ma référence (MY_SIG_INFO)"),
    ("CONTEST_ID", "Concours"),
    ("STX", "Numéro de série envoyé"),
    ("SRX", "Numéro de série reçu"),
    ("STX_STRING", "Échange envoyé"),
    ("SRX_STRING", "Échange reçu"),
    ("PROP_MODE", "Propagation (SAT, EME, ES…)"),
    ("SAT_NAME", "Satellite"),
]
FIELD_LABELS = dict(ADIF_FIELDS)

# Ordre d'écriture des champs dans chaque QSO
ORDER = ["CALL", "QSO_DATE", "TIME_ON", "QSO_DATE_OFF", "TIME_OFF", "BAND", "BAND_RX", "FREQ", "FREQ_RX",
         "MODE", "SUBMODE", "RST_SENT", "RST_RCVD"]


def _norm(s):
    """Titre de colonne simplifié : minuscules, sans accents ni espaces/ponctuation."""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


# Titres de colonnes reconnus automatiquement (français, anglais, exports de logiciels courants)
_ALIASES = {
    "CALL": ["call", "callsign", "indicatif", "indic", "indicatifcorrespondant", "corresp", "correspondant",
             "station", "dxcall", "hiscall", "contact", "call1", "stationcontactee", "qsocall"],
    "QSO_DATE": ["date", "qsodate", "dateqso", "datedebut", "datestart", "startdate", "dateon", "jour",
                 "dateutc", "datetu", "utcdate", "datum"],
    "TIME_ON": ["time", "timeon", "heure", "heuredebut", "heureutc", "heuretu", "utc", "tu", "starttime",
                "timestart", "timeutc", "utctime", "debut", "hdebut", "heureon", "start", "hour", "zeit"],
    DATETIME: ["datetime", "dateheure", "dateetheure", "horodatage", "timestamp", "qsodatetime", "datetimeon",
               "startdatetime", "datetimeutc", "qsostart", "dateheureutc", "dateheuretu"],
    "TIME_OFF": ["timeoff", "heurefin", "endtime", "timeend", "fin", "hfin"],
    "QSO_DATE_OFF": ["qsodateoff", "datefin", "enddate", "dateoff"],
    "FREQ": ["freq", "frequency", "frequence", "frequencemhz", "freqmhz", "mhz", "qrg", "frequencekhz", "freqkhz",
             "khz", "frequencetx", "txfreq", "freqtx"],
    "FREQ_RX": ["freqrx", "rxfreq", "frequencerx", "frequencereception"],
    "BAND": ["band", "bande", "bandm"],
    "BAND_RX": ["bandrx"],
    "MODE": ["mode", "modulation", "modes"],
    "SUBMODE": ["submode", "sousmode"],
    "RST_SENT": ["rstsent", "rsts", "rstenvoye", "rstenv", "rste", "envoye", "sent", "rsttx", "txrst", "his",
                 "rstdonne", "rapportenvoye", "reportsent", "snt", "rst", "rstout", "rstsnt", "rapportdonne"],
    "RST_RCVD": ["rstrcvd", "rstr", "rstrecu", "rstrec", "recu", "rcvd", "rstrx", "rxrst", "my", "rstrcv",
                 "rapportrecu", "reportrcvd", "reportreceived", "rcv", "rstin", "rstreceived"],
    "NAME": ["name", "nom", "prenom", "op", "opname", "nomop", "prenomnom", "nomprenom", "firstname"],
    "QTH": ["qth", "ville", "city", "localite", "lieu", "location"],
    "GRIDSQUARE": ["gridsquare", "grid", "locator", "loc", "qra", "qraloc", "qralocator", "locatorcorrespondant",
                   "gridcorrespondant", "maidenhead"],
    "COUNTRY": ["country", "pays", "dxcccountry", "entity", "entite", "contree"],
    "DXCC": ["dxcc", "dxccnum", "dxccid", "adif"],
    "CONT": ["cont", "continent"],
    "CQZ": ["cqz", "cqzone", "zonecq", "cq"],
    "ITUZ": ["ituz", "ituzone", "zoneuit", "itu", "uit"],
    "STATE": ["state", "etat", "region", "province"],
    "CNTY": ["cnty", "county", "comte", "departement", "dept", "dep"],
    "TX_PWR": ["txpwr", "power", "puissance", "pwr", "watts", "puissancew", "pwrw", "txpower", "pa"],
    "RX_PWR": ["rxpwr", "puissancecorrespondant"],
    "COMMENT": ["comment", "comments", "commentaire", "commentaires", "remarque", "remarques", "rem", "obs",
                "observations", "info", "infos"],
    "NOTES": ["notes", "note"],
    "QSL_SENT": ["qslsent", "qslenvoyee", "qslenv", "qsls", "qsle"],
    "QSL_RCVD": ["qslrcvd", "qslrecue", "qslrec", "qslr", "qslrecu"],
    "QSL_VIA": ["qslvia", "via", "manager", "qslmanager"],
    "LOTW_QSL_SENT": ["lotwqslsent", "lotwsent", "lotwenvoye"],
    "LOTW_QSL_RCVD": ["lotwqslrcvd", "lotwrcvd", "lotwrecu", "lotw"],
    "EQSL_QSL_SENT": ["eqslqslsent", "eqslsent", "eqslenvoye"],
    "EQSL_QSL_RCVD": ["eqslqslrcvd", "eqslrcvd", "eqslrecu", "eqsl"],
    "EMAIL": ["email", "mail", "courriel", "emailaddress"],
    "STATION_CALLSIGN": ["stationcallsign", "mycall", "moncall", "monindicatif", "owncall", "mycallsign",
                         "indicatifstation"],
    "OPERATOR": ["operator", "operateur"],
    "MY_GRIDSQUARE": ["mygridsquare", "mygrid", "mylocator", "monlocator", "myloc", "ownlocator", "mygridsq"],
    "MY_CITY": ["mycity", "maville", "myqth", "monqth"],
    "MY_RIG": ["myrig", "rig", "poste", "transceiver", "trx", "radio", "materiel"],
    "MY_ANTENNA": ["myantenna", "antenna", "antenne", "ant", "aerien"],
    "POTA_REF": ["potaref", "pota", "parkref", "park", "theirpark", "theirpota", "huntedpark"],
    "MY_POTA_REF": ["mypotaref", "mypota", "mypark", "monparc"],
    "WWFF_REF": ["wwffref", "wwff", "ff", "theirwwff"],
    "MY_WWFF_REF": ["mywwffref", "mywwff"],
    "SOTA_REF": ["sotaref", "sota", "summit", "theirsota", "sommet"],
    "MY_SOTA_REF": ["mysotaref", "mysota", "mysummit", "monsommet"],
    "IOTA": ["iota", "iotaref", "ile"],
    "MY_IOTA": ["myiota"],
    "SIG": ["sig", "theirsig", "programme"],
    "SIG_INFO": ["siginfo", "theirsiginfo", "reference", "ref"],
    "MY_SIG": ["mysig"],
    "MY_SIG_INFO": ["mysiginfo", "myref", "maref", "mareference"],
    "CONTEST_ID": ["contestid", "contest", "concours"],
    "STX": ["stx", "serialsent", "nrsent", "nrs", "numeroenvoye", "serieenvoye", "serie"],
    "SRX": ["srx", "serialrcvd", "nrrcvd", "nrr", "numerorecu", "serierecu"],
    "STX_STRING": ["stxstring", "exchsent", "echangeenvoye", "sentexchange"],
    "SRX_STRING": ["srxstring", "exchrcvd", "echangerecu", "rcvdexchange", "exchange", "echange", "exch"],
    "PROP_MODE": ["propmode", "propagation", "prop"],
    "SAT_NAME": ["satname", "satellite", "sat"],
}
_ALIAS_INDEX = {}
for _f, _names in _ALIASES.items():
    _ALIAS_INDEX[_norm(_f)] = _f
    for _n in _names:
        _ALIAS_INDEX.setdefault(_n, _f)

# Bandes ADIF : (nom, limite basse MHz, limite haute MHz)
BANDS = [
    ("2190m", 0.1357, 0.1378), ("630m", 0.472, 0.479), ("560m", 0.501, 0.504), ("160m", 1.8, 2.0),
    ("80m", 3.5, 4.0), ("60m", 5.06, 5.45), ("40m", 7.0, 7.3), ("30m", 10.1, 10.15), ("20m", 14.0, 14.35),
    ("17m", 18.068, 18.168), ("15m", 21.0, 21.45), ("12m", 24.89, 24.99), ("10m", 28.0, 29.7),
    ("8m", 40.0, 45.0), ("6m", 50.0, 54.0), ("5m", 54.000001, 69.9), ("4m", 70.0, 71.0),
    ("2m", 144.0, 148.0), ("1.25m", 222.0, 225.0), ("70cm", 420.0, 450.0), ("33cm", 902.0, 928.0),
    ("23cm", 1240.0, 1300.0), ("13cm", 2300.0, 2450.0), ("9cm", 3300.0, 3500.0), ("6cm", 5650.0, 5925.0),
    ("3cm", 10000.0, 10500.0), ("1.25cm", 24000.0, 24250.0), ("6mm", 47000.0, 47200.0),
    ("4mm", 75500.0, 81000.0), ("2.5mm", 119980.0, 123000.0), ("2mm", 134000.0, 149000.0),
    ("1mm", 241000.0, 250000.0),
]
BAND_NAMES = {b[0] for b in BANDS}
# Fréquence par défaut de chaque bande, utilisée seulement pour reconnaître une bande écrite « 14 », « 144 »…
_BAND_BY_MHZ = {"1.8": "160m", "3.5": "80m", "5": "60m", "7": "40m", "10": "30m", "14": "20m", "18": "17m",
                "21": "15m", "24": "12m", "28": "10m", "50": "6m", "70": "4m", "144": "2m", "145": "2m",
                "430": "70cm", "432": "70cm", "435": "70cm", "1296": "23cm", "2400": "13cm", "10000": "3cm"}

# Modes et sous-modes ADIF : ce qui est souvent écrit dans un carnet → (MODE, SUBMODE)
MODE_MAP = {
    "USB": ("SSB", "USB"), "LSB": ("SSB", "LSB"), "SSB": ("SSB", None), "BLU": ("SSB", None),
    "PHONE": ("SSB", None), "PHONIE": ("SSB", None), "PH": ("SSB", None), "BLI": ("SSB", "LSB"),
    "BLS": ("SSB", "USB"),
    "FT4": ("MFSK", "FT4"), "JS8": ("MFSK", "JS8"), "JS8CALL": ("MFSK", "JS8"), "Q65": ("MFSK", "Q65"),
    "FST4": ("MFSK", "FST4"), "FST4W": ("MFSK", "FST4W"), "FSK441": ("FSK441", None),
    "PSK31": ("PSK", "PSK31"), "BPSK31": ("PSK", "BPSK31"), "PSK63": ("PSK", "PSK63"),
    "BPSK63": ("PSK", "BPSK63"), "PSK125": ("PSK", "PSK125"), "QPSK31": ("PSK", "QPSK31"),
    "QPSK63": ("PSK", "QPSK63"), "PSK": ("PSK", None),
    "C4FM": ("DIGITALVOICE", "C4FM"), "DMR": ("DIGITALVOICE", "DMR"), "FREEDV": ("DIGITALVOICE", "FREEDV"),
    "M17": ("DIGITALVOICE", "M17"), "DSTAR": ("DSTAR", None), "D-STAR": ("DSTAR", None),
    "YSF": ("DIGITALVOICE", "C4FM"), "FUSION": ("DIGITALVOICE", "C4FM"),
    "VARA": ("DYNAMIC", "VARA HF"), "VARAHF": ("DYNAMIC", "VARA HF"), "VARA HF": ("DYNAMIC", "VARA HF"),
    "OLIVIA": ("OLIVIA", None), "CONTESTIA": ("CONTESTI", None), "CONTESTI": ("CONTESTI", None),
    "THOR": ("THOR", None), "DOMINO": ("DOMINO", None), "HELL": ("HELL", None), "FELDHELL": ("HELL", "FMHELL"),
    "MT63": ("MT63", None), "PACKET": ("PKT", None), "PKT": ("PKT", None), "APRS": ("PKT", None),
    "SSTV": ("SSTV", None), "ATV": ("ATV", None), "RTTY": ("RTTY", None), "CW": ("CW", None),
    "AM": ("AM", None), "FM": ("FM", None), "NFM": ("FM", None), "WFM": ("FM", None), "FT8": ("FT8", None),
    "JT65": ("JT65", None), "JT9": ("JT9", None), "JT4": ("JT4", None), "MSK144": ("MSK144", None),
    "WSPR": ("WSPR", None), "ISCAT": ("ISCAT", None), "ARDOP": ("ARDOP", None), "PACTOR": ("PAC", None),
    "WINMOR": ("WINMOR", None), "MFSK": ("MFSK", None), "DIGITALVOICE": ("DIGITALVOICE", None),
    "FAX": ("FAX", None), "DIGI": ("DIGITAL", None),
}
PHONE_MODES = {"SSB", "AM", "FM", "DIGITALVOICE", "DSTAR"}
CW_MODES = {"CW", "RTTY", "PSK", "HELL", "OLIVIA", "CONTESTI", "MT63", "THOR", "DOMINO"}

DATE_ORDERS = {"auto": "Automatique", "dmy": "JJ/MM/AAAA (français)", "mdy": "MM/JJ/AAAA (américain)",
               "ymd": "AAAA-MM-JJ (international)"}
FREQ_UNITS = {"auto": "Automatique", "mhz": "MHz", "khz": "kHz", "hz": "Hz"}


# ======================================================================================
# Lecture du CSV
# ======================================================================================
@dataclass
class CsvData:
    headers: list
    rows: list              # liste de listes de textes (même longueur que headers)
    encoding: str
    delimiter: str
    first_line: int         # numéro (1 = première ligne du fichier) de la première ligne de données


def decode_bytes(raw, encoding="auto"):
    if encoding and encoding != "auto":
        return raw.decode(encoding, errors="replace"), encoding
    for enc in ("utf-8-sig", "utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig",):
        try:
            return raw.decode(enc), ("utf-16" if enc == "utf-16" else "utf-8")
        except UnicodeDecodeError:
            pass
    return raw.decode("cp1252", errors="replace"), "cp1252"


def detect_delimiter(text):
    sample = "\n".join(text.splitlines()[:50])
    try:
        return csv.Sniffer().sniff(sample, delimiters=";,\t|").delimiter
    except csv.Error:
        counts = {d: sample.count(d) for d in ";,\t|"}
        best = max(counts, key=counts.get)
        return best if counts[best] else ","


def read_csv(path_or_bytes, delimiter="auto", encoding="auto", has_header=True):
    raw = path_or_bytes if isinstance(path_or_bytes, (bytes, bytearray)) else open(path_or_bytes, "rb").read()
    text, enc = decode_bytes(bytes(raw), encoding)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Ligne « sep=; » ajoutée par Excel
    skip = 0
    m = re.match(r"sep=(.)\n", text, re.I)
    if m:
        if delimiter == "auto":
            delimiter = m.group(1)
        text = text[m.end():]
        skip = 1
    if delimiter == "auto":
        delimiter = detect_delimiter(text)
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    lines = list(reader)
    # lignes vides en tête
    while lines and not any(c.strip() for c in lines[0]):
        lines.pop(0)
        skip += 1
    width = max((len(r) for r in lines), default=0)
    if has_header and lines:
        headers = [h.strip() or f"Colonne {i + 1}" for i, h in enumerate(lines[0])]
        headers += [f"Colonne {i + 1}" for i in range(len(headers), width)]
        rows = lines[1:]
        first = skip + 2
    else:
        headers = [f"Colonne {i + 1}" for i in range(width)]
        rows = lines
        first = skip + 1
    rows = [r + [""] * (width - len(r)) for r in rows]
    return CsvData(headers, rows, enc, delimiter, first)


# ======================================================================================
# Correspondance colonnes → champs ADIF
# ======================================================================================
def guess_field(header):
    n = _norm(header)
    if not n:
        return IGNORE
    if n in _ALIAS_INDEX:
        return _ALIAS_INDEX[n]
    # titres avec unité ou précision : « Fréquence (MHz) », « Heure UTC », « Date du QSO »…
    for cut in (r"(mhz|khz|hz|utc|tu|gmt|qso|du|de|w|watts)$", r"^(qso|le|la|du|de)"):
        m = re.sub(cut, "", n)
        if m and m != n and m in _ALIAS_INDEX:
            return _ALIAS_INDEX[m]
    return IGNORE


def guess_mapping(headers, rows=()):
    """Champ ADIF proposé pour chaque colonne ; un même champ n'est proposé qu'une fois."""
    out, used = [], set()
    for h in headers:
        f = guess_field(h)
        if f in used and f not in ("COMMENT", "NOTES"):
            f = IGNORE
        used.add(f)
        out.append(f)
    # Deux colonnes « RST » sans précision : la 1re = envoyé, la 2e = reçu
    rst = [i for i, h in enumerate(headers) if _norm(h) == "rst"]
    if len(rst) == 2:
        out[rst[0]], out[rst[1]] = "RST_SENT", "RST_RCVD"
    # Une colonne « date » qui contient aussi l'heure, sans colonne d'heure séparée
    if "TIME_ON" not in out and "QSO_DATE" in out and rows:
        i = out.index("QSO_DATE")
        sample = [r[i] for r in rows[:20] if i < len(r) and r[i].strip()]
        if sample and all(re.search(r"\d{1,2}[:h]\d{2}", s) for s in sample):
            out[i] = DATETIME
    return out


def clean_field_name(name):
    name = (name or "").strip()
    if name == DATETIME:
        return name
    name = name.split(" ")[0].upper()
    return name if re.fullmatch(r"[A-Z][A-Z0-9_]*", name) else ""


# ======================================================================================
# Interprétation des valeurs
# ======================================================================================
class ValueError_(ValueError):
    pass


_MONTHS = {"jan": 1, "janv": 1, "janvier": 1, "january": 1, "feb": 2, "fev": 2, "fevr": 2, "fevrier": 2,
           "february": 2, "mar": 3, "mars": 3, "march": 3, "apr": 4, "avr": 4, "avril": 4, "april": 4,
           "may": 5, "mai": 5, "jun": 6, "juin": 6, "june": 6, "jul": 7, "juil": 7, "juillet": 7, "july": 7,
           "aug": 8, "aou": 8, "aout": 8, "august": 8, "sep": 9, "sept": 9, "septembre": 9, "september": 9,
           "oct": 10, "octobre": 10, "october": 10, "nov": 11, "novembre": 11, "november": 11, "dec": 12,
           "decembre": 12, "december": 12}


def _year(y):
    y = int(y)
    if y < 100:
        y += 2000 if y < 70 else 1900
    return y


def parse_date(s, order="auto"):
    try:
        return _parse_date(s, order)
    except ValueError_:
        raise
    except ValueError:
        raise ValueError_(tr("date impossible : « {v} »", v=(s or "").strip())) from None


def _parse_date(s, order="auto"):
    """Texte → date. Accepte 2026-12-07, 07/12/2026, 07.12.26, 20261207, 7 déc. 2026, nombre Excel…"""
    s = (s or "").strip()
    if not s:
        raise ValueError_(tr("date absente"))
    t = re.sub(r"\s+", " ", s)
    m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})", t)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{4})[-/. ](\d{1,2})[-/. ](\d{1,2})", t)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{2}|\d{4})", t)
    if m:
        a, b, y = int(m[1]), int(m[2]), _year(m[3])
        if order == "mdy" or (order == "auto" and b > 12 >= a):
            a, b = b, a
        return date(y, b, a)
    m = re.fullmatch(r"(\d{1,2})[ -]?([A-Za-zÀ-ÿ]+)\.?[ -]?(\d{2}|\d{4})", t)
    if m:
        mon = _MONTHS.get(_norm(m[2]))
        if mon:
            return date(_year(m[3]), mon, int(m[1]))
    m = re.fullmatch(r"\d{5}(?:[.,]\d+)?", t)          # numéro de jour Excel (1900)
    if m:
        n = float(t.replace(",", "."))
        if 20000 < n < 80000:
            return date(1899, 12, 30) + timedelta(days=int(n))
    raise ValueError_(tr("date non reconnue : « {v} »", v=s))


def parse_time(s):
    """Texte → heure. Accepte 20:30, 20:30:15, 2030, 203015, 20h30, 8:30 PM, fraction Excel (0,8541)…"""
    s = (s or "").strip()
    if not s:
        raise ValueError_(tr("heure absente"))
    t = s.lower().replace(" ", "")
    t = re.sub(r"(utc|z|tu|gmt)$", "", t)
    pm = am = False
    if t.endswith(("pm", "am")):
        pm, am = t.endswith("pm"), t.endswith("am")
        t = t[:-2]
    m = re.fullmatch(r"(\d{1,2})[:h](\d{2})(?:[:m](\d{2})(?:[.,]\d+)?)?s?", t) or \
        re.fullmatch(r"(\d{1,2})h", t)
    if m:
        h, mi, se = int(m[1]), int(m.group(2) or 0) if m.re.groups > 1 else 0, \
            int(m.group(3) or 0) if m.re.groups > 2 else 0
    elif re.fullmatch(r"\d{3,6}", t):
        t = t.zfill(4) if len(t) <= 4 else t.zfill(6)
        h, mi, se = int(t[:2]), int(t[2:4]), int(t[4:6] or 0)
    elif re.fullmatch(r"0?[.,]\d+", t):                 # fraction de jour (Excel)
        sec = round(float(t.replace(",", ".")) * 86400)
        h, mi, se = sec // 3600 % 24, sec // 60 % 60, sec % 60
    else:
        raise ValueError_(tr("heure non reconnue : « {v} »", v=s))
    if pm and h < 12:
        h += 12
    if am and h == 12:
        h = 0
    if h == 24 and mi == 0 and se == 0:
        h = 0
    try:
        return time(h, mi, se)
    except ValueError:
        raise ValueError_(tr("heure impossible : « {v} »", v=s)) from None


def parse_datetime(s, order="auto"):
    """« 2026-12-07 20:30 », « 07/12/2026 20h30 », « 2026-12-07T20:30:00Z », « 20261207 203000 »…
    Un décalage horaire écrit à la fin (« +01:00 ») est pris en compte : le résultat est en UTC."""
    s = (s or "").strip()
    if not s:
        raise ValueError_(tr("date absente"))
    t = re.sub(r"(?<=\d)T(?=\d)", " ", s).strip()
    offset = None
    m = re.search(r"(?<=\d)\s*(?:Z|UTC|GMT)?([+-])(\d{2}):?(\d{2})$", t) if re.search(r"\d[ :]\d", t) else None
    if m:
        offset = timedelta(hours=int(m[2]), minutes=int(m[3])) * (1 if m[1] == "+" else -1)
        t = t[:m.start()].strip()
    t = re.sub(r"\s*(Z|UTC|GMT|TU)$", "", t, flags=re.I)
    parts = t.split()
    for n in range(len(parts) - 1, 0, -1):
        try:
            d = parse_date(" ".join(parts[:n]), order)
        except ValueError:
            continue
        tm = parse_time("".join(parts[n:]))
        if offset:
            dt = datetime.combine(d, tm) - offset
            d, tm = dt.date(), dt.time()
        return d, tm
    parse_date(t, order)
    raise ValueError_(tr("heure absente dans « {v} »", v=s))


def parse_number(s):
    t = (s or "").strip().replace(" ", "").replace(" ", "")
    if t.count(",") == 1 and "." not in t:
        t = t.replace(",", ".")
    elif "," in t and "." in t:            # 14.074,5 ou 14,074.5 : le dernier séparateur est la décimale
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    return float(t)


def parse_freq(s, unit="auto"):
    """Texte → fréquence en MHz."""
    raw = (s or "").strip()
    if not raw:
        return None
    m = re.fullmatch(r"([\d\s., ]+)\s*([kKmMgG]?[hH][zZ])?", raw)
    if not m:
        raise ValueError_(tr("fréquence non reconnue : « {v} »", v=raw))
    try:
        v = parse_number(m[1])
    except ValueError:
        raise ValueError_(tr("fréquence non reconnue : « {v} »", v=raw)) from None
    u = (m[2] or "").lower() or unit
    if u == "auto":
        u = "hz" if v >= 1_000_000 else "khz" if v >= 1000 and not band_of(v) else "mhz"
    v = {"hz": v / 1e6, "khz": v / 1e3, "ghz": v * 1e3}.get(u, v)
    if v <= 0:
        raise ValueError_(tr("fréquence impossible : « {v} »", v=raw))
    return v


def band_of(mhz):
    for name, lo, hi in BANDS:
        if lo <= mhz <= hi:
            return name
    return None


def parse_band(s):
    t = (s or "").strip().lower().replace(" ", "").replace(",", ".")
    if not t:
        return None
    if t in BAND_NAMES:
        return t
    if re.fullmatch(r"\d+(\.\d+)?", t):
        if t + "m" in BAND_NAMES and t not in _BAND_BY_MHZ:
            return t + "m"
        if t in _BAND_BY_MHZ:
            return _BAND_BY_MHZ[t]
        b = band_of(float(t))
        if b:
            return b
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(m|cm|mm|mhz|khz)", t)
    if m:
        if m[2] in ("m", "cm", "mm") and t in BAND_NAMES:
            return t
        if m[2] in ("mhz", "khz"):
            return band_of(float(m[1]) / (1000 if m[2] == "khz" else 1))
    raise ValueError_(tr("bande non reconnue : « {v} »", v=s))


def parse_mode(s, submode=None):
    t = (s or "").strip().upper()
    if not t:
        return None, submode or None
    key = t.replace("_", "").replace("-", "") if t not in MODE_MAP else t
    mode, sub = MODE_MAP.get(t) or MODE_MAP.get(key) or (t, None)
    return mode, (submode or sub)


def format_freq(mhz):
    return f"{mhz:.6f}".rstrip("0").rstrip(".")


def ascii_text(s):
    """Supprime accents et caractères spéciaux (ADIF strict : texte ASCII)."""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return s.replace("\n", " ").replace("\r", " ")


def clean_call(s):
    return re.sub(r"\s+", "", (s or "")).upper().replace("Ø", "0")


def clean_grid(s):
    t = re.sub(r"\s+", "", s or "")
    if re.fullmatch(r"[A-Ra-r]{2}\d{2}([A-Xa-x]{2}(\d{2})?)?", t):
        return t[:2].upper() + t[2:4] + t[4:6].lower() + t[6:]
    return t.upper()


YES_NO = {"Y": "Y", "YES": "Y", "OUI": "Y", "O": "Y", "1": "Y", "X": "Y", "TRUE": "Y", "VRAI": "Y",
          "N": "N", "NO": "N", "NON": "N", "0": "N", "FALSE": "N", "FAUX": "N",
          "R": "R", "REQUESTED": "R", "DEMANDEE": "R", "Q": "Q", "QUEUED": "Q", "I": "I"}
QSL_FIELDS = {"QSL_SENT", "QSL_RCVD", "LOTW_QSL_SENT", "LOTW_QSL_RCVD", "EQSL_QSL_SENT", "EQSL_QSL_RCVD"}


# ======================================================================================
# Conversion
# ======================================================================================
@dataclass
class Options:
    date_order: str = "auto"
    freq_unit: str = "auto"
    local_time: bool = False             # heures du fichier en heure locale (convertie en UTC)
    timezone: str = "Europe/Paris"
    ascii_only: bool = True              # supprimer les accents
    default_rst: bool = False            # compléter les reports absents (59 / 599)
    keep_incomplete: bool = False        # garder aussi les QSO sans indicatif/date/heure
    fixed: dict = field(default_factory=dict)   # valeurs fixes {champ: valeur} pour les champs vides


@dataclass
class Result:
    qsos: list = field(default_factory=list)       # liste de (numéro de ligne, dict champs ADIF)
    errors: list = field(default_factory=list)     # (numéro de ligne, message) : ligne ignorée
    warnings: list = field(default_factory=list)   # (numéro de ligne, message) : QSO gardé
    empty: int = 0


def _to_utc(d, t, opts):
    if not opts.local_time:
        return d, t
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(opts.timezone)
    except Exception:  # noqa: BLE001
        tz = timezone(timedelta(hours=1))
    dt = datetime.combine(d, t, tz).astimezone(timezone.utc)
    return dt.date(), dt.time()


def convert_row(row, mapping, opts):
    """Une ligne du CSV → (champs ADIF, avertissements). Lève ValueError_ si le QSO est inutilisable."""
    raw = {}
    for value, fname in zip(row, mapping):
        fname = clean_field_name(fname)
        v = (value or "").strip()
        if not fname or not v:
            continue
        if fname in raw and fname in ("COMMENT", "NOTES", "NAME", "QTH"):
            raw[fname] += " " + v
        else:
            raw.setdefault(fname, v)
    for k, v in (opts.fixed or {}).items():
        k = clean_field_name(k)
        if k and str(v).strip() and not raw.get(k):
            raw[k] = str(v).strip()

    out, warn, errors = {}, [], []
    # --- date et heure ---
    d = t = None
    try:
        if raw.get(DATETIME):
            try:
                d, t = parse_datetime(raw[DATETIME], opts.date_order)
            except ValueError:
                if not raw.get("TIME_ON"):
                    raise
                d = parse_date(raw[DATETIME].split()[0].split("T")[0], opts.date_order)
        if raw.get("QSO_DATE"):
            d = parse_date(raw["QSO_DATE"], opts.date_order) if d is None else d
        if raw.get("TIME_ON"):
            t = parse_time(raw["TIME_ON"])
        if d is None:
            raise ValueError_(tr("date absente"))
        if t is None:
            raise ValueError_(tr("heure absente"))
    except ValueError as e:
        errors.append(str(e))
    if d is not None and t is not None:
        d2, t2 = _to_utc(d, t, opts)
        out["QSO_DATE"], out["TIME_ON"] = d2.strftime("%Y%m%d"), t2.strftime("%H%M%S")
        if raw.get("TIME_OFF"):
            try:
                toff = parse_time(raw["TIME_OFF"])
                doff = parse_date(raw["QSO_DATE_OFF"], opts.date_order) if raw.get("QSO_DATE_OFF") else d
                if not raw.get("QSO_DATE_OFF") and toff < t:
                    doff = d + timedelta(days=1)
                doff, toff = _to_utc(doff, toff, opts)
                out["QSO_DATE_OFF"], out["TIME_OFF"] = doff.strftime("%Y%m%d"), toff.strftime("%H%M%S")
            except ValueError as e:
                warn.append(tr("heure de fin ignorée ({v})", v=e))
        elif raw.get("QSO_DATE_OFF"):
            warn.append(tr("date de fin ignorée (heure de fin absente)"))

    # --- indicatif ---
    call = clean_call(raw.get("CALL"))
    if not call:
        errors.append(tr("indicatif absent"))
    elif not re.fullmatch(r"[A-Z0-9/]+", call) or not re.search(r"\d", call):
        warn.append(tr("indicatif inhabituel : {v}", v=call))
    if call:
        out["CALL"] = call

    # --- fréquences et bandes ---
    for fk, bk in (("FREQ", "BAND"), ("FREQ_RX", "BAND_RX")):
        mhz = None
        if raw.get(fk):
            try:
                mhz = parse_freq(raw[fk], opts.freq_unit)
                out[fk] = format_freq(mhz)
            except ValueError as e:
                warn.append(str(e))
        if raw.get(bk):
            try:
                b = parse_band(raw[bk])
                if b:
                    out[bk] = b
            except ValueError as e:
                warn.append(str(e))
        if mhz is not None:
            b = band_of(mhz)
            if b and bk not in out:
                out[bk] = b
            elif not b:
                warn.append(tr("fréquence {v} MHz hors des bandes radioamateurs", v=format_freq(mhz)))
            elif out[bk] != b:
                warn.append(tr("bande {a} différente de la fréquence ({v} MHz → {b})", a=out[bk], v=format_freq(mhz), b=b))
    if "BAND" not in out and "FREQ" not in out:
        warn.append(tr("ni bande ni fréquence"))

    # --- mode ---
    mode, sub = parse_mode(raw.get("MODE"), (raw.get("SUBMODE") or "").upper() or None)
    if mode:
        out["MODE"] = mode
        if sub:
            out["SUBMODE"] = sub
    else:
        warn.append(tr("mode absent"))

    # --- reports ---
    for k in ("RST_SENT", "RST_RCVD"):
        if raw.get(k):
            out[k] = raw[k].replace(" ", "")
        elif opts.default_rst and mode in PHONE_MODES:
            out[k] = "59"
        elif opts.default_rst and mode in CW_MODES:
            out[k] = "599"

    # --- autres champs ---
    done = {DATETIME, "QSO_DATE", "TIME_ON", "TIME_OFF", "QSO_DATE_OFF", "CALL", "FREQ", "FREQ_RX", "BAND",
            "BAND_RX", "MODE", "SUBMODE", "RST_SENT", "RST_RCVD"}
    for k, v in raw.items():
        if k in done:
            continue
        if k in ("GRIDSQUARE", "MY_GRIDSQUARE"):
            v = clean_grid(v)
        elif k in ("STATION_CALLSIGN", "OPERATOR", "QSL_VIA"):
            v = clean_call(v)
        elif k in QSL_FIELDS:
            v = YES_NO.get(v.strip().upper(), v.strip().upper()[:1])
        elif k in ("TX_PWR", "RX_PWR"):
            m = re.match(r"\s*([\d.,]+)\s*(m?w|kw)?", v, re.I)
            if m:
                try:
                    p = parse_number(m[1])
                    p *= {"mw": 0.001, "kw": 1000}.get((m[2] or "").lower(), 1)
                    v = f"{p:g}"
                except ValueError:
                    pass
        elif k in ("POTA_REF", "MY_POTA_REF", "WWFF_REF", "MY_WWFF_REF", "SOTA_REF", "MY_SOTA_REF", "IOTA",
                   "MY_IOTA", "CONT", "SIG", "MY_SIG", "CONTEST_ID", "PROP_MODE"):
            v = v.upper().replace(" ", "")
        out[k] = v
    if errors:
        raise ValueError_(", ".join(errors))
    return out, warn


def convert(data, mapping, opts=None):
    opts = opts or Options()
    res = Result()
    for n, row in enumerate(data.rows):
        line = data.first_line + n
        if not any((c or "").strip() for c in row):
            res.empty += 1
            continue
        try:
            q, w = convert_row(row, mapping, opts)
        except ValueError as e:
            if opts.keep_incomplete:
                res.warnings.append((line, tr("QSO incomplet gardé : {v}", v=e)))
                q, w = _partial(row, mapping, opts), []
                if q:
                    res.qsos.append((line, q))
            else:
                res.errors.append((line, str(e)))
            continue
        res.qsos.append((line, q))
        for msg in w:
            res.warnings.append((line, msg))
    return res


def _partial(row, mapping, opts):
    """Conversion « au mieux » d'une ligne incomplète (option : garder les QSO incomplets)."""
    o = Options(**{**opts.__dict__, "keep_incomplete": False})
    patched = list(row)
    mp = list(mapping)
    have = {clean_field_name(f) for f, v in zip(mp, row) if (v or "").strip()}
    have |= {clean_field_name(k) for k, v in (opts.fixed or {}).items() if str(v).strip()}
    if "CALL" not in have:
        patched.append("INCONNU0")
        mp.append("CALL")
    if not ({"QSO_DATE", DATETIME} & have):
        patched.append("19700101")
        mp.append("QSO_DATE")
    if not ({"TIME_ON"} & have) and DATETIME not in have:
        patched.append("0000")
        mp.append("TIME_ON")
    try:
        return convert_row(patched, mp, o)[0]
    except ValueError:
        return {}


# ======================================================================================
# Écriture ADIF
# ======================================================================================
def _field(name, value, ascii_only):
    v = str(value)
    if ascii_only:
        v = ascii_text(v)
    v = v.replace("<", "(").replace(">", ")")
    return f"<{name}:{len(v.encode('utf-8'))}>{v}"


def adif_text(qsos, opts=None, source_name=""):
    opts = opts or Options()
    now = datetime.now(timezone.utc)
    head = f"{APP_NAME} {VERSION} - " + tr("conversion CSV vers ADIF")
    if source_name:
        head += "\n" + tr("Fichier d'origine : {v}", v=source_name)
    lines = [ascii_text(head) if opts.ascii_only else head,
             f"{len(qsos)} QSO",
             " ".join([_field("ADIF_VER", "3.1.4", True), _field("CREATED_TIMESTAMP", now.strftime("%Y%m%d %H%M%S"), True),
                       _field("PROGRAMID", PROGRAM_ID, True), _field("PROGRAMVERSION", VERSION, True)]),
             "<EOH>", ""]
    for q in qsos:
        q = q[1] if isinstance(q, tuple) else q
        keys = [k for k in ORDER if k in q] + sorted(k for k in q if k not in ORDER)
        lines.append(" ".join(_field(k, q[k], opts.ascii_only) for k in keys) + " <EOR>")
    return "\n".join(lines) + "\n"


def write_adif(path, qsos, opts=None, source_name=""):
    text = adif_text(qsos, opts, source_name)
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(text)
    return len(qsos)
