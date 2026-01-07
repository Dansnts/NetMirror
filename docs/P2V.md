# P2V_Complete.py - Script d'orchestration P2V

Script principal qui automatise le workflow complet de conversion Physical to Virtual.

## Description

P2V_Complete.py orchestre automatiquement:
1. Validation de la structure des dossiers
2. Nettoyage des configs physiques brutes (via ArubaConfigCleaner.py)
3. Generation de la topologie depuis LLDP (via LLDPToUNL.py)
4. Injection des configs nettoyees en base64 dans le UNL
5. Production d'un fichier UNL pret a importer

## Usage

```bash
python3 python/phy2vir/P2V_Complete.py <dossier_input> [fichier_output.unl]
```

### Parametres

- `<dossier_input>` : Dossier contenant les sous-dossiers `configs/` et `lldp/` (REQUIS)
- `[fichier_output.unl]` : Nom du fichier UNL de sortie (optionnel, defaut: `lab-ready.unl`)

## Structure du dossier input REQUISE

```
data/mon-lab/                  # <dossier_input>
├── configs/                   # Configs physiques brutes (non traitees)
│   ├── SWB-CHE-LAB-1.conf
│   ├── SWB-CHE-LAB-2.conf
│   └── SWC-CHE-LAB-1.conf
└── lldp/                      # Fichiers LLDP correspondants
    ├── lldp-SWB-CHE-LAB-1.conf
    ├── lldp-SWB-CHE-LAB-2.conf
    └── lldp-SWC-CHE-LAB-1.conf
```

### Convention de nommage CRITIQUE

Les noms de fichiers doivent correspondre:
- Config brute: `<NOM>.conf`
- Fichier LLDP: `lldp-<NOM>.conf`

Le `<NOM>` doit etre identique (exemple: `SWB-CHE-LAB-1`).

## Exemples

### Exemple basique

```bash
python3 python/phy2vir/P2V_Complete.py data/lab1
# Genere: lab-ready.unl
```

### Exemple avec nom personnalise

```bash
python3 python/phy2vir/P2V_Complete.py data/lab1 mon-lab-complet.unl
# Genere: mon-lab-complet.unl
```

### Workflow complet

```bash
# 1. Preparer les donnees
mkdir -p data/lab1/{configs,lldp}
cp /chemin/vers/configs/*.conf data/lab1/configs/
cp /chemin/vers/lldp/lldp-*.conf data/lab1/lldp/

# 2. Conversion P2V
python3 python/phy2vir/P2V_Complete.py data/lab1 lab1-ready.unl

# 3. Importer dans EVE-NG
# Le fichier lab1-ready.unl contient:
# - Topologie complete
# - Configs deja embarquees en base64
```

## Sortie du script

### Validation initiale

```
============================================================
Validation du dossier input
============================================================

[OK] 7 fichier(s) de config trouve(s)
[OK] 7 fichier(s) LLDP trouve(s)

[OK] Structure du dossier valide
```

### Etape 1: Nettoyage des configs

```
============================================================
ETAPE 1/3: Nettoyage des configurations
============================================================

Commande: python3 .../ArubaConfigCleaner.py data/lab1/configs/ /tmp/p2v_xxx/converted_configs

Modification du fichier : data/lab1/configs/SWB-CHE-LAB-1.conf
Fichier sauvegarde dans : /tmp/p2v_xxx/converted_configs/SWB-CHE-LAB-1.conf
...

[OK] Configs nettoyees dans: /tmp/p2v_xxx/converted_configs
```

### Etape 2: Generation du UNL

```
============================================================
ETAPE 2/3: Generation du fichier UNL
============================================================

Commande: python3 .../LLDPToUNL.py data/lab1/lldp/ lab1-ready.unl /tmp/p2v_xxx/converted_configs

[OK] 7 fichier(s) LLDP trouve(s)
...
[OK] Fichier UNL genere: lab1-ready.unl
```

### Resultat final

```
============================================================
CONVERSION P2V TERMINEE AVEC SUCCES
============================================================

Fichier UNL pret a importer dans EVE-NG:
  -> /chemin/complet/vers/lab1-ready.unl

Import dans EVE-NG:
  1. Ouvrir EVE-NG
  2. Import -> Browse -> Selectionner le fichier .unl
  3. Demarrer les switches
  4. Les configs sont deja chargees

============================================================
```

## Gestion des erreurs

### Erreur: Structure invalide

```
ERREURS DE VALIDATION:
  - Dossier configs/ manquant: /chemin/vers/data/lab1/configs
  - Dossier lldp/ manquant: /chemin/vers/data/lab1/lldp

Validation echouee. Corrigez les erreurs et reessayez.
```

**Solution**: Verifier la structure des dossiers et les chemins.

### Erreur: Nettoyage des configs echoue

```
ERREUR: Erreur lors du nettoyage des configs
```

**Solution**: Verifier que les fichiers de config sont valides et accessibles.

### Erreur: Generation UNL echouee

```
ERREUR: Erreur lors de la generation du fichier UNL
```

**Solution**: Verifier que les fichiers LLDP sont au bon format.

## Fichiers temporaires

Le script cree un dossier temporaire `/tmp/p2v_XXXXXX/` qui est automatiquement nettoye a la fin.

## Integration avec d'autres outils

Le script peut etre appele depuis:
- Scripts shell
- Pipelines CI/CD
- Autres scripts Python

Exemple d'integration:
```bash
#!/bin/bash
for lab in lab1 lab2 lab3; do
    python3 python/phy2vir/P2V_Complete.py "data/$lab" "output/$lab.unl"
done
```

## Notes importantes

- Le script necessite Python 3.6+
- Aucune dependance externe requise (bibliotheque standard uniquement)
- Les fichiers temporaires sont nettoyes meme en cas d'erreur
- Le script valide la structure avant de commencer le traitement
- Les configs sont automatiquement confirmees (pas d'interaction requise)
