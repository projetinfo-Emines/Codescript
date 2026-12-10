# -*- coding: utf-8 -*-
r"""Supprime les petites descriptions sous les titres de pages UM6P.

À déposer à la racine UM6P_WEB puis à exécuter depuis PowerShell :
    .\backend\venv\Scripts\python.exe .\SUPPRIMER_SOUS_TITRES_UM6P.py

Ne modifie pas la base de données, le backend ni les messages fonctionnels.
Une copie .bak de chaque fichier modifié est automatiquement créée.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / 'frontend' / 'src'
CATALOGUE = FRONTEND / 'components' / 'Catalogue.jsx'
PAGES = FRONTEND / 'pages'

if not CATALOGUE.is_file() or not PAGES.is_dir():
    sys.exit('ERREUR : placez ce script dans C:\\Users\\user\\Desktop\\UM6P_WEB, au meme niveau que frontend et backend.')

changes = []

def write_if_changed(path, old, new):
    if old == new:
        return
    backup = path.with_suffix(path.suffix + '.bak')
    if not backup.exists():
        backup.write_text(old, encoding='utf-8')
    path.write_text(new, encoding='utf-8')
    changes.append(path.relative_to(ROOT))

old = CATALOGUE.read_text(encoding='utf-8-sig')
lines = old.splitlines(keepends=True)
found_head = False
for i, line in enumerate(lines):
    if re.search(r'\bexport\s+function\s+Head\s*\(', line):
        found_head = True
        new_line = line.replace('{title,subtitle,children}', '{title,children}')
        new_line = new_line.replace('{subtitle&&<p>{subtitle}</p>}', '')
        new_line = new_line.replace('<p>{subtitle}</p>', '')
        new_line = new_line.replace('<h1>{title}</h1>', '<h1 style={{marginBottom:0}}>{title}</h1>')
        if new_line == line and ('subtitle' in line or '<h1>' in line):
            sys.exit('Format du composant Head inconnu. Aucune modification appliquee.')
        lines[i] = new_line
if not found_head:
    sys.exit('Composant Head introuvable : aucune modification appliquee.')
write_if_changed(CATALOGUE, old, ''.join(lines))

# Enlève aussi les valeurs des propriétés subtitle sous les titres de pages.
# Ne touche pas aux textes métier, boutons, notifications, alertes ni formulaires.
for path in sorted(PAGES.glob('*.jsx')):
    old = path.read_text(encoding='utf-8-sig')
    new = re.sub(r'(<Head\b[^>]*?)\s+subtitle="[^"]*"', r'\1', old)
    write_if_changed(path, old, new)

if changes:
    print('TERMINE : sous-titres supprimes dans :')
    for name in changes:
        print(' - ' + str(name))
    print('Copies de sauvegarde : fichiers .jsx.bak a cote des originaux.')
else:
    print('Aucun sous-titre a supprimer. Les changements sont deja appliques.')
print('Actualisez ensuite http://localhost:5173 (Ctrl + F5).')
