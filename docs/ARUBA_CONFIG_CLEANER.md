# ArubaConfigCleaner.py - Nettoyage de configs physiques

Nettoie les configurations physiques brutes Aruba AOS-CX pour environnement virtuel EVE-NG.

## Description

ArubaConfigCleaner transforme les configs physiques brutes (non traitees) en configs propres et exploitables pour les switches virtuels EVE-NG.

### Transformations appliquees

1. **Extraction de la config** depuis le format Ansible/brut
2. **Suppression des passwords** admin chiffres
3. **Suppression des blocs VSF** (Virtual Switching Framework - non supporte en virtuel)
4. **Suppression des commandes non supportees**:
   - `client track ip`
   - `ip source-interface ubt`
   - `replication-mode`
   - `ip dhcp` / `no ipv6 dhcp` (standalone)
   - `active-gateway l3-src-mac`
5. **Remapping des ports** physiques vers ports virtuels:
   - `1/1/47` → `1/1/8` (uplink vers Spine 1)
   - `1/1/48` → `1/1/9` (uplink vers Spine 2)
   - `1/1/49` → `1/1/7` (uplink externe)
6. **Filtrage VXLAN** (limite de 32 VXLANs en virtuel)

## Usage

### Mode interactif

```bash
python3 python/phy2vir/ArubaConfigCleaner.py
```

Le script demande:
1. Chemin du fichier ou dossier a traiter
2. Dossier de sortie (defaut: `./output`)
3. Fichier YAML personnalise pour VXLAN (optionnel)

### Mode ligne de commande

```bash
python3 python/phy2vir/ArubaConfigCleaner.py <input> [output_dir] [vxlan_config.yaml]
```

#### Parametres

- `<input>` : Fichier unique ou dossier de configs brutes (REQUIS)
- `[output_dir]` : Dossier de sortie (optionnel, defaut: `./output`)
- `[vxlan_config.yaml]` : Config VXLAN personnalisee (optionnel)

## Exemples

### Convertir un dossier complet

```bash
python3 python/phy2vir/ArubaConfigCleaner.py configs_brutes/ configs_clean/
```

### Convertir un fichier unique

```bash
python3 python/phy2vir/ArubaConfigCleaner.py configs_brutes/SWB-CHE-LAB-1.conf
# Sortie: output/SWB-CHE-LAB-1.conf
```

### Avec filtrage VXLAN personnalise

```bash
python3 python/phy2vir/ArubaConfigCleaner.py configs_brutes/ configs_clean/ ma_config_vxlan.yaml
```

## Configuration VXLAN

### Fichier vxlan_config.yaml

Creez un fichier `vxlan_config.yaml` pour limiter les VXLANs (max 32 en virtuel):

```yaml
# Liste des VNI a conserver
vxlans_to_keep:
  - 100
  - 200
  - 300

# Liste des VLANs a conserver
vlans_to_keep:
  - 10
  - 20
  - 30
```

### Comportement

- **Sans fichier YAML**: Tous les VXLANs sont conserves (RISQUE de depasser 32)
- **Avec fichier YAML**: Seuls les VXLANs/VLANs specifies sont conserves
- **Fichier vide ou invalide**: Avertissement + tous les VXLANs conserves

### Emplacement du fichier

Par defaut, le script cherche `vxlan_config.yaml` dans le meme dossier que le script.

## Sortie du script

### Validation et chargement

```
============================================================
Chargement de la configuration VXLAN...
============================================================
[OK] Configuration VXLAN chargee:
  - 3 VNI a conserver: [100, 200, 300]
  - 3 VLANs a conserver: [10, 20, 30]

Fichiers trouves :
  - configs_brutes/SWB-CHE-LAB-1.conf
  - configs_brutes/SWB-CHE-LAB-2.conf
  - configs_brutes/SWC-CHE-LAB-1.conf

============================================================

Voulez-vous vraiment modifier ces fichiers ? (o/n) : o
```

### Traitement

```
Dossier de sortie : /chemin/vers/configs_clean

Demarrage du traitement...

Modification du fichier : configs_brutes/SWB-CHE-LAB-1.conf
Fichier sauvegarde dans : configs_clean/SWB-CHE-LAB-1.conf

Modification du fichier : configs_brutes/SWB-CHE-LAB-2.conf
Fichier sauvegarde dans : configs_clean/SWB-CHE-LAB-2.conf

...

============================================================
[OK] Tous les fichiers ont ete traites avec succes
Fichiers sauvegardes dans : /chemin/vers/configs_clean
============================================================
```

## Format d'entree attendu

### Config brute Ansible

```
command: show running-config
response: Current configuration:
!Version AOS-CX FL.10.15.1010
!export-password: default
hostname SWB-CHE-LAB-1
...
---------------------
```

### Config brute simple

```
!Version AOS-CX FL.10.15.1010
hostname SWB-CHE-LAB-1
...
```

## Format de sortie

```
!Version AOS-CX FL.10.15.1010
auto-confirm
configure terminal

hostname SWB-CHE-LAB-1
...
```

La sortie est prete a etre injectee dans un switch virtuel EVE-NG.

## Remapping des ports

### Pourquoi ?

Les switches virtuels EVE-NG ont seulement 9 ports reseau (1/1/1 a 1/1/9).
Les configs physiques utilisent souvent des ports superieurs (47, 48, 49).

### Mapping applique

```
Port physique → Port virtuel
1/1/47        → 1/1/8
1/1/48        → 1/1/9
1/1/49        → 1/1/7
1/1/1-6       → Inchanges
```

### Convention

- **Ports 1/1/1 a 1/1/6**: Downlinks / Access (devices, autres switches)
- **Ports 1/1/7 a 1/1/9**: Uplinks (vers spines, reseau externe)

## Gestion des erreurs

### Fichier YAML invalide

```
Erreur lors de la lecture du fichier YAML: <details>
```

**Solution**: Verifier la syntaxe YAML du fichier de configuration.

### Aucun fichier trouve

```
Le chemin fourni n'existe pas : /chemin/invalide
Aucun fichier a traiter trouve.
```

**Solution**: Verifier le chemin du fichier ou dossier.

### Beaucoup de VXLANs

```
AVERTISSEMENT: Beaucoup de filtres configures (45 entrees)
Note: La limite de 32 s'applique aux VXLANs resultants, pas aux filtres.
```

**Solution**: Verifier que le nombre de VXLANs resultants ne depasse pas 32.

## Commandes supprimees

### VSF (Virtual Switching Framework)

```
vsf member 1
    type jl659a
```

Non applicable en environnement virtuel.

### Client track IP

```
client track ip vlan 100
```

Non supporte sur switches virtuels.

### UBT

```
ip source-interface ubt vlan 10
```

Non supporte sur switches virtuels.

### Replication mode

```
replication-mode ingress
```

Non supporte sur switches virtuels.

### Active gateway L3

```
active-gateway l3-src-mac
```

Peut causer des problemes lors de l'import.

## Limitations

- Seuls les fichiers `.txt` et `.conf` sont traites
- Maximum 32 VXLANs sur switches virtuels EVE-NG
- Seuls les ports 1/1/1 a 1/1/9 disponibles
- Fonctionnalites hardware non supportees: PoE, UBT, VSF, stacking

## Integration

Le script peut etre appele:
- Directement depuis la ligne de commande
- Via P2V_Complete.py (automatique)
- Depuis d'autres scripts Python

Exemple d'integration Python:
```python
import subprocess

subprocess.run([
    "python3", "python/phy2vir/ArubaConfigCleaner.py",
    "configs_brutes/",
    "configs_clean/",
    "vxlan_config.yaml"
], input="o\n", text=True)
```

## Notes importantes

- Les fichiers originaux ne sont JAMAIS modifies
- Les configs nettoyees sont sauvegardees dans le dossier de sortie
- La structure des sous-dossiers est preservee
- Aucune dependance externe (bibliotheque standard uniquement)
