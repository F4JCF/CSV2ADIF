import re
from datetime import date, time

import pytest

from csv2adif import core
from csv2adif.core import DATETIME, Options


def test_dates():
    assert core.parse_date("2026-12-07") == date(2026, 12, 7)
    assert core.parse_date("07/12/2026") == date(2026, 12, 7)
    assert core.parse_date("07.12.26") == date(2026, 12, 7)
    assert core.parse_date("20261207") == date(2026, 12, 7)
    assert core.parse_date("12/25/2026") == date(2026, 12, 25)          # auto : 25 ne peut pas être un mois
    assert core.parse_date("07/12/2026", "mdy") == date(2026, 7, 12)
    assert core.parse_date("7 déc. 2026") == date(2026, 12, 7)
    assert core.parse_date("07-Dec-2026") == date(2026, 12, 7)
    assert core.parse_date("46363") == date(2026, 12, 7)                # numéro de jour Excel
    with pytest.raises(ValueError, match="impossible"):
        core.parse_date("31/02/2026")
    with pytest.raises(ValueError):
        core.parse_date("hier")


def test_heures():
    assert core.parse_time("20:30") == time(20, 30)
    assert core.parse_time("20:30:15") == time(20, 30, 15)
    assert core.parse_time("2030") == time(20, 30)
    assert core.parse_time("930") == time(9, 30)
    assert core.parse_time("203015") == time(20, 30, 15)
    assert core.parse_time("20h30") == time(20, 30)
    assert core.parse_time("20h") == time(20, 0)
    assert core.parse_time("8:30 PM") == time(20, 30)
    assert core.parse_time("2030z") == time(20, 30)
    assert core.parse_time("0,5") == time(12, 0)
    with pytest.raises(ValueError):
        core.parse_time("25:00")


def test_date_heure_ensemble():
    assert core.parse_datetime("2026-12-07 20:30") == (date(2026, 12, 7), time(20, 30))
    assert core.parse_datetime("2026-12-07T20:30:00Z") == (date(2026, 12, 7), time(20, 30))
    assert core.parse_datetime("07/12/2026 20h30") == (date(2026, 12, 7), time(20, 30))
    assert core.parse_datetime("20261207 203000") == (date(2026, 12, 7), time(20, 30))
    assert core.parse_datetime("2026-12-07T21:30:00+01:00") == (date(2026, 12, 7), time(20, 30))
    assert core.parse_datetime("2026-12-08 00:30+01:00") == (date(2026, 12, 7), time(23, 30))


def test_frequences_et_bandes():
    assert core.parse_freq("14.074") == pytest.approx(14.074)
    assert core.parse_freq("14,074") == pytest.approx(14.074)
    assert core.parse_freq("14074") == pytest.approx(14.074)            # kHz
    assert core.parse_freq("14074000") == pytest.approx(14.074)         # Hz
    assert core.parse_freq("145.500 MHz") == pytest.approx(145.5)
    assert core.parse_freq("7074 kHz") == pytest.approx(7.074)
    assert core.parse_freq("1296.2") == pytest.approx(1296.2)           # 23 cm reste en MHz
    assert core.parse_freq("3573", "mhz") == pytest.approx(3573)
    assert core.band_of(14.074) == "20m" and core.band_of(432.2) == "70cm"
    assert core.parse_band("20M") == "20m" and core.parse_band("20") == "20m"
    assert core.parse_band("14") == "20m" and core.parse_band("144") == "2m"
    assert core.parse_band("70 cm") == "70cm" and core.parse_band("1.25m") == "1.25m"
    assert core.parse_band("7 MHz") == "40m"


def test_modes():
    assert core.parse_mode("usb") == ("SSB", "USB")
    assert core.parse_mode("FT4") == ("MFSK", "FT4")
    assert core.parse_mode("ft8") == ("FT8", None)
    assert core.parse_mode("PSK31") == ("PSK", "PSK31")
    assert core.parse_mode("C4FM") == ("DIGITALVOICE", "C4FM")
    assert core.parse_mode("BLU") == ("SSB", None)


def test_correspondance_automatique():
    h = ["Indicatif", "Date", "Heure UTC", "Fréquence (MHz)", "Bande", "Mode", "RST envoyé", "RST reçu",
         "Prénom", "QTH", "Locator", "Commentaire", "Bizarre"]
    assert core.guess_mapping(h) == ["CALL", "QSO_DATE", "TIME_ON", "FREQ", "BAND", "MODE", "RST_SENT",
                                     "RST_RCVD", "NAME", "QTH", "GRIDSQUARE", "COMMENT", ""]
    assert core.guess_mapping(["Call", "RST", "RST"]) == ["CALL", "RST_SENT", "RST_RCVD"]
    assert core.guess_mapping(["call", "Date"], [["F4JCF", "2026-12-07 20:30"]]) == ["CALL", DATETIME]


CSV_FR = ("﻿Indicatif;Date;Heure;Fréquence;Mode;RST env;RST reçu;Prénom;Locator;Commentaire\r\n"
          "f5abc;07/12/2026;20:30;14,074;FT8;-10;-12;Jérôme;jn33lp;Très bon signal\r\n"
          "EA3XYZ;07/12/2026;2045;7074;usb;59;57;;;\r\n"
          ";;;;;;;;;\r\n"
          "DL1AAA;;21:00;14.2;SSB;59;59;;;\r\n").encode("utf-8")


def test_lecture_csv():
    d = core.read_csv(CSV_FR)
    assert d.delimiter == ";" and d.encoding == "utf-8"
    assert d.headers[0] == "Indicatif" and len(d.rows) == 4 and d.first_line == 2
    d2 = core.read_csv("Call,Date\nF4JCF,2026-12-07\n".encode("cp1252"))
    assert d2.delimiter == "," and d2.rows == [["F4JCF", "2026-12-07"]]
    d3 = core.read_csv("sep=;\nCall;Nom\nF4JCF;Jean-Marie\n".encode("cp1252"))
    assert d3.headers == ["Call", "Nom"] and d3.rows[0][1] == "Jean-Marie" and d3.first_line == 3
    d4 = core.read_csv("Call;Nom\nF4JCF;Jérôme\n".encode("cp1252"))
    assert d4.encoding == "cp1252" and d4.rows[0][1] == "Jérôme"


def test_conversion_complete(tmp_path):
    d = core.read_csv(CSV_FR)
    mp = core.guess_mapping(d.headers, d.rows)
    opts = Options(fixed={"STATION_CALLSIGN": "f4jcf", "MY_GRIDSQUARE": "JN33LP"})
    r = core.convert(d, mp, opts)
    assert len(r.qsos) == 2 and r.empty == 1
    assert r.errors == [(5, "date absente")]
    line, q = r.qsos[0]
    assert line == 2
    assert q["CALL"] == "F5ABC" and q["QSO_DATE"] == "20261207" and q["TIME_ON"] == "203000"
    assert q["FREQ"] == "14.074" and q["BAND"] == "20m" and q["MODE"] == "FT8"
    assert q["GRIDSQUARE"] == "JN33lp" and q["STATION_CALLSIGN"] == "F4JCF"
    q2 = r.qsos[1][1]
    assert q2["FREQ"] == "7.074" and q2["BAND"] == "40m" and q2["MODE"] == "SSB" and q2["SUBMODE"] == "USB"

    out = tmp_path / "log.adi"
    core.write_adif(out, r.qsos, opts, "log.csv")
    text = out.read_bytes().decode("utf-8")
    assert "<EOH>" in text and text.count("<EOR>") == 2
    assert "<NAME:6>Jerome" in text and "<COMMENT:15>Tres bon signal" in text
    for name, n, value in re.findall(r"<(\w+):(\d+)>([^<]*?)(?= <|\r?\n|$)", text):
        assert len(value.encode()) == int(n), name


def test_heure_locale():
    d = core.read_csv(b"call,date,time,band,mode\nF4JCF,2026-07-01,00:30,40m,CW\nF4JCF,2026-12-07,20:30,40m,CW\n")
    r = core.convert(d, core.guess_mapping(d.headers), Options(local_time=True))
    assert (r.qsos[0][1]["QSO_DATE"], r.qsos[0][1]["TIME_ON"]) == ("20260630", "223000")   # été : UTC+2
    assert r.qsos[1][1]["TIME_ON"] == "193000"                                             # hiver : UTC+1


def test_rst_par_defaut_et_garder_incomplets():
    d = core.read_csv(b"call,date,time,mode\nF4JCF,2026-12-07,2030,CW\n,2026-12-07,2031,SSB\n")
    mp = core.guess_mapping(d.headers)
    r = core.convert(d, mp, Options(default_rst=True))
    assert r.qsos[0][1]["RST_SENT"] == "599" and len(r.errors) == 1
    r2 = core.convert(d, mp, Options(keep_incomplete=True))
    assert len(r2.qsos) == 2 and r2.qsos[1][1]["CALL"] == "INCONNU0"


def test_champ_libre_et_qsl():
    d = core.read_csv(b"call;date;time;band;mode;qsl;my_sig_info;MON_CHAMP\nF4JCF;2026-12-07;2030;20m;CW;oui;f-1234;x\n")
    mp = core.guess_mapping(d.headers)
    mp[5] = "QSL_SENT"
    mp[7] = "APP_JCF_PERSO"
    q = core.convert(d, mp).qsos[0][1]
    assert q["QSL_SENT"] == "Y" and q["MY_SIG_INFO"] == "f-1234" and q["APP_JCF_PERSO"] == "x"


def test_messages_en_anglais():
    from csv2adif import i18n
    d = core.read_csv(b"call,date,time\n,2026-12-07,2030\nF4JCF,2026-13-45,2030\n")
    try:
        i18n.set_lang("en")
        r = core.convert(d, core.guess_mapping(d.headers))
        assert r.errors == [(2, "callsign missing"), (3, "impossible date: “2026-13-45”")]
        assert "CSV to ADIF conversion" in core.adif_text([])
    finally:
        i18n.set_lang("fr")
    assert core.convert(d, core.guess_mapping(d.headers)).errors[0] == (2, "indicatif absent")
