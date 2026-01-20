# SDN P2V EVE-NG - Documentation Complete

Documentation technique pour le toolkit de migration Physical to Virtual.

---

## Table des matieres

1. [Vue d'ensemble](#vue-densemble)
2. [P2V.py - Orchestration](#p2vpy---orchestration)
3. [ArubaConfigCleaner.py - Nettoyage Aruba](#arubaconfigcleanerpy---nettoyage-aruba)
4. [AristaConfigCleaner.py - Nettoyage Arista](#aristaconfigcleanerpy---nettoyage-arista)
5. [LLDPToUNL.py - Generation topologie](#lldptounlpy---generation-topologie)
6. [Configuration VXLAN](#configuration-vxlan)
7. [Troubleshooting](#troubleshooting)

---

## Vue d'ensemble

### Scripts disponibles

| Script | Lignes | Description |
|--------|--------|-------------|
| P2V.py | 78 | Orchestration workflow complet Aruba |
| ArubaConfigCleaner.py | 166 | Nettoyage configs Aruba AOS-CX |
| AristaConfigCleaner.py | 120 | Nettoyage configs Arista EOS |
| LLDPToUNL.py | 150 | Generation fichier UNL depuis LLDP |

### Convention de nommage

**CRITIQUE:** Les fichiers doivent suivre ces conventions:

```
Config physique:  SWB-CHE-LAB-1.conf
Fichier LLDP:     lldp-SWB-CHE-LAB-1.conf
```

Le nom de base doit etre identique.

### Workflow complet

```
[Infrastructure Physique]
         |
         v
[Collecte des donnees]
  show running-config -> SWITCH.conf
  show lldp neighbor-info detail -> lldp-SWITCH.conf
         |
         v
[ArubaConfigCleaner.py / AristaConfigCleaner.py]
  - Nettoie configs physiques
  - Remappe ports (47->8, 48->9, 49->7)
  - Filtre VXLANs (max 32)
         |
         v
[LLDPToUNL.py]
  - Parse fichiers LLDP
  - Construit topologie
  - Injecte configs en base64
         |
         v
[Fichier UNL + ZIP]
  - Import dans EVE-NG
```

### Limitations critiques

| Resource | Limite |
|----------|--------|
| Ports management | 1 |
| Ports reseau | 9 (1/1/1 a 1/1/9) |
| VXLANs | 32 maximum |

Ces limitations sont **NON CONTOURNABLES**.

---

## P2V.py - Orchestration

### Description

Script principal qui orchestre le workflow P2V complet pour Aruba AOS-CX.

**Etapes automatisees:**
1. Validation structure dossiers
2. Nettoyage configs (ArubaConfigCleaner.py)
3. Generation topologie (LLDPToUNL.py)
4. Compression ZIP

### Usage

```bash
python3 python/phy2vir/P2V.py <dossier_input> [output.unl]
```

**Parametres:**
- `<dossier_input>`: Dossier contenant `configs/` et `lldp/` (REQUIS)
- `[output.unl]`: Fichier UNL de sortie (defaut: `lab-ready.unl`)

### Structure requise

```
data/mon-lab/
|-- configs/
|   |-- SWB-CHE-LAB-1.conf
|   `-- SWB-CHE-LAB-2.conf
`-- lldp/
    |-- lldp-SWB-CHE-LAB-1.conf
    `-- lldp-SWB-CHE-LAB-2.conf
```

### Exemple

```bash
python3 python/phy2vir/P2V.py python/phy2vir/data mon-lab.unl
```

**Sortie:**
- `mon-lab.unl` - Fichier topologie avec configs base64
- `mon-lab.zip` - Archive prete pour import EVE-NG

### Sortie type

```
============================================================
=== Conversion P2V Complete ===
============================================================

Input: python/phy2vir/data
Output: mon-lab.unl

============================================================
Validation du dossier input
============================================================

[OK] 7 fichier(s) configs
[OK] 6 fichier(s) lldp

[OK] Structure valide

============================================================
ETAPE 1/4: Nettoyage des configurations
============================================================

[OK] SWB-CHE-LAB-1.conf
[OK] SWB-CHE-LAB-2.conf
...

============================================================
ETAPE 2/4: Generation du fichier UNL
============================================================

[OK] 9 switches, 12 liens

============================================================
ETAPE 3/4: Compression ZIP
============================================================

[OK] ZIP: mon-lab.zip (87.73 KB)

============================================================
CONVERSION P2V TERMINEE
============================================================

Fichiers:
  - UNL: /chemin/mon-lab.unl
  - ZIP: /chemin/mon-lab.zip

Import EVE-NG: Import -> Browse -> .zip -> Demarrer
```

---

## ArubaConfigCleaner.py - Nettoyage Aruba

### Description

Nettoie les configurations Aruba AOS-CX pour environnement virtuel EVE-NG.

### Transformations

1. **Extraction config** depuis format Ansible
2. **Suppression blocs VSF**
3. **Suppression commandes non supportees:**
   - `client track ip`
   - `ip source-interface ubt`
   - `replication-mode`
   - `active-gateway l3-src-mac`
   - `ip dhcp` / `no ipv6 dhcp`
4. **Remapping ports**
5. **Filtrage VXLAN**

### Usage

```bash
python3 python/phy2vir/ArubaConfigCleaner.py <input> [output_dir] [vxlan_config.yaml]
```

### Remapping des ports

| Port physique | Port virtuel | Usage |
|--------------|--------------|-------|
| 1/1/47 | 1/1/8 | Uplink Spine 1 |
| 1/1/48 | 1/1/9 | Uplink Spine 2 |
| 1/1/49 | 1/1/7 | Uplink externe |

### Exemple

```bash
# Dossier complet
python3 python/phy2vir/ArubaConfigCleaner.py configs_brutes/ configs_clean/

# Avec filtrage VXLAN
python3 python/phy2vir/ArubaConfigCleaner.py configs_brutes/ configs_clean/ vxlan_config.yaml
```

### Format sortie

```
!Version AOS-CX FL.10.15.1010
auto-confirm
configure terminal

hostname SWB-CHE-LAB-1
...
```

---

## AristaConfigCleaner.py - Nettoyage Arista

### Description

Nettoie les configurations Arista EOS pour environnement virtuel EVE-NG (vEOS).

### Transformations

1. **Extraction config** depuis format Ansible
2. **Suppression passwords** (username secret, enable secret, etc.)
3. **Suppression commandes non supportees:**
   - `service unsupported-transceiver`
   - `transceiver qsfp`
   - `no aaa root`
   - `unsupported speed action`
   - `unsupported error-correction action`
   - `passive-interface Ethernet`
4. **Suppression blocs:**
   - `aaa group server`
   - `aaa authentication/authorization`
   - `radius-server host`
   - `tacacs-server host`
   - `system l1`
5. **Injection `zerotouch disable`** (evite reset hostname)
6. **Remapping ports**
7. **Limitation interfaces** (max Ethernet8)

### Usage

```bash
python3 python/phy2vir/AristaConfigCleaner.py <input> [output_dir] [port_mapping.yaml]
```

### Remapping des ports (defaut)

| Port physique | Port virtuel |
|--------------|--------------|
| Ethernet31/1 | Ethernet7 |
| Ethernet32/1 | Ethernet8 |
| Ethernet33 | Ethernet7 |
| Ethernet34 | Ethernet8 |

### Port mapping personnalise

Creer fichier YAML:

```yaml
port_mapping:
  Ethernet31/1: Ethernet7
  Ethernet32/1: Ethernet8
  Ethernet49: Ethernet5
  Ethernet50: Ethernet6
```

### Exemple

```bash
# Dossier complet
python3 python/phy2vir/AristaConfigCleaner.py arista_configs/ output/

# Avec mapping personnalise
python3 python/phy2vir/AristaConfigCleaner.py arista_configs/ output/ arista_ports.yaml
```

### Preservation hostname

Le script preserve les lignes critiques:
- `hostname`
- `boot system`
- `banner motd`
- `banner login`

Et injecte `zerotouch disable` apres hostname pour eviter le reset de configuration au boot.

---

## LLDPToUNL.py - Generation topologie

### Description

Genere fichier UNL EVE-NG depuis fichiers LLDP Aruba AOS-CX.

### Fonctionnalites

- Parse fichiers LLDP
- Decouvre topologie automatiquement
- Remapping automatique ports
- Validation limite 9 ports
- Injection configs base64
- Deduplication connexions bidirectionnelles

### Usage

```bash
python3 python/phy2vir/LLDPToUNL.py <dossier_lldp> [output.unl] [dossier_configs]
```

### Exemple

```bash
# Topologie seule
python3 python/phy2vir/LLDPToUNL.py lldp/ topology.unl

# Topologie + configs
python3 python/phy2vir/LLDPToUNL.py lldp/ topology.unl configs_clean/
```

### Format fichiers LLDP

**Nom:** `lldp-<NOM_SWITCH>.conf`

**Contenu:**
```
Port                  : 1/1/1
Neighbor System-Name  : SWB-CHE-LAB-1
Neighbor Port-ID      : 1/1/47
--------------------
Port                  : 1/1/2
...
```

### Sortie type

```
[OK] 6 fichier(s) LLDP

[OK] 9 switches, 12 liens

Port remapping:
  SWB-CHE-LAB-1: 1/1/47 -> 1/1/8
  SWB-CHE-LAB-1: 1/1/48 -> 1/1/9
  ...

[OK] Fichier genere: topology.unl
```

### Configuration nodes

```
Type: qemu
Template: arubacx
Image: arubacx-10.15_1030
CPU: 2
RAM: 4096 MB
Ethernet: 10 ports
Console: telnet
```

### Connexions ignorees

- Port management (`mgmt`)
- Equipements non-Aruba (`6300`, `GS1350`)

---

## Configuration VXLAN

### Fichier vxlan_config.yaml

```yaml
vxlans_to_keep:
  - 100
  - 200
  - 300

vlans_to_keep:
  - 10
  - 20
  - 30
```

### Comportement

- **Sans fichier:** Tous VXLANs conserves (risque > 32)
- **Avec fichier:** Seuls VXLANs/VLANs specifies conserves

### Emplacement

Par defaut: `python/phy2vir/vxlan_config.yaml`

---

## Troubleshooting

### Problemes courants

| Probleme | Cause | Solution |
|----------|-------|----------|
| Aucun fichier LLDP | Nom incorrect | Verifier `lldp-*.conf` |
| Config non trouvee | Mismatch noms | `lldp-SWITCH.conf` <-> `SWITCH.conf` |
| Port limit exceeded | > 9 ports | Restructurer topologie ou LAG |
| VXLAN limit exceeded | > 32 VXLANs | Creer `vxlan_config.yaml` |
| Structure invalide | Dossiers manquants | Verifier `configs/` et `lldp/` |
| Hostname reset (Arista) | ZeroTouch | Script injecte `zerotouch disable` |

### Validation structure

```bash
# Verifier structure
ls -la data/mon-lab/configs/
ls -la data/mon-lab/lldp/

# Verifier nommage
ls data/mon-lab/lldp/lldp-*.conf
ls data/mon-lab/configs/*.conf
```

### Debug configs base64

```bash
# Verifier presence configs dans UNL
grep -c "<config" mon-lab.unl

# Devrait retourner nombre de switches avec configs
```

---

**Version:** 2.0
**Lignes de code:** 514
**Python:** 3.6+
