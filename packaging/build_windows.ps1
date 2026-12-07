# Construit CSV2ADIF.exe : un seul fichier à double-cliquer (Python et Qt embarqués).
# Exécuté par GitHub Actions sur windows-latest.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
Remove-Item -Recurse -Force build, dist, out -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force out | Out-Null

pyinstaller --noconfirm --clean --onefile --windowed --name "CSV2ADIF" --paths . `
  --icon packaging/csv2adif.ico `
  --add-data "csv2adif/icon.png:csv2adif" `
  --collect-data tzdata `
  --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets `
  --exclude-module PySide6.Qt3DCore --exclude-module PySide6.QtQuick --exclude-module PySide6.QtQml `
  --exclude-module PySide6.QtMultimedia --exclude-module PySide6.QtCharts --exclude-module PySide6.QtPdf `
  --exclude-module tkinter `
  packaging/run.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller a échoué" }
Copy-Item dist/CSV2ADIF.exe out/
Copy-Item exemples/exemple.csv out/exemple.csv
Get-ChildItem out
