# Scripts de conversion pour EVE-NG / Aruba CX

Ce répertoire contient des scripts Python pour faciliter la migration de configurations réseau physiques vers des environnements virtualisés EVE-NG.

## ⚠️ LIMITATION CRITIQUE À CONNAÎTRE

**Les switches virtuels Aruba AOS-CX sur EVE-NG sont limités à :**
- **1 port management (mgmt)**
- **9 ports réseau (1/1/1 à 1/1/9)**

Cette limitation **HARDWARE** est **NON CONTOURNABLE** et impacte directement la conception de vos topologies virtuelles. Tout dépassement rendra le switch non fonctionnel sur EVE-NG.

📖 Voir la section [Limitations techniques CRITIQUES](#️-limitations-techniques-critiques) pour plus de détails et solutions.

---

## Installation

### 1. Dépendances Python

```bash
pip install -r requirements.txt
```

Ou individuellement :
```bash
pip install requests urllib3 paramiko scp pyyaml
```

### 2. Configuration des credentials EVE-NG (RECOMMANDÉ)

Pour ne pas avoir à spécifier les credentials à chaque fois :

```bash
# Copier le fichier exemple
cp eveng_config.example.py eveng_config.py

# Éditer avec vos credentials
nano eveng_config.py
```

**Contenu du fichier `eveng_config.py` :**
```python
EVENG_HOST = "eve-ng1.einet.ch"
API_USERNAME = "student"
API_PASSWORD = "votre_mot_de_passe"
SSH_USERNAME = "root"
SSH_PASSWORD = "eve"
```

**Note de sécurité :**
- ⚠️ Le fichier `eveng_config.py` est dans `.gitignore` et ne sera **pas committé**
- ✅ Utilisez `eveng_config.example.py` comme template
- 🔒 Ne partagez JAMAIS vos vrais credentials

**Avec ce fichier, les commandes deviennent simples :**
```bash
# Au lieu de :
python3 EVENGExporter.py --host eve-ng1.einet.ch -u student -p password --list

# Vous pouvez faire :
python3 EVENGExporter.py --list
```

---

## Scripts disponibles

### 1. AnsibleToRawAruba.py

Convertit des exports de configuration Aruba AOS-CX bruts en format compatible EVE-NG.

**Fonctionnalités :**
- Nettoyage des métadonnées Ansible
- Suppression des mots de passe admin
- Suppression des configurations VSF (Virtual Switching Framework)
- Suppression des commandes non supportées sur switches virtuels
- Remapping automatique des interfaces pour EVE-NG
  - `1/1/47` → `1/1/8` (uplink vers Spine 1)
  - `1/1/48` → `1/1/9` (uplink vers Spine 2)
  - `1/1/49` → `1/1/7` (uplink externe)
- Filtrage des VXLANs (limite de 32 VXLANs sur EVE-NG)

**Usage :**
```bash
# Mode interactif
python3 AnsibleToRawAruba.py

# Ligne de commande
python3 AnsibleToRawAruba.py <fichier_ou_dossier> [dossier_sortie] [config_yaml]
```

**Exemples :**
```bash
# Convertir tous les fichiers d'un dossier
python3 AnsibleToRawAruba.py "references/aos-cx configs/" output/

# Convertir un fichier unique
python3 AnsibleToRawAruba.py "references/TestConfig/SWE-CHE-LAB-1.conf"
```

**Configuration VXLAN :**

Créez un fichier `vxlan_config.yaml` pour limiter les VXLANs :

```yaml
# Liste des VNI à conserver
vxlans_to_keep:
  - 100
  - 200
  - 300

# Liste des VLANs à conserver
vlans_to_keep:
  - 10
  - 20
  - 30
```

---

### 2. LLDPToUNL.py

Reconstruit automatiquement un fichier UNL (topologie EVE-NG) à partir des outputs LLDP des switches.

**Fonctionnalités :**
- Parse les outputs LLDP Aruba AOS-CX
- Découvre automatiquement la topologie réseau
- Génère un fichier UNL compatible EVE-NG
- **Remapping automatique des ports physiques → virtuels** 🔄
  - `1/1/47` → `1/1/8` (uplink Spine 1)
  - `1/1/48` → `1/1/9` (uplink Spine 2)
  - `1/1/49` → `1/1/7` (uplink externe)
- **Validation automatique de la limite de 9 ports/switch** ⚠️
- Affiche un rapport détaillé du remapping et de l'utilisation des ports
- Normalise les noms de switches (gestion de la casse)
- Déduplique les connexions bidirectionnelles
- Ignore les connexions management et équipements non-switch
- Demande confirmation si dépassement de limite détecté

**Usage :**
```bash
python3 LLDPToUNL.py <dossier_lldp> [fichier_sortie.unl]
```

**Exemples :**
```bash
# Générer une topologie dans python/output/ (par défaut)
python3 LLDPToUNL.py "references/aos-cx lab/"
# → Crée: python/output/output_topology.unl

# Spécifier un nom de fichier personnalisé
python3 LLDPToUNL.py "references/aos-cx lab/" ma_topologie.unl
# → Crée: ma_topologie.unl

# Spécifier un chemin complet
python3 LLDPToUNL.py "references/aox-cx basic/" output/lab-topology.unl
# → Crée: output/lab-topology.unl
```

**Format des fichiers LLDP :**

Les fichiers LLDP doivent suivre le format de sortie Aruba AOS-CX :
```
lldp-<SWITCH_NAME>.conf
```

Contenu attendu :
```
command: show lldp neighbor-info detail
response: LLDP Neighbor Information
Port                           : 1/1/1
Neighbor System-Name           : SWB-CHE-LAB-1
Neighbor Chassis-ID            : ec:67:94:6a:2b:00
Neighbor Port-ID               : 1/1/47
...
```

---

## Structure du projet

```
python/
├── AnsibleToRawAruba.py    # Conversion de configs raw Aruba
├── LLDPToUNL.py            # Génération UNL depuis LLDP
├── vxlan_config.yaml       # Configuration des VXLANs à conserver
├── output/                 # Fichiers générés
│   ├── *.conf             # Configs Aruba nettoyées
│   └── *.unl              # Topologies EVE-NG
├── test/                   # Fichiers de test
└── README.md              # Cette documentation
```

---

### 3. EVENGExporter.py

Exporte des labs depuis EVE-NG via l'API REST.

**Fonctionnalités :**
- Connexion à l'API EVE-NG (authentification)
- Liste des labs disponibles
- Export des métadonnées d'un lab (nodes, topology)
- Export des configurations des nodes (via API)
- Génération de fichiers JSON avec toutes les infos

**Usage :**
```bash
# Installer les dépendances
pip install requests urllib3

# Lister les labs
python3 EVENGExporter.py --host 192.168.1.100 --list

# Exporter un lab
python3 EVENGExporter.py --host 192.168.1.100 --lab my-lab.unl --output exports/

# Avec authentification personnalisée
python3 EVENGExporter.py --host 192.168.1.100 -u admin -p mypass --lab test.unl
```

**Limitations :**
- L'API EVE-NG ne permet pas le téléchargement direct du fichier UNL
- Exporte les métadonnées en JSON (nodes, topology, configurations)
- Pour télécharger le fichier UNL complet, utilisez `EVENGFileExporter.py`

---

### 4. EVENGFileExporter.py

Télécharge directement les fichiers labs (.unl) et configs depuis EVE-NG via SSH/SCP.

**Fonctionnalités :**
- Connexion SSH au serveur EVE-NG
- Téléchargement du fichier .unl complet
- Téléchargement du répertoire de configurations des nodes
- Accès direct au filesystem EVE-NG

**Usage :**
```bash
# Installer les dépendances
pip install paramiko scp

# Lister les labs
python3 EVENGFileExporter.py --host 192.168.1.100 --list

# Télécharger un lab avec configs
python3 EVENGFileExporter.py --host 192.168.1.100 --lab my-lab.unl --output exports/

# Télécharger sans les configs
python3 EVENGFileExporter.py --host 192.168.1.100 --lab test.unl --no-configs

# Avec authentification SSH personnalisée
python3 EVENGFileExporter.py --host 192.168.1.100 -u root -p password --lab test.unl
```

**Structure téléchargée :**
```
exports/
├── my-lab.unl           # Fichier UNL complet
└── configs/             # Répertoire des configurations
    ├── 1/              # Node 1
    │   └── startup-config
    ├── 2/              # Node 2
    │   └── startup-config
    └── ...
```

**Prérequis :**
- Accès SSH au serveur EVE-NG (utilisateur `root` par défaut)
- Le lab doit avoir été démarré au moins une fois pour avoir des configs

---

## Workflow complet : Virtual to Physical to Virtual (V2P2V)

Ce workflow permet de migrer une topologie EVE-NG existante vers du matériel physique, puis de la ramener vers EVE-NG.

### Workflow A : Export depuis EVE-NG (Virtual → Physical)

```bash
# 1. Exporter un lab existant depuis EVE-NG
python3 EVENGFileExporter.py --host 192.168.1.100 --lab existing-lab.unl --output backup/

# 2. Les configurations exportées peuvent être adaptées pour le matériel physique
# (Utiliser AnsibleToRawAruba.py si nécessaire)
```

---

## Workflow complet : Physical to Virtual (P2V)

### Étape 1 : Collecte des données

Sur chaque switch physique, exécutez :
```bash
# Sauvegarder la configuration complète
show running-config > SWX-NAME.conf

# Sauvegarder les informations LLDP
show lldp neighbor-info detail > lldp-SWX-NAME.conf
```

### Étape 2 : Reconstruction de la topologie

```bash
# Générer le fichier UNL depuis les outputs LLDP
python3 LLDPToUNL.py "lldp_files/"
# → Crée: python/output/output_topology.unl
```

**Le script effectue automatiquement :**
1. ✅ Parse tous les fichiers LLDP
2. 🔄 **Remappe les ports physiques vers les ports virtuels**
   - Ports 47, 48, 49 → Ports 8, 9, 7
3. ✓ Valide que chaque switch utilise ≤ 9 ports
4. 📊 Affiche un rapport détaillé
5. 📁 Génère le fichier UNL dans `python/output/`

Résultat : Fichier `output_topology.unl` importable dans EVE-NG avec tous les nodes et liens correctement mappés.

### Étape 3 : Conversion des configurations

```bash
# Convertir toutes les configs pour EVE-NG
python3 AnsibleToRawAruba.py "configs/" output/

# Ou avec filtrage VXLAN personnalisé
python3 AnsibleToRawAruba.py "configs/" output/ custom_vxlan.yaml
```

Résultat : Configurations nettoyées et adaptées pour les switches virtuels.

### Étape 4 : Import dans EVE-NG

1. Importer le fichier `topology.unl` dans EVE-NG
2. Démarrer chaque switch virtuel
3. Copier-coller les configurations converties dans chaque switch
4. Vérifier la connectivité avec `ping` et `show lldp neighbor-info`

---

## ⚠️ Limitations techniques CRITIQUES

### Limitation matérielle EVE-NG - Switches virtuels Aruba AOS-CX

**TRÈS IMPORTANT** : Les switches virtuels Aruba AOS-CX sur EVE-NG ont une limitation hardware stricte :

```
Total : 10 ports par switch virtuel
├─ 1 port management (mgmt)
└─ 9 ports réseau (1/1/1 à 1/1/9)
```

Cette limitation est **HARDWARE** et **NON CONTOURNABLE**. Tout switch dépassant 9 connexions réseau ne fonctionnera pas correctement sur EVE-NG.

#### Impact sur vos topologies

- ❌ **Spine avec 15 leafs** : IMPOSSIBLE (dépassement de limite)
- ✅ **Spine avec 8 leafs** : OK (8 ports utilisés)
- ✅ **Leaf avec 2 uplinks + 5 devices** : OK (7 ports utilisés)
- ❌ **Core avec 12 connexions** : IMPOSSIBLE (dépassement de limite)

#### Solutions de contournement

1. **Topologie en cascade** : Ajouter des switches intermédiaires
   ```
   Physical: Spine-1 ←→ [15 Leafs]
   Virtual:  Spine-1 ←→ [9 Agg] ←→ [Leafs]
   ```

2. **Agrégation de liens (LAG/LACP)** : Regrouper plusieurs liens physiques en un seul
   ```
   Physical: Switch-A [Port1,2,3,4] ←→ [Port1,2,3,4] Switch-B
   Virtual:  Switch-A [LAG1] ←→ [LAG1] Switch-B
   ```

3. **Restructuration de la topologie** : Adapter l'architecture réseau
   - Utiliser des topologies Clos ou Spine-Leaf avec limitations
   - Prévoir max 9 connexions par switch dès la conception

### AnsibleToRawAruba.py

- **Limite de 32 VXLANs** sur les switches virtuels EVE-NG
- **Seuls les ports 1/1/1 à 1/1/9** sont disponibles (remapping automatique)
- Certaines fonctionnalités hardware non supportées : PoE, UBT, VSF, stacking

### LLDPToUNL.py

- **Remapping automatique des ports** : Convertit les ports physiques (47, 48, 49) vers les ports virtuels (8, 9, 7)
- **Validation automatique** de la limite de 9 ports par switch (APRÈS remapping)
- Affiche un rapport détaillé du remapping effectué
- Nécessite des fichiers LLDP au format Aruba AOS-CX
- Ignore automatiquement les connexions management
- Les positions des nodes sont générées automatiquement (grid layout)
- Les équipements non-Aruba (ex: `6300`, `GS1350`) sont ignorés
- **Avertissement si dépassement de limite** avec possibilité d'annuler la génération

---

## Dépannage

### Erreur : "Aucun fichier LLDP trouvé"
- Vérifiez que les fichiers contiennent "lldp" dans le nom
- Vérifiez que l'extension est `.conf`
- Utilisez des guillemets si le chemin contient des espaces

### Erreur : "DÉPASSEMENT!" lors de la validation des ports
- **CRITIQUE** : Un ou plusieurs switches dépassent la limite de 9 ports réseau
- La topologie ne fonctionnera PAS correctement sur EVE-NG
- Solutions :
  1. Restructurer la topologie (ajouter des switches intermédiaires)
  2. Utiliser des LAG/LACP pour agréger plusieurs liens
  3. Supprimer les connexions non essentielles
  4. Concevoir une architecture adaptée aux limites virtuelles

### Erreur : "Beaucoup de filtres configurés"
- Normal si vous avez plus de 32 VXLANs configurés
- Ajustez `vxlan_config.yaml` pour ne garder que les VXLANs essentiels
- La limite s'applique aux VXLANs résultants, pas aux filtres

### Topologie incomplète
- Vérifiez que tous les switches ont un fichier LLDP correspondant
- Les connexions unidirectionnelles seront créées même sans fichier LLDP du voisin
- Utilisez `show lldp neighbor-info detail` pour un output complet

### Switch virtuel ne démarre pas ou freeze
- Vérifiez le nombre de ports utilisés (max 9 ports réseau)
- Vérifiez que la RAM allouée est suffisante (4096 MB recommandé)
- Vérifiez que les VXLANs ne dépassent pas 32
- Consultez les logs EVE-NG : `/opt/unetlab/logs/`

---

## Contribution

Pour signaler un bug ou suggérer une amélioration, créez une issue dans le dépôt Git.

---

## Références

- [Documentation EVE-NG](https://www.eve-ng.net/index.php/documentation/)
- [Aruba AOS-CX Documentation](https://www.arubanetworks.com/techdocs/AOS-CX/)
- [Format UNL EVE-NG](https://www.eve-ng.net/index.php/documentation/howtos/howto-create-own-linux-host-image/)
