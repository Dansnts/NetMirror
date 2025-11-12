# Documentation

## Eve-NG
### API
#### Overview

This tool provides a command-line interface (CLI) for interacting with an EVE-NG server via its REST API. It allows you to:

* Authenticate and manage sessions.
* List available labs.
* View lab and node information.
* Start and stop nodes.
* Export lab configurations to YAML.
* (Optional) Import configurations from YAML.

The tool consists of two main files:

* `eve_ng_api.py` → Contains the `EveNgAPI` class.
* `script.py` → CLI menu using the class above.

---

#### Configuration

Edit the top of `script.py` to set your environment:

```python
BASE_URL = "https://your-eveng-server"
USERNAME = "your-username"
PASSWORD = "your-password"
```

You can disable SSL verification if using self-signed certificates:

```python
eve = EveNgAPI(BASE_URL, USERNAME, PASSWORD, verify_ssl=False)
```

---

#### Running the Script

Run the main script from the terminal:

```bash
python script.py
```

After successful login, you'll see an interactive menu:

```
=== EVE-NG MENU ===
1. Show lab info
2. List nodes in lab
3. Show node details
4. Start node
5. Stop node
6. Export lab to YAML
7. Import from YAML
0. Exit
```

---

#### Listing Labs and Exporting Configuration

When choosing option `6`, the script:

1. Calls `/api/folders/` to list available labs.
2. Displays each `.unl` file as a selectable lab.
3. Prompts you for a YAML filename (default: `config.yaml`).
4. Exports the lab's structure and node info into YAML.

Example output:

```
[+] Fetching labs from EVE-NG...

=== AVAILABLE LABS ===
1. Arista DC  (Arista DC.unl)
2. test  (test.unl)

Select lab number: 1
Enter file name (default: config.yaml): arista.yaml
[+] Configuration exported to arista.yaml
```

---

#### Editing / Extending the Tool

You can extend functionality by editing `EveNgAPI`:

* Add new API calls (e.g., link management, capture files).
* Integrate `get_node_ips()` to attempt retrieving node IPs.
* Automate lab startup/shutdown sequences.

For example, to fetch node IPs (if supported):

```python
ips = eve.get_node_ips(lab_path, node_id)
print(ips)
```

---

#### Troubleshooting

* **HTTPS warnings:** Suppress them by adding:

  ```python
  import urllib3
  urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
  ```
* **404 errors:** Usually mean the endpoint isn't supported on your EVE-NG version.
* **Empty lab list:** Ensure your user owns labs in `/opt/unetlab/labs/`.

---

#### Summary

This Python client simplifies daily operations on an EVE-NG server by exposing its REST API through a friendly CLI. You can easily extend it to fit lab automation, reporting, or configuration management workflows.


## Convertisseur Ansible vers Raw Aruba (AnsibleToRawAruba.py)

### Description

Le script `python/AnsibleToRawAruba.py` permet de convertir les fichiers de configuration Aruba obtenus via Ansible en configuration "raw" directement pastable sur les switches Aruba AOS-CX.

### Problèmes résolus

**Nettoyage des métadonnées Ansible**
- Suppression des lignes `response: Current configuration:` et séparateurs `-----`
- Retrait des lignes `!Version AOS-CX` et `!export-password` du corps de la configuration

**Suppression des mots de passe admin**
- Retire automatiquement les lignes du type :
  ```
  user admin group administrators password ciphertext <hash>
  ```

**Suppression de active-gateway l3-src-mac**
- Retire les lignes `active-gateway l3-src-mac` qui peuvent poser problème

**Filtrage des VXLANs (limite 32)**
- Gestion via fichier YAML `vxlan_config.yaml`
- Permet de filtrer par **VNI** (VXLAN Network Identifier) OU par **numéro de VLAN**
- Maximum 32 VXLANs (limitation matérielle Aruba)
- Message d'avertissement si aucun filtre n'est spécifié
- Les VLANs simples (sans VXLAN) sont toujours conservés

### Fonctionnement

Le script effectue les opérations suivantes :

1. **Chargement de la configuration VXLAN** depuis `vxlan_config.yaml`
2. **Extraction de la version AOS-CX** du fichier source
3. **Nettoyage du contenu** :
   - Suppression des métadonnées Ansible
   - Suppression des mots de passe admin chiffrés
   - Suppression des lignes `active-gateway l3-src-mac`
   - Filtrage des VXLANs selon la configuration YAML
4. **Reformatage** avec le format standard :
   ```
   !Version AOS-CX <version>
   auto-confirm
   configure terminal

   <configuration>
   ```

### Configuration VXLAN (vxlan_config.yaml)

Créez ou éditez le fichier `python/vxlan_config.yaml` :

```yaml
# Configuration des VXLANs à conserver
# Maximum: 32 VXLANs par switch (limitation matérielle Aruba)
#
# Vous pouvez filtrer par VNI (VXLAN Network Identifier) OU par numéro de VLAN
# Un VLAN est conservé si son VNI OU son numéro de VLAN est dans une des listes

# Liste des VNI à conserver (identifiants VXLAN)
vxlans_to_keep:
  - 5010
  - 5020
  - 5030
  - 6000
  - 6010
  # Ajoutez vos VNI ici

# Liste des numéros de VLANs à conserver (ex: vlan 100 -> mettre 100)
vlans_to_keep:
  - 100
  - 200
  - 300
  # Ajoutez vos numéros de VLAN ici
```

**Important :**
- Si **toutes** les listes sont vides ou que le fichier n'existe pas, le script demandera confirmation avant de continuer sans filtrage
- Un VLAN avec VXLAN est conservé si **son VNI OU son numéro de VLAN** apparaît dans les listes
- Les VLANs simples (sans VXLAN) sont **toujours** conservés

### Utilisation

#### Mode interactif
```bash
python python/AnsibleToRawAruba.py
```
Le script vous demandera :
- Le chemin du fichier ou dossier à traiter
- Si vous voulez spécifier un dossier de sortie (par défaut : `./output`)
- Si vous voulez utiliser un fichier YAML personnalisé
- Une confirmation avant traitement

#### Mode ligne de commande
```bash
# Traiter un fichier unique
python python/AnsibleToRawAruba.py "chemin/vers/fichier.conf"

# Traiter un dossier complet (récursif)
python python/AnsibleToRawAruba.py "../references/TestConfig"

# Spécifier un dossier de sortie personnalisé
python python/AnsibleToRawAruba.py "chemin/source" "chemin/sortie"

# Spécifier un fichier YAML personnalisé
python python/AnsibleToRawAruba.py "chemin/source" "chemin/sortie" "custom_vxlan.yaml"
```

### Fonctionnalités

- **Chemins relatifs et absolus** : `../references/model`, `/home/user/configs`, etc.
- **Espaces dans les noms** : Gestion automatique des dossiers/fichiers avec espaces
- **Traitement récursif** : Traite tous les fichiers `.txt` et `.conf` d'un dossier et ses sous-dossiers
- **Préservation de la structure** : La hiérarchie des dossiers est maintenue dans `output/`
- **Dossier de sortie flexible** : Par défaut dans le répertoire courant, personnalisable
- **Filtrage VXLAN intelligent** : Configuration via YAML avec double filtrage (VNI ou numéro de VLAN)
- **Sécurité** : Suppression automatique des mots de passe admin
- **Conservation des VLANs simples** : Les VLANs sans VXLAN sont toujours conservés

### Exemples

**Entrée (fichier Ansible)** :
```
response: Current configuration:
!Version AOS-CX FL.10.15.1010
!export-password: default

hostname SWE-CHE-LAB-1
user admin group administrators password ciphertext AQBapQdtnXAxv...
vlan 100
    vxlan vni 5010
vlan 200
    vxlan vni 5020
interface vlan 100
    active-gateway l3-src-mac
...
---------------------------------------------
```

**Sortie (fichier raw avec filtrage)** :

Exemple 1 - Filtrage par VNI (vxlan_config.yaml contient vni 5010) :
```
!Version AOS-CX FL.10.15.1010
auto-confirm
configure terminal

hostname SWE-CHE-LAB-1
vlan 100
    vxlan vni 5010
interface vlan 100
...
```

Exemple 2 - Filtrage par numéro de VLAN (vxlan_config.yaml contient vlan 100) :
```
!Version AOS-CX FL.10.15.1010
auto-confirm
configure terminal

hostname SWE-CHE-LAB-1
vlan 100
    vxlan vni 5010
interface vlan 100
...
```

**Note :** Dans les deux cas, le VLAN 100 est conservé car il correspond soit au VNI, soit au numéro de VLAN spécifié.

### Structure du code

Le script est organisé en fonctions modulaires :

- `charger_config_vxlan()` : Charge et valide la configuration YAML (VNI et VLANs)
- `extraire_version()` : Extrait la version AOS-CX
- `extraire_config()` : Isole le bloc de configuration utile
- `supprimer_mot_de_passe_admin()` : Retire les mots de passe admin
- `supprimer_active_gateway_l3()` : Retire les lignes active-gateway l3-src-mac
- `filtrer_vxlans()` : Filtre les VXLANs selon la configuration (par VNI OU par numéro de VLAN)
- `modifier_contenu()` : Applique toutes les transformations
- `modifier_fichier()` : Gère la lecture/écriture de fichiers
- `lister_fichiers()` : Liste les fichiers à traiter (récursif)
- `traiter_chemin()` : Orchestre le processus complet

### Notes

- Les fichiers originaux ne sont jamais modifiés
- Les fichiers de sortie sont créés dans le dossier `output/` (ou personnalisé)
- Le script demande confirmation avant traitement
- Seuls les fichiers `.txt` et `.conf` sont traités
- Si le fichier `vxlan_config.yaml` n'existe pas ou est vide, un avertissement s'affiche
- **Filtrage flexible** : Vous pouvez filtrer par VNI, par numéro de VLAN, ou les deux combinés
- Les VLANs simples (sans configuration VXLAN) sont automatiquement conservés

### Dépendances

```bash
pip install pyyaml
```

