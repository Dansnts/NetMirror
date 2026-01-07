# SDN P2V EVE-NG - Documentation Complete

Documentation technique complete pour le toolkit de migration Physical to Virtual.

---

## Table des matieres

1. [Vue d'ensemble](#vue-densemble)
2. [P2V_Complete.py - Orchestration](#p2v_completepy---orchestration)
3. [ArubaConfigCleaner.py - Nettoyage](#arubaconfigcleanerpy---nettoyage)
4. [LLDPToUNL.py - Generation topologie](#lldptounlpy---generation-topologie)
5. [Configuration VXLAN](#configuration-vxlan)
6. [Troubleshooting](#troubleshooting)
7. [Best Practices](#best-practices)

---

## Vue d'ensemble

### Convention de nommage

**CRITIQUE:** Les fichiers doivent suivre ces conventions:

```
Config physique brute:  SWB-CHE-LAB-1.conf
Fichier LLDP:           lldp-SWB-CHE-LAB-1.conf
```

Le nom de base (ex: `SWB-CHE-LAB-1`) doit etre identique.

### Workflow complet

```
[Infrastructure Physique]
         |
         v
[Collecte des donnees]
  show running-config -> SWB-CHE-LAB-1.conf
  show lldp neighbor-info detail -> lldp-SWB-CHE-LAB-1.conf
         |
         v
[ArubaConfigCleaner.py]
  - Nettoie configs physiques brutes
  - Supprime commandes non supportees
  - Remappe ports (47->8, 48->9, 49->7)
  - Filtre VXLANs (max 32)
         |
         v
[LLDPToUNL.py]
  - Parse fichiers LLDP
  - Construit topologie
  - Genere fichier UNL
  - Injecte configs en base64
         |
         v
[Fichier UNL final]
  - Import dans EVE-NG
  - Topologie + configs precharges
```

### Limitations critiques

| Resource | Limite | Type |
|----------|--------|------|
| Ports management | 1 | Hardware |
| Ports reseau | 9 (1/1/1 a 1/1/9) | Hardware |
| VXLANs | 32 maximum | Hardware |

Ces limitations sont **NON CONTOURNABLES**.

---

## P2V_Complete.py - Orchestration

### Description

Script principal qui orchestre le workflow P2V complet automatiquement.

**Etapes automatisees:**
1. Validation structure dossiers
2. Nettoyage configs (ArubaConfigCleaner.py)
3. Generation topologie (LLDPToUNL.py)
4. Injection configs base64
5. Production fichier UNL final

### Usage

```bash
python3 python/phy2vir/P2V_Complete.py <dossier_input> [fichier_output.unl]
```

**Parametres:**
- `<dossier_input>`: Dossier contenant `configs/` et `lldp/` (REQUIS)
- `[fichier_output.unl]`: Nom fichier UNL de sortie (optionnel, defaut: `lab-ready.unl`)

### Structure requise du dossier input

```
data/mon-lab/                    # <dossier_input>
|-- configs/                     # Configs physiques brutes
|   |-- SWB-CHE-LAB-1.conf
|   |-- SWB-CHE-LAB-2.conf
|   `-- SWC-CHE-LAB-1.conf
`-- lldp/                        # Fichiers LLDP correspondants
    |-- lldp-SWB-CHE-LAB-1.conf
    |-- lldp-SWB-CHE-LAB-2.conf
    `-- lldp-SWC-CHE-LAB-1.conf
```

### Exemples

**Exemple basique:**
```bash
python3 python/phy2vir/P2V_Complete.py data/lab1
# Genere: lab-ready.unl
```

**Exemple personnalise:**
```bash
python3 python/phy2vir/P2V_Complete.py data/lab1 mon-lab.unl
# Genere: mon-lab.unl
```

**Workflow complet:**
```bash
# 1. Preparer donnees
mkdir -p data/lab1/{configs,lldp}
cp /chemin/configs/*.conf data/lab1/configs/
cp /chemin/lldp/lldp-*.conf data/lab1/lldp/

# 2. Conversion P2V
python3 python/phy2vir/P2V_Complete.py data/lab1 lab1.unl

# 3. Importer dans EVE-NG
# lab1.unl contient topologie + configs embarquees
```

### Sortie du script

**Validation:**
```
============================================================
Validation du dossier input
============================================================

[OK] 7 fichier(s) de config trouve(s)
[OK] 7 fichier(s) LLDP trouve(s)
[OK] Structure du dossier valide
```

**Etape 1 - Nettoyage:**
```
============================================================
ETAPE 1/3: Nettoyage des configurations
============================================================

Modification du fichier : data/lab1/configs/SWB-CHE-LAB-1.conf
Fichier sauvegarde dans : /tmp/p2v_xxx/converted_configs/SWB-CHE-LAB-1.conf
...
[OK] Configs nettoyees
```

**Etape 2 - Generation UNL:**
```
============================================================
ETAPE 2/3: Generation du fichier UNL
============================================================

[OK] 7 fichier(s) LLDP trouve(s)
[OK] Fichier UNL genere: lab1.unl
```

**Resultat final:**
```
============================================================
CONVERSION P2V TERMINEE AVEC SUCCES
============================================================

Fichier UNL pret a importer: /chemin/vers/lab1.unl

Import dans EVE-NG:
  1. Ouvrir EVE-NG
  2. Import -> Browse -> Selectionner fichier .unl
  3. Demarrer switches
  4. Configs deja chargees
============================================================
```

### Gestion des erreurs

**Structure invalide:**
```
ERREURS DE VALIDATION:
  - Dossier configs/ manquant
  - Dossier lldp/ manquant

Validation echouee
```
Solution: Verifier structure et chemins.

**Nettoyage echoue:**
```
ERREUR: Erreur lors du nettoyage des configs
```
Solution: Verifier validite fichiers configs.

**Generation UNL echouee:**
```
ERREUR: Erreur lors de la generation du fichier UNL
```
Solution: Verifier format fichiers LLDP.

### Integration

**Script shell:**
```bash
#!/bin/bash
for lab in lab1 lab2 lab3; do
    python3 python/phy2vir/P2V_Complete.py "data/$lab" "output/$lab.unl"
done
```

**Pipeline CI/CD:**
```yaml
- name: Convert P2V
  run: python3 python/phy2vir/P2V_Complete.py data/$LAB_NAME output/$LAB_NAME.unl
```

---

## ArubaConfigCleaner.py - Nettoyage

### Description

Nettoie les configurations physiques brutes Aruba AOS-CX pour environnement virtuel EVE-NG.

### Transformations appliquees

1. **Extraction config** depuis format Ansible
2. **Suppression passwords** admin chiffres
3. **Suppression blocs VSF** (non supporte en virtuel)
4. **Suppression commandes non supportees:**
   - `client track ip`
   - `ip source-interface ubt`
   - `replication-mode`
   - `ip dhcp` / `no ipv6 dhcp` (standalone)
   - `active-gateway l3-src-mac`
5. **Remapping ports** physiques vers virtuels
6. **Filtrage VXLAN** (limite 32)

### Usage

**Mode interactif:**
```bash
python3 python/phy2vir/ArubaConfigCleaner.py
```

**Mode ligne de commande:**
```bash
python3 python/phy2vir/ArubaConfigCleaner.py <input> [output_dir] [vxlan_config.yaml]
```

**Parametres:**
- `<input>`: Fichier ou dossier configs brutes (REQUIS)
- `[output_dir]`: Dossier sortie (optionnel, defaut: `./output`)
- `[vxlan_config.yaml]`: Config VXLAN (optionnel)

### Exemples

**Dossier complet:**
```bash
python3 python/phy2vir/ArubaConfigCleaner.py configs_brutes/ configs_clean/
```

**Fichier unique:**
```bash
python3 python/phy2vir/ArubaConfigCleaner.py configs_brutes/SWB-CHE-LAB-1.conf
# Sortie: output/SWB-CHE-LAB-1.conf
```

**Avec filtrage VXLAN:**
```bash
python3 python/phy2vir/ArubaConfigCleaner.py configs_brutes/ configs_clean/ custom_vxlan.yaml
```

### Format entree/sortie

**Entree (config brute Ansible):**
```
command: show running-config
response: Current configuration:
!Version AOS-CX FL.10.15.1010
!export-password: default
hostname SWB-CHE-LAB-1
...
```

**Sortie (config propre):**
```
!Version AOS-CX FL.10.15.1010
auto-confirm
configure terminal

hostname SWB-CHE-LAB-1
...
```

### Remapping des ports

**Mapping automatique:**

| Port physique | Port virtuel | Usage |
|--------------|--------------|-------|
| 1/1/47 | 1/1/8 | Uplink Spine 1 |
| 1/1/48 | 1/1/9 | Uplink Spine 2 |
| 1/1/49 | 1/1/7 | Uplink externe |
| 1/1/1-6 | Inchanges | Downlinks/Access |

**Convention:**
- Ports 1-6: Downlinks et access
- Ports 7-9: Uplinks (spines, externe)

### Commandes supprimees

**VSF (Virtual Switching Framework):**
```
vsf member 1
    type jl659a
```
Non applicable en virtuel.

**Client track IP:**
```
client track ip vlan 100
```
Non supporte sur switches virtuels.

**UBT:**
```
ip source-interface ubt vlan 10
```
Non supporte sur switches virtuels.

**Replication mode:**
```
replication-mode ingress
```
Non supporte sur switches virtuels.

**Active gateway L3:**
```
active-gateway l3-src-mac
```
Cause problemes lors import.

### Gestion des erreurs

**Fichier YAML invalide:**
```
Erreur lors de la lecture du fichier YAML: <details>
```
Solution: Verifier syntaxe YAML.

**Aucun fichier trouve:**
```
Le chemin fourni n'existe pas
Aucun fichier a traiter trouve
```
Solution: Verifier chemin.

**Beaucoup de VXLANs:**
```
AVERTISSEMENT: Beaucoup de filtres configures (45 entrees)
Note: La limite s'applique aux VXLANs resultants
```
Solution: Verifier nombre VXLANs final < 32.

---

## LLDPToUNL.py - Generation topologie

### Description

Genere fichier UNL (topologie EVE-NG) depuis fichiers LLDP des switches Aruba AOS-CX.

### Fonctionnalites

1. Parse fichiers LLDP Aruba AOS-CX
2. Decouvre topologie automatiquement
3. Genere fichier UNL avec nodes et liens
4. Injection optionnelle configs base64
5. Remapping automatique ports
6. Validation limite 9 ports
7. Rapport detaille

### Usage

```bash
python3 python/phy2vir/LLDPToUNL.py <dossier_lldp> [fichier_sortie.unl] [dossier_configs]
```

**Parametres:**
- `<dossier_lldp>`: Dossier fichiers LLDP (REQUIS)
- `[fichier_sortie.unl]`: Fichier UNL generer (optionnel, defaut: `output_topology.unl`)
- `[dossier_configs]`: Dossier configs nettoyees pour injection base64 (optionnel)

### Exemples

**Topologie seule:**
```bash
python3 python/phy2vir/LLDPToUNL.py lldp/ topology.unl
```

**Topologie + configs:**
```bash
python3 python/phy2vir/LLDPToUNL.py lldp/ topology.unl configs_clean/
```

**Workflow complet:**
```bash
# 1. Nettoyer configs
python3 python/phy2vir/ArubaConfigCleaner.py configs_brutes/ configs_clean/

# 2. Generer UNL avec configs
python3 python/phy2vir/LLDPToUNL.py lldp/ lab.unl configs_clean/
```

### Format fichiers LLDP

**Nom fichier:**
```
lldp-<NOM_SWITCH>.conf
```

**Contenu attendu:**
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
```

### Sortie du script

**Decouverte topologie:**
```
============================================================
=== Generateur UNL depuis LLDP ===
============================================================

Recherche fichiers LLDP dans : lldp/

[OK] 7 fichier(s) LLDP trouve(s):
  - lldp-SWB-CHE-LAB-1.conf
  - lldp-SWB-CHE-LAB-2.conf
  ...

============================================================
Analyse des fichiers LLDP...
============================================================

Parsing: lldp-SWB-CHE-LAB-1.conf
  Connexion: SWB-CHE-LAB-1:1/1/8 <-> Spine-1:1/1/1 (local: 1/1/47->1/1/8)
  ...

[OK] Topologie decouverte:
  - Switches   : 7
  - Connexions : 14
```

**Rapport remapping:**
```
============================================================
Remapping des ports effectue (Physical -> Virtual)
============================================================

SWB-CHE-LAB-1:
   1/1/47 -> 1/1/8
   1/1/48 -> 1/1/9

SWB-CHE-LAB-2:
   1/1/47 -> 1/1/8
   1/1/48 -> 1/1/9
...
============================================================
```

**Validation limites:**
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

**Chargement configs:**
```
============================================================
Generation du fichier UNL...
============================================================

Creation des nodes...
Chargement des configs depuis: configs_clean/

  [OK] Config trouvee: SWB-CHE-LAB-1.conf
  Node 1: SWB-CHE-LAB-1 @ (100, 100) [config: 1]
  ...
```

**Resultat:**
```
============================================================
[OK] Fichier UNL genere avec succes
Fichier : lab.unl
Nodes   : 7
Links   : 14
============================================================
```

### Validation limites

**Depassement detecte:**
```
============================================================
AVERTISSEMENT: Limites depassees
============================================================

Les switches suivants depassent la limite de 9 ports:

  Spine-1: 12 ports utilises
     Ports: 1/1/1, 1/1/2, 1/1/3, 1/1/4, 1/1/5, 1/1/6, 1/1/7, 1/1/8, 1/1/9, ...

SOLUTIONS POSSIBLES:
  1. Reduire nombre connexions par switch
  2. Restructurer topologie (ajouter switches intermediaires)
  3. Utiliser LAG/LACP pour agreger liens
  4. Certains ports peuvent ne pas etre critiques

============================================================

AVERTISSEMENT: La topologie generee peut ne pas fonctionner
sur EVE-NG en raison de depassements limites ports.

Voulez-vous continuer la generation malgre tout ? (o/n): _
```

### Injection configs base64

**Avec dossier configs:**
```bash
python3 python/phy2vir/LLDPToUNL.py lldp/ topology.unl configs_clean/
```

Le script:
1. Cherche `SWITCH_NAME.conf` dans `configs_clean/`
2. Lit contenu
3. Encode en base64
4. Embarque dans fichier UNL

**Sans dossier configs:**
```bash
python3 python/phy2vir/LLDPToUNL.py lldp/ topology.unl
```

Fichier UNL genere sans configs embarquees.
Configs a copier manuellement dans EVE-NG.

**Correspondance noms:**
- Fichier LLDP: `lldp-SWB-CHE-LAB-1.conf` -> Nom switch: `SWB-CHE-LAB-1`
- Fichier config: `SWB-CHE-LAB-1.conf`

Script normalise casse (SWB-CHE-LAB-1 = swb-che-lab-1).

### Comportements speciaux

**Normalisation noms:**
- `SWB-CHE-LAB-1` = `swb-che-lab-1` = `SwB-ChE-LaB-1`

**Deduplication connexions:**
- `A:1 -> B:2` + `B:2 -> A:1` = 1 seule connexion

**Connexions ignorees:**
- Connexions management (`port mgmt`)
- Equipements non-Aruba (ex: `6300`, `GS1350`)

**Positionnement nodes:**
- 4 nodes par ligne
- Espacement: 200x200 pixels

### Configuration nodes par defaut

```
Type: qemu
Template: arubacx
Image: arubacx-10.15_1030
CPU: 2
RAM: 4096 MB
Ethernet: 10 ports
Console: telnet
```

Parametres optimises pour switches virtuels Aruba AOS-CX sur EVE-NG.

---

## Configuration VXLAN

### Fichier vxlan_config.yaml

Fichier YAML pour limiter VXLANs (max 32 en virtuel):

```yaml
# Liste VNI a conserver
vxlans_to_keep:
  - 100
  - 200
  - 300

# Liste VLANs a conserver
vlans_to_keep:
  - 10
  - 20
  - 30
```

### Comportement

- **Sans fichier YAML**: Tous VXLANs conserves (RISQUE depasser 32)
- **Avec fichier YAML**: Seuls VXLANs/VLANs specifies conserves
- **Fichier vide/invalide**: Avertissement + tous VXLANs conserves

### Emplacement

Par defaut, script cherche `vxlan_config.yaml` dans:
- Meme dossier que ArubaConfigCleaner.py
- Ou chemin specifie en argument

### Usage

```bash
# Avec fichier par defaut
python3 python/phy2vir/ArubaConfigCleaner.py configs/ output/

# Avec fichier personnalise
python3 python/phy2vir/ArubaConfigCleaner.py configs/ output/ custom_vxlan.yaml
```

---

## Troubleshooting

### Problemes courants

**"Aucun fichier LLDP trouve"**

Causes:
- Fichiers ne commencent pas par `lldp-`
- Extension incorrecte (doit etre `.conf`)
- Fichiers dans mauvais dossier

Solutions:
- Verifier noms fichiers: `lldp-SWITCH.conf`
- Verifier extension `.conf`
- Verifier chemin dossier

**"Config non trouvee pour switch X"**

Causes:
- Mismatch noms entre LLDP et config
- Fichier config manquant

Solutions:
- Verifier correspondance: `lldp-SWITCH.conf` <-> `SWITCH.conf`
- Verifier presence fichier config
- Verifier casse (script normalise mais verifier)

**"Port limit exceeded"**

Causes:
- Switch utilise plus de 9 ports reseau

Solutions:
- Restructurer topologie (ajouter couche agregation)
- Utiliser LAG/LACP pour agreger liens
- Supprimer connexions non critiques
- Deployer topologie en cascade

**"VXLAN limit exceeded"**

Causes:
- Plus de 32 VXLANs dans config

Solutions:
- Creer `vxlan_config.yaml` pour filtrer
- Conserver seulement VXLANs necessaires pour lab
- Prioriser VNIs/VLANs critiques

**"Structure invalide"**

Causes:
- Dossiers `configs/` ou `lldp/` manquants
- Chemin incorrect

Solutions:
- Verifier structure: `data/lab/{configs,lldp}`
- Verifier chemins absolus/relatifs
- Utiliser guillemets si espaces dans chemins

**"Erreur lecture fichier YAML"**

Causes:
- Syntaxe YAML incorrecte
- Fichier corrompu

Solutions:
- Verifier syntaxe YAML (indentation, tirets)
- Valider avec parser YAML en ligne
- Recreer fichier depuis template

---

## Best Practices

### Conception topologie

1. **Planifier pour 9 ports**
   - Concevoir topologie avec limitation ports des le depart
   - Compter ports necessaires avant migration

2. **Utiliser LAG/LACP**
   - Agreger liens multiples ou possible
   - Reduit nombre ports utilises

3. **Topologie hierarchique**
   - Utiliser architecture Spine-Leaf adaptee
   - Ajouter couches agregation si necessaire

### Gestion configs

4. **Filtrer VXLANs**
   - Conserver seulement VXLANs necessaires
   - Utiliser `vxlan_config.yaml` systematiquement

5. **Nommage strict**
   - Suivre convention: `SWITCH.conf` <-> `lldp-SWITCH.conf`
   - Utiliser noms consistants et descriptifs

6. **Version control**
   - Tracker configs dans git
   - Historique modifications
   - Rollback possible

### Workflow

7. **Tester imports**
   - Valider fichiers UNL dans instance EVE-NG test
   - Verifier topologie avant production

8. **Validation etape par etape**
   - Verifier chaque etape workflow
   - Ne pas ignorer avertissements

9. **Documentation**
   - Documenter topologie physique
   - Documenter adaptations faites
   - Maintenir mapping ports a jour

### Performance

10. **Optimiser traitement**
    - Traitement lineaire: ~1s par switch
    - Batches pour labs multiples

11. **Gestion memoire**
    - Utilisation minimale (< 100MB pour 10-20 switches)
    - Pas de contraintes memoire normales

### Securite

12. **Sanitizer configs**
    - Supprimer passwords sensibles
    - Nettoyer infos confidentielles
    - Utiliser configs generiques pour demos

---

## Support et contribution

### Support

Pour problemes, questions, suggestions:
- Creer issue dans repository
- Inclure messages erreur pertinents
- Fournir configs exemple (sanitisees)

### Contribution

Contributions bienvenues:
1. Fork repository
2. Creer branch feature
3. Faire modifications avec messages commits clairs
4. Tester completement
5. Soumettre pull request

---

**Version:** 1.0
**Derniere mise a jour:** 2024-12
**Python:** 3.6+
**Plateforme:** Linux/Unix (teste sur systemes Debian)
