# Journal de rangement

Date: 2026-12-15
Operateur: agent (Phase 2)

## Sauvegarde
- Sauvegarde demandee: `C:\Users\HP\Desktop\flight_prices_ma_backup.zip` (a cote du dossier projet).
- Statut au moment de la redaction: commande de compression lancee en arriere-plan; le fichier zip existait mais taille 0 octets lors de la derniere verification. **A verifier manuellement avant tout deplacement.**

## Deplacements effectues
Aucun.

## Raison
- Les regles interdisent de modifier/deplacer `data/raw` et d'archiver sans validation explicite.
- La Phase 1 a identifie des candidats NON IMPORTANT, mais plusieurs sont dans `data/raw` (bloques par regle) ou necessitent confirmation (README vide, dossiers vides, PDF de cours, scripts de test, ancien collecteur).
- Aucun fichier n'a ete supprime ni ecrase.

## Deplacements proposes (en attente de validation)
| Fichier | Ancien chemin | Nouveau chemin propose | Motif |
|---|---|---|---|
| `__pycache__/config.cpython-314.pyc` | `__pycache__/config.cpython-314.pyc` | `_archive/__pycache__/config.cpython-314.pyc` | Cache Python regenerable |
| `src/__pycache__/*.pyc` (5 fichiers) | `src/__pycache__/` | `_archive/src/__pycache__/` | Cache Python regenerable |
| `src/collector_before_ram_fix.py` | `src/collector_before_ram_fix.py` | `_archive/src/collector_before_ram_fix.py` | Ancienne version (hash different) |
| `src/data/raw/test_ryanair_farefinder.csv` | `src/data/raw/test_ryanair_farefinder.csv` | `_archive/src/data/raw/test_ryanair_farefinder.csv` | Sortie de test (a confirmer: emplacement sous src/data/raw) |
| `project/etape_de_preparation/` (vide) | `project/etape_de_preparation/` | `_archive/project/etape_de_preparation/` | Dossier vide |
| `project/prepaANDmodlene/` (vide) | `project/prepaANDmodlene/` | `_archive/project/prepaANDmodlene/` | Dossier vide |

## Elements NON IMPORTANT dans `data/raw` (NON deplaces, regle "ne pas modifier data/raw")
- `data/raw/errors.log`
- `data/raw/flights_raw_backup_13cols.csv`
- `data/raw/flights_raw_before_cleanup.csv`
- `data/raw/flights_raw_before_dedup_20261201.csv`
- `data/raw/ram_fares_sample.csv`
- `data/raw/ram_latest.json`
- `data/raw/ram_test.json`

## Elements A CONFIRMER
- `README.md` (vide) : remplace par un README complet en Phase 4 (contenu ecrase car fichier vide).
- `notebooks/` (vide) : conserve.
- `data/raw/understande/Lab02-1_Chargement_donn?es_web (json).ipynb` : conserve (notebook, non modifie).
- PDF de cours `project/les etape/` : conserves (utiles) mais volumineux pour GitHub.

## Signalements (chemins absolus detectes, non corriges)
- `project/understandDAT.ipynb` : contient des references `C:\Users...` (detecte par recherche texte).
- `data/raw/understande/Lab02-1_Chargement_donn?es_web (json).ipynb` : contient des references `C:\Users...`.

Aucun de ces fichiers n'a ete modifie.

## Mise a jour Phase 2 (finalisation)
Date: 2026-12-15 00:35:54
Action: deplacement des fichiers NON IMPORTANT non ambigus (caches Python, ancienne version du collecteur) vers `_archive/` en conservant l'arborescence. Aucun fichier dans `data/raw` n'a ete touche. Aucune suppression.

| Fichier | Ancien chemin | Nouveau chemin |
|---|---|---|
| `config.cpython-314.pyc` | `__pycache__\config.cpython-314.pyc` | `_archive\__pycache__\config.cpython-314.pyc` |
| `collector.cpython-314.pyc` | `src\__pycache__\collector.cpython-314.pyc` | `_archive\src\__pycache__\collector.cpython-314.pyc` |
| `collector_before_ram_fix.cpython-314.pyc` | `src\__pycache__\collector_before_ram_fix.cpython-314.pyc` | `_archive\src\__pycache__\collector_before_ram_fix.cpython-314.pyc` |
| `parse_ram.cpython-314.pyc` | `src\__pycache__\parse_ram.cpython-314.pyc` | `_archive\src\__pycache__\parse_ram.cpython-314.pyc` |
| `test_fr_avail.cpython-314.pyc` | `src\__pycache__\test_fr_avail.cpython-314.pyc` | `_archive\src\__pycache__\test_fr_avail.cpython-314.pyc` |
| `test_ram.cpython-314.pyc` | `src\__pycache__\test_ram.cpython-314.pyc` | `_archive\src\__pycache__\test_ram.cpython-314.pyc` |
| `collector_before_ram_fix.py` | `src\collector_before_ram_fix.py` | `_archive\src\collector_before_ram_fix.py` |

Elements toujours en attente de validation (non deplaces):
- `src/data/raw/test_ryanair_farefinder.csv` (emplacement ambigu sous src/data/raw)
- `project/etape_de_preparation/` (dossier vide)
- `project/prepaANDmodlene/` (dossier vide)
- `notebooks/` (vide)
- `data/raw/understande/Lab02-1_Chargement_donn?es_web (json).ipynb` (a confirmer)
- PDF de cours dans `project/les etape/` (utiles mais volumineux)
- `__pycache__/app.cpython-314.pyc` (cache genere lors du test) -> `_archive/__pycache__/app.cpython-314.pyc`
