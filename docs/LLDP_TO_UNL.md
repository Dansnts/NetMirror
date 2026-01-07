# LLDPToUNL.py - Generateur de topologie EVE-NG

Cree un fichier UNL (topologie EVE-NG) depuis les fichiers LLDP des switches Aruba AOS-CX.

## Description

LLDPToUNL parse les fichiers LLDP pour decouvrir automatiquement la topologie reseau et generer un fichier UNL compatible EVE-NG.

### Fonctionnalites

1. **Parse les fichiers LLDP** Aruba AOS-CX
2. **Decouvre la topologie** automatiquement
3. **Genere le fichier UNL** avec nodes et liens
4. **Injection optionnelle** des configs en base64
5. **Remapping automatique** des ports physiques vers virtuels
6. **Validation** de la limite de 9 ports par switch
7. **Rapport detaille** du remapping et de l'utilisation des ports

## Usage

```bash
python3 python/phy2vir/LLDPToUNL.py <dossier_lldp> [fichier_sortie.unl] [dossier_configs]
```

### Parametres

- `<dossier_lldp>` : Dossier contenant les fichiers LLDP (REQUIS)
- `[fichier_sortie.unl]` : Fichier UNL a generer (optionnel, defaut: `output_topology.unl`)
- `[dossier_configs]` : Dossier contenant les configs nettoyees a embarquer en base64 (optionnel)

## Exemples

### Topologie seule (sans configs)

```bash
python3 python/phy2vir/LLDPToUNL.py lldp/ topology.unl
```

### Topologie avec configs embarquees

```bash
python3 python/phy2vir/LLDPToUNL.py lldp/ topology.unl configs_clean/
```

**IMPORTANT**: Les noms doivent correspondre:
- Fichier LLDP: `lldp-SWB-CHE-LAB-1.conf`
- Fichier config: `SWB-CHE-LAB-1.conf`

### Workflow complet P2V

```bash
# 1. Nettoyer les configs
python3 python/phy2vir/ArubaConfigCleaner.py configs_brutes/ configs_clean/

# 2. Generer UNL avec configs
python3 python/phy2vir/LLDPToUNL.py lldp/ lab-ready.unl configs_clean/
```

## Format des fichiers LLDP

### Nom de fichier

```
lldp-<NOM_SWITCH>.conf
```

Exemples:
- `lldp-SWB-CHE-LAB-1.conf`
- `lldp-SWC-CHE-LAB-1.conf`
- `lldp-Spine-1.conf`

### Contenu attendu

```
command: show lldp neighbor-info detail
response: LLDP Neighbor Information

---------------------------------
Port                           : 1/1/1
Neighbor Chassis-ID            : ec:67:94:6a:2b:00
Neighbor System-Name           : SWB-CHE-LAB-1
Neighbor Port-ID               : 1/1/47
Neighbor Management-Address    : 172.18.0.1
...
---------------------------------
Port                           : 1/1/2
Neighbor System-Name           : SWC-CHE-LAB-1
Neighbor Port-ID               : 1/1/48
...
```

## Sortie du script

### Decouverte de la topologie

```
============================================================
=== Generateur UNL depuis LLDP ===
============================================================

Recherche des fichiers LLDP dans : lldp/

[OK] 7 fichier(s) LLDP trouve(s):
  - lldp-SWB-CHE-LAB-1.conf
  - lldp-SWB-CHE-LAB-2.conf
  - lldp-SWC-CHE-LAB-1.conf
  ...

============================================================
Analyse des fichiers LLDP...
============================================================

Parsing: lldp-SWB-CHE-LAB-1.conf
  Connexion: SWB-CHE-LAB-1:1/1/8 <-> Spine-1:1/1/1 (local: 1/1/47→1/1/8)
  Connexion: SWB-CHE-LAB-1:1/1/9 <-> Spine-2:1/1/1 (local: 1/1/48→1/1/9)
...

[OK] Topologie decouverte:
  - Switches   : 7
  - Connexions : 14
```

### Rapport de remapping

```
============================================================
Remapping des ports effectue (Physical → Virtual)
============================================================

SWB-CHE-LAB-1:
   1/1/47 → 1/1/8
   1/1/48 → 1/1/9

SWB-CHE-LAB-2:
   1/1/47 → 1/1/8
   1/1/48 → 1/1/9

SWC-CHE-LAB-1:
   1/1/47 → 1/1/8
   1/1/48 → 1/1/9

============================================================
```

### Validation des limites

```
============================================================
Validation des limites de ports EVE-NG
============================================================
LIMITATION: Max 9 ports reseau par switch virtuel
============================================================

[OK] SWB-CHE-LAB-1: 7/9 ports
[OK] SWB-CHE-LAB-2: 6/9 ports
[OK] SWC-CHE-LAB-1: 8/9 ports
[OK] Spine-1: 5/9 ports
[OK] Spine-2: 5/9 ports
```

### Chargement des configs

```
============================================================
Generation du fichier UNL...
============================================================

Creation des nodes...
Chargement des configs depuis: configs_clean/

  [OK] Config trouvee: SWB-CHE-LAB-1.conf
  Node 1: SWB-CHE-LAB-1 @ (100, 100) [config: 1]
  [OK] Config trouvee: SWB-CHE-LAB-2.conf
  Node 2: SWB-CHE-LAB-2 @ (300, 100) [config: 1]
  ...
```

### Resultat final

```
============================================================
[OK] Fichier UNL genere avec succes
Fichier : lab-ready.unl
Nodes   : 7
Links   : 14
============================================================
```

## Remapping des ports

### Pourquoi ?

Les switches virtuels EVE-NG ont seulement 9 ports reseau (1/1/1 a 1/1/9).

### Mapping automatique

```
Port physique → Port virtuel
1/1/47        → 1/1/8
1/1/48        → 1/1/9
1/1/49        → 1/1/7
1/1/1-6       → Inchanges
```

Le remapping est applique automatiquement a TOUTES les connexions.

### Convention

- **Ports 1/1/1 a 1/1/6**: Downlinks / Access
- **Ports 1/1/7 a 1/1/9**: Uplinks (Spines, externe)

## Validation des limites

### Limite de 9 ports

Le script valide automatiquement que chaque switch n'utilise pas plus de 9 ports reseau.

### En cas de depassement

```
============================================================
AVERTISSEMENT: Limites depassees
============================================================

Les switches suivants depassent la limite de 9 ports:

  Spine-1: 12 ports utilises
     Ports: 1/1/1, 1/1/2, 1/1/3, 1/1/4, 1/1/5, 1/1/6, 1/1/7, 1/1/8, 1/1/9, ...

SOLUTIONS POSSIBLES:
  1. Reduire le nombre de connexions par switch
  2. Restructurer la topologie (ajouter des switches intermediaires)
  3. Utiliser des LAG/LACP pour agreger plusieurs liens
  4. Certains ports peuvent ne pas etre critiques (a supprimer)

============================================================

AVERTISSEMENT: La topologie generee peut ne pas fonctionner correctement
sur EVE-NG en raison de depassements de limites de ports.

Voulez-vous continuer la generation malgre tout ? (o/n): _
```

Le script demande confirmation avant de continuer.

## Injection des configs en base64

### Avec dossier de configs

```bash
python3 python/phy2vir/LLDPToUNL.py lldp/ topology.unl configs_clean/
```

Le script:
1. Cherche `SWITCH_NAME.conf` dans `configs_clean/`
2. Lit le contenu
3. Encode en base64
4. Embarque dans le fichier UNL

### Sans dossier de configs

```bash
python3 python/phy2vir/LLDPToUNL.py lldp/ topology.unl
```

Le fichier UNL est genere sans configs embarquees.
Les configs devront etre copiees manuellement dans EVE-NG.

### Correspondance des noms

Pour que l'injection fonctionne:
- Fichier LLDP: `lldp-SWB-CHE-LAB-1.conf` → Nom du switch: `SWB-CHE-LAB-1`
- Fichier config: `SWB-CHE-LAB-1.conf`

Le script normalise la casse (SWB-CHE-LAB-1 = swb-che-lab-1).

## Gestion des erreurs

### Aucun fichier LLDP trouve

```
Aucun fichier LLDP trouve.
```

**Solution**: Verifier que les fichiers:
- Sont dans le bon dossier
- Commencent par `lldp-`
- Ont l'extension `.conf`

### Config non trouvee

```
  Aucune config trouvee pour SWB-CHE-LAB-1
```

**Solution**: Verifier que le fichier `SWB-CHE-LAB-1.conf` existe dans le dossier de configs.

### Format LLDP invalide

Le script ignore les blocs LLDP invalides et continue avec les autres.

## Comportements speciaux

### Normalisation des noms

Les noms de switches sont normalises (casse ignoree):
- `SWB-CHE-LAB-1` = `swb-che-lab-1` = `SwB-ChE-LaB-1`

### Deduplications des connexions

Les connexions bidirectionnelles sont dedupliquees:
- `A:1 → B:2` + `B:2 → A:1` = 1 seule connexion

### Connexions ignorees

Le script ignore:
- Connexions management (`port mgmt`)
- Equipements non-Aruba (ex: `6300`, `GS1350`)

### Positionnement des nodes

Les nodes sont positionnes automatiquement en grille:
- 4 nodes par ligne
- Espacement: 200x200 pixels

## Structure du fichier UNL genere

```xml
<lab name="LLDP-Topology" version="1">
  <topology>
    <nodes>
      <node id="1" name="SWB-CHE-LAB-1" type="qemu" template="arubacx" ...>
        <interface id="8" name="1/1/8" type="ethernet" network_id="1" .../>
        <interface id="9" name="1/1/9" type="ethernet" network_id="2" .../>
      </node>
      ...
    </nodes>
    <networks>
      <network id="1" type="bridge" name="Net-SWB-CHE-LAB-1-1/1/8" .../>
      ...
    </networks>
  </topology>
  <objects>
    <configs>
      <config id="1">IVZlcnNpb24gQU9TLUNYIEZMLjEwLjE1LjEwMTAKYXV0by1jb25maXJtCmNvbmZpZ3Vy...</config>
      ...
    </configs>
  </objects>
</lab>
```

## Configuration des nodes

### Parametres par defaut

```
Type: qemu
Template: arubacx
Image: arubacx-10.15_1030
CPU: 2
RAM: 4096 MB
Ethernet: 10 ports
Console: telnet
```

Ces parametres sont optimises pour les switches virtuels Aruba AOS-CX sur EVE-NG.

## Limitations

- Seuls les fichiers LLDP format Aruba AOS-CX supportes
- Maximum 9 ports reseau par switch virtuel
- Les positions des nodes sont auto-generees (pas personnalisables)
- Les connexions management sont ignorees
- Les equipements non-Aruba sont ignores

## Integration

Le script peut etre appele:
- Directement depuis la ligne de commande
- Via P2V_Complete.py (automatique)
- Depuis d'autres scripts Python

Exemple d'integration:
```bash
#!/bin/bash
# Script de conversion batch
for lab in lab1 lab2 lab3; do
    python3 python/phy2vir/LLDPToUNL.py \
        "data/$lab/lldp/" \
        "output/$lab.unl" \
        "data/$lab/configs_clean/"
done
```

## Notes importantes

- Le script necessite Python 3.6+
- Aucune dependance externe (bibliotheque standard uniquement)
- Le fichier UNL genere est compatible EVE-NG Community et Pro
- Les configs base64 sont utilisables immediatement apres import
