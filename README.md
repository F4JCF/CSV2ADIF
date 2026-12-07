# JCF CSV2ADIF

*English: a Windows and Linux program that converts CSV logbooks into ADIF files — the interface is available in English (menu Language).*

Logiciel Windows et Linux qui convertit un fichier **CSV** (tableau Excel ou LibreOffice, carnet de trafic saisi à la main,
export d'un autre logiciel) en fichier **ADIF** (.adi), importable dans tous les logiciels de trafic radioamateur
(JCFLog, Log4OM, QLog…) et sur LoTW, eQSL, Club Log ou QRZ.com.

## Téléchargement

👉 **[Dernière version : CSV2ADIF.exe](https://github.com/F4JCF/CSV2ADIF/releases/latest/download/CSV2ADIF.exe)**

### Windows

Un seul fichier, à double-cliquer : aucune installation. Au premier lancement, Windows peut afficher
« Windows a protégé votre ordinateur » : cliquez sur *Informations complémentaires* puis *Exécuter quand même*.

### Linux (Linux Mint 21 / 22, Ubuntu 22.04 et plus récents)

- 👉 **[CSV2ADIF-x86_64.AppImage](https://github.com/F4JCF/CSV2ADIF/releases/latest/download/CSV2ADIF-x86_64.AppImage)** :
  un seul fichier, sans installation. Clic droit → *Propriétés* → *Permissions* → cocher
  *Autoriser l'exécution du fichier comme un programme*, puis double-clic. Se met à jour tout seul.
- ou 👉 **[csv2adif_amd64.deb](https://github.com/F4JCF/CSV2ADIF/releases/latest/download/csv2adif_amd64.deb)** :
  double-clic pour l'installer ; le logiciel apparaît dans le menu des applications (catégorie Radioamateur).

Un fichier [`exemple.csv`](exemples/exemple.csv) permet d'essayer.

## Ce que fait le logiciel

1. **Ouvre le CSV** (bouton ou glisser-déposer) : séparateur `;` `,` tabulation et encodage des accents reconnus seuls.
2. **Propose la correspondance des colonnes** d'après leurs titres (Indicatif → CALL, Date → QSO_DATE,
   Heure → TIME_ON, Fréquence → FREQ, Locator → GRIDSQUARE…), en français comme en anglais. Tout est modifiable,
   et la correspondance est mémorisée pour les fichiers ayant les mêmes colonnes.
3. **Interprète les valeurs** :
   - dates `07/12/2026`, `2026-12-07`, `20261207`, `7 déc. 2026`, dates Excel ; date et heure dans une même colonne ;
   - heures `20:30`, `2030`, `20h30`, `8:30 PM` ; conversion de l'heure française (été/hiver) en UTC ;
   - fréquences en MHz, kHz ou Hz, virgule ou point ; bande calculée depuis la fréquence ;
   - modes à la norme ADIF : USB/LSB → SSB + sous-mode, FT4 → MFSK/FT4, PSK31 → PSK/PSK31, C4FM/DMR → DIGITALVOICE ;
   - indicatifs en majuscules, locators au bon format, QSL « oui/non » → Y/N.
4. **Valeurs fixes** ajoutées à chaque QSO (mon indicatif, mon locator, puissance, référence POTA/WWFF/SOTA…).
5. **Aperçu coloré** : QSO prêts, à vérifier (orange), lignes ignorées (rouge) avec le numéro de ligne du CSV.
6. **Enregistre l'ADIF 3.1.4**, avec ou sans accents (sans accents conseillé pour LoTW / eQSL).

Le logiciel existe **en français et en anglais** (menu *Langue / Language*).

Le logiciel se met à jour tout seul : au démarrage il signale une nouvelle version et propose de l'installer.

## Pour les curieux

- `csv2adif/core.py` : toute la conversion (sans interface), testée par `tests/test_core.py` ;
- `csv2adif/app.py` : la fenêtre (PySide6 / Qt) ;
- l'exe Windows, l'AppImage et le .deb Linux sont construits par GitHub Actions (`.github/workflows/build.yml`) à chaque modification,
  et publié dans *Releases* quand le numéro de version change.

Licence : GPL v3 — par F4JCF.
