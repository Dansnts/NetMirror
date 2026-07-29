# SDN P2V EVE-NG - Outil de Migration Physique vers Virtuel

Boite a outils automatisee pour migrer les configurations reseau physiques Aruba AOS-CX vers environnements virtuels EVE-NG.

**Etudiant:** Dani Faria dos Santos Dos Santos ([dani.fariadossantos@heig-vd.ch](mailto:dani.fariadossantos@heig-vd.ch))
**Institution:** HEIG-VD
**Projet:** Du Physique de Production au Virtuel de Lab en Un Clic

---

## Table des matieres

- [Vue d'ensemble](#vue-densemble)
- [Fonctionnalites cles](#fonctionnalites-cles)
- [Limitations critiques](#limitations-critiques)
- [Demarrage rapide](#demarrage-rapide)
- [Architecture](#architecture)
- [Documentation des outils](#documentation-des-outils)
- [Remapping des ports](#remapping-des-ports)
- [Gestion VXLAN](#gestion-vxlan)
- [Depannage](#depannage)
- [Contexte du projet](#contexte-du-projet)

---

## Vue d'ensemble

Cette boite a outils automatise le workflow complet de migration Physical-to-Virtual (P2V) pour reseaux Aruba AOS-CX vers la plateforme de virtualisation EVE-NG. Elle gere le nettoyage des configurations, la decouverte de topologie depuis LLDP, et la generation de fichiers UNL avec configurations embarquees en base64.

### Fonctionnalites cles

- **Workflow P2V automatise** - Une seule commande pour convertir l'infrastructure physique en lab virtuel
- **Nettoyage de configuration** - Supprime les commandes non supportees et adapte les configs pour environnement virtuel
- **Decouverte de topologie** - Construit automatiquement la topologie reseau depuis informations LLDP
- **Remapping de ports** - Traduction automatique des numeros de ports physiques vers contraintes virtuelles
- **Injection de configs** - Embarque les configurations encodees en base64 directement dans fichiers UNL
- **Filtrage VXLAN** - Gere les limitations VXLAN (32 max sur switches virtuels)
- **Validation** - Verifications pre-vol des limites de ports (9 ports max par switch virtuel)

---

## Limitations critiques

**IMPORTANT:** Les switches virtuels Aruba AOS-CX sur EVE-NG ont des contraintes materielles:

| Ressource | Limite |
|----------|-------|
| Ports management | 1 (mgmt) |
| Ports reseau | 9 (1/1/1 a 1/1/9) |
| VXLANs | 32 maximum |

Ceci est une **limitation materielle** qui ne peut pas etre contournee. Les topologies doivent etre concues en consequence.

---

## Demarrage rapide

### Prerequis

- Python 3.6+
- Plateforme EVE-NG (Community ou Pro)
- Infrastructure reseau physique Aruba AOS-CX
- LLDP active sur tous les switches

### Installation

```bash
# Cloner le depot
git clone <repository-url>
cd sdn-p2v-eveng

# Aucune dependance externe requise - utilise bibliotheque standard Python uniquement
```

### Utilisation de base

```bash
# 1. Preparer structure de dossiers
mkdir -p data/my-lab/{configs,lldp}

# 2. Copier configs physiques et sorties LLDP
cp /chemin/vers/physique/*.conf data/my-lab/configs/
cp /chemin/vers/lldp/lldp-*.conf data/my-lab/lldp/

# 3. Lancer conversion P2V automatisee
python3 python/phy2vir/P2V.py data/my-lab my-lab.unl

# 4. Importer fichier UNL genere dans EVE-NG
# Le fichier contient topologie + configurations encodees en base64
```

### Convention de nommage des fichiers

**CRITIQUE:** Les fichiers doivent suivre des conventions strictes:

```
Config physique:  SWB-CHE-LAB-1.conf
Sortie LLDP:      lldp-SWB-CHE-LAB-1.conf
```

Le nom de base doit etre identique entre fichiers config et LLDP.

---

## Architecture

### Structure du projet

```
sdn-p2v-eveng/
|-- python/
|   |-- phy2vir/                    # Outils de conversion P2V
|   |   |-- P2V.py                  # Script d'orchestration principal
|   |   |-- ArubaConfigCleaner.py   # Nettoyage configs Aruba AOS-CX
|   |   |-- AristaConfigCleaner.py  # Nettoyage configs Arista EOS
|   |   |-- LLDPToUNL.py            # Generation de topologie
|   |   `-- vxlan_config.yaml       # Config filtrage VXLAN
|   `-- eveApi/                     # Client API EVE-NG
|       |-- eve_ng_api.py           # Wrapper API REST EVE-NG
|       |-- script.py               # Menu interactif (labs/nodes)
|       `-- secrets.enc.yaml        # Identifiants chiffres (SOPS)
|
|-- docs/                           # Documentation detaillee
|   |-- DOCUMENTATION.md            # Documentation technique complete
|   `-- EVE_API_SECRETS.md          # Gestion des secrets (SOPS/age)
|
|-- data/                           # Vos donnees de lab (a creer)
|   `-- <nom-lab>/
|       |-- configs/                # Configs physiques brutes
|       `-- lldp/                   # Sorties LLDP voisins
|
`-- README.md                       # Ce fichier
```

### Pipeline de workflow

```
[Infrastructure Physique]
         |
         v
[1. Collecte de donnees]
    show running-config
    show lldp neighbor-info detail
         |
         v
[2. Nettoyage config]
    ArubaConfigCleaner.py
    - Supprime commandes non supportees
    - Remappe ports (47->8, 48->9, 49->7)
    - Filtre VXLANs
         |
         v
[3. Generation topologie]
    LLDPToUNL.py
    - Parse relations LLDP
    - Construit graphe reseau
    - Genere structure UNL
         |
         v
[4. Injection config]
    - Encode configurations en base64
    - Embarque dans fichier UNL
         |
         v
[5. Import EVE-NG]
    Import UNL -> Demarrage switches
    Configs auto-chargees
```

---

## Documentation des outils

### P2V.py - Script d'orchestration principal

Orchestration complete du workflow P2V automatise.

```bash
python3 python/phy2vir/P2V.py <dossier_input> [sortie.unl]
```

**Documentation complete:** [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md#p2vpy---orchestration)

---

### ArubaConfigCleaner.py - Nettoyage de configuration

Transforme configurations physiques brutes en configs pretes pour virtuel.

**Transformations cles:**
- Extrait config depuis format de sortie Ansible
- Supprime mots de passe admin et blocs VSF
- Supprime commandes non supportees (UBT, client track, etc.)
- Remappe ports physiques vers numeros de ports virtuels
- Filtre VXLANs pour rester dans limite de 32 VXLANs

```bash
python3 python/phy2vir/ArubaConfigCleaner.py <input> [dossier_sortie] [vxlan_config.yaml]
```

**Documentation complete:** [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md#arubaconfigcleanerpy---nettoyage-aruba)

---

### AristaConfigCleaner.py - Nettoyage de configuration (Arista EOS)

Equivalent d'ArubaConfigCleaner.py pour les switches Arista EOS (vEOS).

**Transformations cles:**
- Supprime passwords et blocs AAA/RADIUS/TACACS
- Injecte `zerotouch disable` pour eviter le reset de config au boot
- Remappe les ports physiques vers virtuels
- Limite les interfaces Ethernet (max 8 en virtuel)

```bash
python3 python/phy2vir/AristaConfigCleaner.py <input> [dossier_sortie] [port_mapping.yaml]
```

**Documentation complete:** [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md#aristaconfigcleanerpy---nettoyage-arista)

---

### LLDPToUNL.py - Generation de topologie

Genere fichiers UNL EVE-NG depuis informations LLDP voisins.

**Fonctionnalites cles:**
- Parsing LLDP et decouverte topologie
- Remapping automatique de ports
- Validation nombre de ports (limite 9 ports)
- Injection optionnelle config base64
- Deduplication connexions bidirectionnelles

```bash
python3 python/phy2vir/LLDPToUNL.py <dossier_lldp> [sortie.unl] [dossier_configs]
```

**Documentation complete:** [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md#lldptounlpy---generation-topologie)

---

### eve_ng_api.py / script.py - Client API EVE-NG

Petit client Python pour l'API REST d'EVE-NG (hors pipeline P2V): consulter les
labs, lister/demarrer/arreter des nodes, exporter la config d'un lab en YAML.

```bash
python3 python/eveApi/script.py
```

Les identifiants sont chiffres avec SOPS/age plutot que stockes en clair.
**Configuration:** [docs/EVE_API_SECRETS.md](docs/EVE_API_SECRETS.md)

---

## Remapping des ports

Les switches physiques utilisent souvent des numeros de ports eleves pour les uplinks. Les switches virtuels sont limites aux ports 1/1/1 a 1/1/9.

**Remapping automatique:**

| Port physique | Port virtuel | Usage |
|--------------|--------------|---------|
| 1/1/47 | 1/1/8 | Uplink vers Spine 1 |
| 1/1/48 | 1/1/9 | Uplink vers Spine 2 |
| 1/1/49 | 1/1/7 | Uplink externe |
| 1/1/1-6 | Inchange | Downlinks/Access |

**Strategie d'allocation de ports:**
- Ports 1-6: Downlinks et connexions access
- Ports 7-9: Uplinks (spines, externe)

---

## Gestion VXLAN

Les switches virtuels supportent maximum 32 VXLANs. Utilisez `vxlan_config.yaml` pour filtrer:

```yaml
# Conserver uniquement VNIs specifies
vxlans_to_keep:
  - 100
  - 200
  - 300

# Conserver uniquement VLANs specifies
vlans_to_keep:
  - 10
  - 20
  - 30
```

Placez ce fichier dans `python/phy2vir/` ou specifiez le chemin comme argument.

---

## Depannage

### Problemes courants

| Probleme | Solution |
|-------|----------|
| "Aucun fichier LLDP trouve" | Verifier que fichiers commencent par `lldp-` et ont extension `.conf` |
| "Config non trouvee pour switch X" | Verifier nommage: `lldp-SWITCH.conf` <-> `SWITCH.conf` |
| "Limite de ports depassee" | Restructurer topologie ou utiliser LAG/LACP |
| "Limite VXLAN depassee" | Creer `vxlan_config.yaml` pour filtrer VXLANs |

**Depannage detaille:** Voir [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md#troubleshooting)

---

## Contexte du projet

### Objectifs

Construire une automation pour importer topologie et configuration depuis Switch Fabric physique en production, l'ajuster, et deployer exactement la meme topologie dans un environnement virtualise EVE-NG.

### Activites

1. **Collecte de donnees**
   - Rassembler configuration en cours d'execution et topologie LLDP
   - Stocker sorties en format structure

2. **Traduction de configuration**
   - Traduire configs physiques vers exigences appliance virtuelle
   - Principalement reecriture noms interfaces et suppression fonctionnalites

3. **Deploiement topologie**
   - Generer fichier UNL pour EVE-NG
   - Embarquer configurations en base64
   - Supporter import automatise

4. **Validation**
   - Verifier que listes voisins LLDP correspondent
   - Valider connectivite

### Technologies

- **Plateformes:** EVE-NG, Aruba AOS-CX
- **Langages:** Python 3.6+
- **Formats:** YAML, XML (UNL), base64
- **Protocoles:** LLDP

### References

- [Documentation API EVE-NG](https://www.eve-ng.net/index.php/how-to-eve-ng-api/)
- [Aruba AOS-CX sur EVE-NG](https://www.eve-ng.net/index.php/documentation/howtos/howto-add-aruba-cx-switch/)
- [Page telechargement AOS-CX](https://networkingsupport.hpe.com/globalsearch#q=6300m&tab=Software)

---

## Historique des versions

| Version | Date | Auteur | Changements |
|---------|------|--------|---------|
| 1.1 | 2026-01-07 | Dani Faria dos Santos | Ajout d'un pré-version d'un Cleaner de fichier brute Arista |
| 1.0 | 2026-01-07 | Fabien Bruchez | exemples configs Arista |
| 1.0 | 2026-01-07 | Dani Faria dos Santos | Workflow P2V automatise complet (P2V.py), documentation technique complete, restructuration fichiers (phy2vir/) |
| 0.4 | 2025-12-11 | Dani Faria dos Santos | Generateur UNL de base (LLDPToUNL), reorganisation structure projet, ajout configs switches |
| 0.3 | 2025-11-26 | Dani Faria dos Santos | Export Raw vers Aruba fonctionnel, connectivite reseau validee, support filtrage VXLAN via YAML |
| 0.2 | 2025-10-29 | Dani Faria dos Santos | Outils Python initiaux: conversion Ansible vers Aruba, premiers tests API EVE-NG |
| 0.1 | 2025-09-22 | Fabien Bruchez | Initiation projet, specifications, exemples configs AOS-CX, references EVE-NG |

---

## Licence

[Specifier licence]

## Support

Pour problemes ou questions:
- Creer issue dans le tracker du depot
- Contact: [dani.fariadossantos@heig-vd.ch](mailto:dani.fariadossantos@heig-vd.ch)
