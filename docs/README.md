# Outils P2V pour EVE-NG - Aruba AOS-CX

Conversion automatique de configurations reseau physiques Aruba vers environnement virtuel EVE-NG.

## LIMITATION CRITIQUE

Les switches virtuels Aruba AOS-CX sur EVE-NG sont limites a:
- **1 port management** (mgmt)
- **9 ports reseau** (1/1/1 a 1/1/9)

Cette limitation HARDWARE est NON CONTOURNABLE.

## Quick Start

### Workflow complet en 3 etapes

```bash
# 1. Preparer la structure
mkdir -p data/mon-lab/{configs,lldp}
cp configs_physiques/*.conf data/mon-lab/configs/
cp lldp_outputs/lldp-*.conf data/mon-lab/lldp/

# 2. Conversion automatique P2V
python3 python/phy2vir/P2V_Complete.py data/mon-lab mon-lab.unl

# 3. Importer dans EVE-NG
# Le fichier mon-lab.unl contient topologie + configs en base64
```

### Convention de nommage IMPORTANTE

Les fichiers doivent correspondre:
- Config brute: `SWB-CHE-LAB-1.conf`
- Fichier LLDP: `lldp-SWB-CHE-LAB-1.conf`

Le nom commun (`SWB-CHE-LAB-1`) doit etre identique.

## Outils disponibles

### P2V_Complete.py - Script principal
Orchestration complete du workflow P2V.
- [Documentation detaillee](P2V_COMPLETE.md)

### ArubaConfigCleaner.py - Nettoyage des configs
Transforme les configs physiques brutes en configs propres pour EVE-NG.
- [Documentation detaillee](ARUBA_CONFIG_CLEANER.md)

### LLDPToUNL.py - Generation de topologie
Cree le fichier UNL depuis les fichiers LLDP avec injection base64 optionnelle.
- [Documentation detaillee](LLDP_TO_UNL.md)

## Structure du projet

```
sdn-p2v-eveng/
├── python/
│   └── phy2vir/              # Scripts de conversion
│       ├── P2V_Complete.py
│       ├── ArubaConfigCleaner.py
│       ├── LLDPToUNL.py
│       └── vxlan_config.yaml
├── docs/                      # Documentation
│   ├── README.md             # Ce fichier
│   ├── P2V_COMPLETE.md
│   ├── ARUBA_CONFIG_CLEANER.md
│   └── LLDP_TO_UNL.md
└── data/                      # Vos donnees (a creer)
    └── mon-lab/
        ├── configs/
        └── lldp/
```

## Workflow detaille

### 1. Collecte depuis infrastructure physique

Sur chaque switch:
```bash
show running-config > SWB-CHE-LAB-1.conf
show lldp neighbor-info detail > lldp-SWB-CHE-LAB-1.conf
```

### 2. Conversion P2V

**Option A: Script complet (RECOMMANDE)**
```bash
python3 python/phy2vir/P2V_Complete.py data/mon-lab mon-lab.unl
```

**Option B: Etape par etape**
```bash
# Etape 1: Nettoyer les configs
python3 python/phy2vir/ArubaConfigCleaner.py data/mon-lab/configs/ configs_clean/

# Etape 2: Generer le UNL avec configs
python3 python/phy2vir/LLDPToUNL.py data/mon-lab/lldp/ mon-lab.unl configs_clean/
```

### 3. Import dans EVE-NG

1. Menu → Lab → Import
2. Selectionner le fichier .unl
3. Start all nodes
4. Les configs sont deja chargees automatiquement

## Limitations

- Maximum 9 ports reseau par switch virtuel
- Seuls les switches Aruba AOS-CX supportes
- Maximum 32 VXLANs par switch virtuel
- Fonctionnalites hardware non supportees: PoE, UBT, VSF, stacking

## Depannage

### "Aucun fichier LLDP trouve"
- Verifier que les fichiers commencent par `lldp-`
- Extension `.conf` requise
- Places dans le bon dossier

### "Config non trouvee pour switch X"
- Verifier la correspondance des noms
- Config: `SWITCH.conf` ↔ LLDP: `lldp-SWITCH.conf`

### "Port limit exceeded"
Le switch depasse 9 ports. Solutions:
- Restructurer la topologie
- Utiliser LAG/LACP pour agreger des liens
- Ajouter des switches intermediaires

## Support

Pour signaler un bug ou suggerer une amelioration, creer une issue dans le depot Git.
