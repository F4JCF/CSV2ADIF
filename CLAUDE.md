# Consignes pour les évolutions de JCF CSV2ADIF

À chaque modification livrée à l'utilisateur :

1. Augmenter `VERSION` dans `csv2adif/__init__.py` (1.0.0 → 1.0.1 pour une correction, 1.1.0 pour une nouveauté).
   C'est le changement de numéro qui déclenche la publication d'une *Release* vX.Y.Z par GitHub Actions,
   et donc la fenêtre « Mise à jour disponible » chez les utilisateurs.
2. Réécrire `NOTES.md` : nouveautés de la version, en français simple.
3. Mettre à jour le mode d'emploi (`HELP_HTML` dans `csv2adif/app.py`) et le README.
4. Garder le nom du fichier publié sans numéro de version (`CSV2ADIF.exe`, `CSV2ADIF-x86_64.AppImage`, `csv2adif_amd64.deb`) : `updater.py` le cherche par son nom.
5. Ajouter un test dans `tests/test_core.py` pour toute évolution de la conversion (`csv2adif/core.py`, sans Qt).

L'utilisateur ne peut pas lancer Python : toujours livrer par GitHub Actions (exe Windows unique, AppImage et .deb Linux).
Aucune donnée personnelle (indicatif, locator…) ne doit être enregistrée dans l'exe : les valeurs fixes sont vides par défaut.
