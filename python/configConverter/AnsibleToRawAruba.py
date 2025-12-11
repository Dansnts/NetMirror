import os
import re
import yaml

def extraire_version(contenu: str) -> str:
    """
    @brief Extrait la version AOS-CX à partir du contenu d'un fichier Aruba.

    Recherche une ligne correspondant à :
    ```
    !Version AOS-CX <version>
    ```
    et renvoie la chaîne de version trouvée.

    @param contenu Contenu complet du fichier texte.
    @return La version extraite (ex. "FL.10.15.1010"), ou "UNKNOWN" si non trouvée.
    """
    match = re.search(r"!Version AOS-CX\s+([^\s]+)", contenu)
    return match.group(1) if match else "UNKNOWN"


def extraire_config(contenu: str) -> str:
    """
    @brief Extrait la section principale du running-config Aruba.

    Cette fonction :
    - Localise le bloc entre `response: Current configuration:` et la ligne de séparation suivante (`-----`).
    - Supprime les lignes inutiles comme `!Version AOS-CX ...` et `!export-password: ...`.
    - Nettoie les lignes vides au début du bloc.

    @param contenu Contenu complet du fichier texte.
    @return Chaîne contenant uniquement la configuration utile (ex. à partir de "hostname ...").
    """
    match = re.search(
        r"response:\s*Current configuration:\n!.*?\n(.*?)\n-+",
        contenu,
        re.DOTALL
    )
    if not match:
        return contenu  # Si aucun bloc identifiable, on renvoie tout.

    bloc_config = match.group(1)

    # Supprime les lignes inutiles
    lignes = bloc_config.splitlines()
    lignes_filtrees = []
    for ligne in lignes:
        if ligne.strip().startswith("!Version AOS-CX"):
            continue
        if ligne.strip().startswith("!export-password"):
            continue
        lignes_filtrees.append(ligne)

    # Supprime les lignes vides initiales
    while lignes_filtrees and not lignes_filtrees[0].strip():
        lignes_filtrees.pop(0)

    return "\n".join(lignes_filtrees).strip()


def charger_config_vxlan(chemin_yaml: str = None) -> dict:
    """
    @brief Charge la configuration des VXLANs à conserver depuis un fichier YAML.

    @param chemin_yaml Chemin du fichier YAML de configuration (par défaut: vxlan_config.yaml).
    @return Dictionnaire avec 'vxlans' (liste des VNI) et 'vlans' (liste des VLANs), ou None si tous doivent être conservés.
    """
    if chemin_yaml is None:
        chemin_yaml = os.path.join(os.path.dirname(__file__), "vxlan_config.yaml")

    if not os.path.exists(chemin_yaml):
        print(f"⚠️  ATTENTION: Fichier de configuration VXLAN non trouvé: {chemin_yaml}")
        print("   Tous les VXLANs seront conservés (risque de dépasser la limite de 32).")
        return None

    try:
        with open(chemin_yaml, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
            vxlans = config.get("vxlans_to_keep", []) if config else []
            vlans = config.get("vlans_to_keep", []) if config else []

            # Nettoyer les valeurs None
            vxlans = [v for v in (vxlans or []) if v is not None]
            vlans = [v for v in (vlans or []) if v is not None]

            if not vxlans and not vlans:
                print(f"⚠️  ATTENTION: Aucun VXLAN/VLAN spécifié dans {chemin_yaml}")
                print("   Tous les VXLANs seront conservés (risque de dépasser la limite de 32).")
                return None

            total_filtres = len(vxlans) + len(vlans)
            if total_filtres > 32:
                print(f"⚠️  AVERTISSEMENT: Beaucoup de filtres configurés ({total_filtres} entrées)")
                print("   Note: La limite de 32 s'applique aux VXLANs résultants, pas aux filtres.")

            print(f"✓ Configuration VXLAN chargée:")
            if vxlans:
                print(f"  - {len(vxlans)} VNI à conserver: {vxlans}")
            if vlans:
                print(f"  - {len(vlans)} VLANs à conserver: {vlans}")

            return {"vxlans": vxlans, "vlans": vlans}

    except Exception as e:
        print(f"⚠️  Erreur lors de la lecture du fichier YAML: {e}")
        return None


def supprimer_mot_de_passe_admin(config: str) -> str:
    """
    @brief Supprime les lignes contenant les mots de passe admin chiffrés.

    Retire les lignes du type :
    user admin group administrators password ciphertext <long_hash>

    @param config Configuration brute.
    @return Configuration sans les mots de passe admin.
    """
    lignes = config.splitlines()
    lignes_filtrees = []

    for ligne in lignes:
        # Ignorer les lignes contenant un mot de passe admin chiffré
        if re.search(r"user\s+admin\s+group\s+administrators\s+password\s+ciphertext", ligne):
            continue
        lignes_filtrees.append(ligne)

    return "\n".join(lignes_filtrees)


def supprimer_active_gateway_l3(config: str) -> str:
    """
    @brief Supprime les lignes 'active-gateway l3-src-mac'.

    Cette configuration peut poser problème lors de l'import.

    @param config Configuration brute.
    @return Configuration sans les lignes active-gateway l3-src-mac.
    """
    lignes = config.splitlines()
    lignes_filtrees = []

    for ligne in lignes:
        # Ignorer les lignes contenant 'active-gateway l3-src-mac'
        if "active-gateway l3-src-mac" in ligne:
            continue
        lignes_filtrees.append(ligne)

    return "\n".join(lignes_filtrees)


def supprimer_vsf(config: str) -> str:
    """
    @brief Supprime les blocs de configuration VSF (Virtual Switching Framework).

    VSF n'est pas applicable dans un environnement virtualisé EVE-NG.
    Supprime les blocs du type :
    vsf member 1
        type jl659a

    @param config Configuration brute.
    @return Configuration sans les blocs VSF.
    """
    lignes = config.splitlines()
    lignes_filtrees = []
    skip_until_unindent = False

    for ligne in lignes:
        # Détecter le début d'un bloc vsf member
        if re.match(r"^vsf\s+member\s+\d+", ligne):
            skip_until_unindent = True
            continue

        # Si on skip un bloc VSF, attendre la fin (ligne non indentée)
        if skip_until_unindent:
            if ligne and not ligne.startswith(" ") and not ligne.startswith("\t"):
                skip_until_unindent = False
            else:
                continue

        lignes_filtrees.append(ligne)

    return "\n".join(lignes_filtrees)


def supprimer_client_track_ip(config: str) -> str:
    """
    @brief Supprime les lignes 'client track ip'.

    Cette commande n'est pas supportée sur les switches virtuels EVE-NG.

    @param config Configuration brute.
    @return Configuration sans les lignes client track ip.
    """
    lignes = config.splitlines()
    lignes_filtrees = []

    for ligne in lignes:
        # Ignorer les lignes contenant 'client track ip'
        if "client track ip" in ligne.strip():
            continue
        lignes_filtrees.append(ligne)

    return "\n".join(lignes_filtrees)


def supprimer_commandes_non_supportees(config: str) -> str:
    """
    @brief Supprime les commandes non supportées sur les switches virtuels EVE-NG.

    Supprime les lignes suivantes :
    - ip source-interface ubt
    - ip dhcp (standalone dans interface vlan)
    - no ipv6 dhcp (standalone dans interface vlan)
    - replication-mode (dans interface vxlan)

    @param config Configuration brute.
    @return Configuration sans les commandes non supportées.
    """
    lignes = config.splitlines()
    lignes_filtrees = []

    for ligne in lignes:
        ligne_stripped = ligne.strip()

        # Ignorer ip source-interface ubt
        if "ip source-interface ubt" in ligne_stripped:
            continue

        # Ignorer replication-mode
        if "replication-mode" in ligne_stripped:
            continue

        # Ignorer ip dhcp et no ipv6 dhcp (standalone, pas helper-address)
        if ligne_stripped == "ip dhcp" or ligne_stripped == "no ipv6 dhcp":
            continue

        lignes_filtrees.append(ligne)

    return "\n".join(lignes_filtrees)


def remapper_interfaces(config: str) -> str:
    """
    @brief Remplace les numéros d'interfaces physiques pour compatibilité EVE-NG.

    Les switches virtuels AOS-CX sur EVE-NG ont seulement 9 ports réseau (1/1/1 à 1/1/9).
    Convention :
    - Ports 1/1/1 à 1/1/5 : Downlinks (accès, devices)
    - Ports 1/1/6 à 1/1/9 : Uplinks (vers spines, réseau externe)

    Remapping pour les LEAFS :
    - 1/1/47 → 1/1/8 (uplink vers Spine 1)
    - 1/1/48 → 1/1/9 (uplink vers Spine 2)
    - 1/1/49 → 1/1/7 (uplink externe)

    Les SPINES gardent leurs ports 1/1/1-5 pour les downlinks vers les leafs.

    @param config Configuration brute.
    @return Configuration avec interfaces remappées.
    """
    # Dictionnaire de mapping : ancien port → nouveau port
    port_mapping = {
        "1/1/47": "1/1/8",
        "1/1/48": "1/1/9",
        "1/1/49": "1/1/7",
    }

    # Remplacer toutes les occurrences
    config_remapped = config
    for ancien_port, nouveau_port in port_mapping.items():
        config_remapped = config_remapped.replace(ancien_port, nouveau_port)

    return config_remapped


def filtrer_vxlans(config: str, vxlan_config: dict = None) -> str:
    """
    @brief Filtre les VXLANs pour ne garder que ceux spécifiés.

    Supprime :
    1. Les blocs vlan X (avec leur contenu vxlan vni Y, client track ip, etc.)
    2. Les sous-blocs vlan X dans evpn (avec rd, route-target, etc.)
    3. Les blocs interface vlan X
    4. Les blocs vni X dans interface vxlan (NOUVEAU)

    @param config Configuration brute.
    @param vxlan_config Dictionnaire avec 'vxlans' (liste des VNI) et 'vlans' (liste des VLANs à conserver).
    @return Configuration avec seulement les VXLANs souhaités.
    """
    if vxlan_config is None:
        return config

    vxlans_to_keep = vxlan_config.get("vxlans", [])
    vlans_to_keep = vxlan_config.get("vlans", [])

    if not vxlans_to_keep and not vlans_to_keep:
        return config

    # Première passe : identifier les VLANs avec leur VNI + mapper VNI->VLAN dans interface vxlan
    lignes = config.splitlines()
    vlans_avec_vxlan = {}  # {vlan_id: vni}
    vni_vers_vlan = {}  # {vni: vlan_id} pour les blocs vni dans interface vxlan

    i = 0
    dans_interface_vxlan = False
    while i < len(lignes):
        ligne = lignes[i]

        # Détecter interface vxlan
        if re.match(r"^interface\s+vxlan\s+\d+", ligne):
            dans_interface_vxlan = True
            i += 1
            continue

        # Sortir de interface vxlan si ligne non indentée
        if dans_interface_vxlan and ligne and not ligne.startswith(" ") and not ligne.startswith("\t"):
            dans_interface_vxlan = False

        # Dans interface vxlan, mapper vni X -> vlan Y
        if dans_interface_vxlan:
            match_vni = re.match(r"^\s+vni\s+(\d+)", ligne)
            if match_vni:
                vni_id = int(match_vni.group(1))
                # Chercher le vlan dans la ligne suivante
                if i + 1 < len(lignes):
                    match_vlan_in_vni = re.search(r"vlan\s+(\d+)", lignes[i + 1])
                    if match_vlan_in_vni:
                        vlan_id = int(match_vlan_in_vni.group(1))
                        vni_vers_vlan[vni_id] = vlan_id
                        vlans_avec_vxlan[vlan_id] = vni_id

        # Détecter blocs vlan X au niveau 0
        match_vlan = re.match(r"^vlan\s+(\d+)", ligne)
        if match_vlan:
            vlan_id = int(match_vlan.group(1))
            # Chercher le VNI dans les lignes suivantes (dans le bloc vlan)
            j = i + 1
            vni = None
            while j < len(lignes) and (lignes[j].startswith(" ") or lignes[j].startswith("\t")):
                match_vni = re.search(r"vxlan\s+vni\s+(\d+)", lignes[j])
                if match_vni:
                    vni = int(match_vni.group(1))
                    break
                j += 1
            if vni is not None:
                vlans_avec_vxlan[vlan_id] = vni
        i += 1

    # Déterminer quels VLANs/VNI garder
    vlans_a_garder = set()
    vnis_a_garder = set()

    for vlan_id, vni in vlans_avec_vxlan.items():
        if (vxlans_to_keep and vni in vxlans_to_keep) or (vlans_to_keep and vlan_id in vlans_to_keep):
            vlans_a_garder.add(vlan_id)
            vnis_a_garder.add(vni)

    # Ajouter les VLANs sans VXLAN s'ils sont dans vlans_to_keep
    if vlans_to_keep:
        for vlan_id in vlans_to_keep:
            if vlan_id not in vlans_avec_vxlan:
                vlans_a_garder.add(vlan_id)

    # Deuxième passe : filtrer ligne par ligne
    lignes_filtrees = []
    i = 0
    skip_until_unindent = False
    dans_evpn = False
    dans_interface_vxlan = False
    indent_level_to_resume = -1  # Niveau d'indentation pour reprendre après skip

    while i < len(lignes):
        ligne = lignes[i]

        # Calculer le niveau d'indentation de la ligne courante
        if ligne.strip():
            current_indent = len(ligne) - len(ligne.lstrip(' '))
        else:
            current_indent = 999  # Ligne vide

        # Si on skip et qu'on atteint le niveau d'indentation de reprise, arrêter le skip
        if skip_until_unindent and ligne.strip():
            if current_indent <= indent_level_to_resume:
                skip_until_unindent = False
                indent_level_to_resume = -1
            else:
                i += 1
                continue

        # Détecter le bloc interface vxlan
        if re.match(r"^interface\s+vxlan\s+\d+", ligne):
            dans_interface_vxlan = True
            lignes_filtrees.append(ligne)
            i += 1
            continue

        # Sortir du bloc interface vxlan si ligne non indentée
        if dans_interface_vxlan and ligne.strip() and current_indent == 0:
            dans_interface_vxlan = False

        # Détecter le bloc evpn global
        if re.match(r"^evpn\s*$", ligne):
            dans_evpn = True
            lignes_filtrees.append(ligne)
            i += 1
            continue

        # Sortir du bloc evpn si ligne non indentée
        if dans_evpn and ligne.strip() and current_indent == 0:
            dans_evpn = False

        # Bloc vni X dans interface vxlan
        if dans_interface_vxlan:
            match_vni = re.match(r"^\s+vni\s+(\d+)", ligne)
            if match_vni:
                vni_id = int(match_vni.group(1))
                if vni_id not in vnis_a_garder:
                    # Skipper ce bloc vni (indentation 4) et tout ce qui suit avec indentation > 4
                    skip_until_unindent = True
                    indent_level_to_resume = 4
                    i += 1
                    continue
                else:
                    lignes_filtrees.append(ligne)
                    i += 1
                    continue

        # Bloc vlan X (niveau 0)
        match_vlan = re.match(r"^vlan\s+(\d+)", ligne)
        if match_vlan:
            vlan_id = int(match_vlan.group(1))
            if vlan_id not in vlans_a_garder:
                skip_until_unindent = True
                indent_level_to_resume = 0
                i += 1
                continue
            else:
                lignes_filtrees.append(ligne)
                i += 1
                continue

        # Sous-bloc vlan X dans evpn (niveau 1)
        match_vlan_evpn = re.match(r"^\s+vlan\s+(\d+)", ligne)
        if dans_evpn and match_vlan_evpn:
            vlan_id = int(match_vlan_evpn.group(1))
            if vlan_id not in vlans_a_garder:
                skip_until_unindent = True
                indent_level_to_resume = 4
                i += 1
                continue
            else:
                lignes_filtrees.append(ligne)
                i += 1
                continue

        # Bloc interface vlan X
        match_interface_vlan = re.match(r"^interface\s+vlan\s*(\d+)", ligne)
        if match_interface_vlan:
            vlan_id = int(match_interface_vlan.group(1))
            if vlan_id not in vlans_a_garder:
                skip_until_unindent = True
                indent_level_to_resume = 0
                i += 1
                continue
            else:
                lignes_filtrees.append(ligne)
                i += 1
                continue

        # Ligne normale, la garder
        lignes_filtrees.append(ligne)
        i += 1

    return "\n".join(lignes_filtrees)


    """
    @brief Filtre les VXLANs pour ne garder que ceux spécifiés.

    Si vxlan_config est None ou vide, tous les VXLANs sont conservés.
    Maximum: 32 VXLANs (limitation matérielle Aruba).

    Cette fonction supprime:
    1. Les blocs vlan X qui ne sont pas dans la liste
    2. Les blocs evpn vni X qui ne sont pas dans la liste
    3. Les interfaces interface vlan X qui ne sont pas dans la liste
    4. Les lignes client track ip qui référencent des VLANs supprimés

    Un VLAN est conservé si:
    - Son VNI est dans la liste vxlans_to_keep, OU
    - Son numéro de VLAN est dans la liste vlans_to_keep, OU
    - Il n'a pas de VNI (VLAN simple sans VXLAN)

    @param config Configuration brute.
    @param vxlan_config Dictionnaire avec 'vxlans' (liste des VNI) et 'vlans' (liste des VLANs à conserver).
    @return Configuration avec seulement les VXLANs souhaités.
    """
    if vxlan_config is None:
        return config

    vxlans_to_keep = vxlan_config.get("vxlans", [])
    vlans_to_keep = vxlan_config.get("vlans", [])

    if not vxlans_to_keep and not vlans_to_keep:
        return config

    # Première passe : identifier les VLANs/VNI à conserver
    lignes = config.splitlines()
    vlans_avec_vxlan = {}  # {vlan_id: vni}

    # Scanner pour trouver tous les VLANs avec leur VNI
    i = 0
    while i < len(lignes):
        ligne = lignes[i]
        match_vlan = re.match(r"^vlan\s+(\d+)", ligne)
        if match_vlan:
            vlan_id = int(match_vlan.group(1))
            # Chercher le VNI dans les lignes suivantes
            j = i + 1
            vni = None
            while j < len(lignes):
                if lignes[j] and not lignes[j].startswith(" ") and not lignes[j].startswith("\t"):
                    break
                match_vni = re.search(r"vxlan\s+vni\s+(\d+)", lignes[j])
                if match_vni:
                    vni = int(match_vni.group(1))
                    break
                j += 1
            if vni is not None:
                vlans_avec_vxlan[vlan_id] = vni
        i += 1

    # Déterminer quels VLANs/VNI garder
    vlans_a_garder = set()
    vnis_a_garder = set()

    # Pour les VLANs avec VXLAN
    for vlan_id, vni in vlans_avec_vxlan.items():
        garder = False
        if vxlans_to_keep and vni in vxlans_to_keep:
            garder = True
        if vlans_to_keep and vlan_id in vlans_to_keep:
            garder = True
        if garder:
            vlans_a_garder.add(vlan_id)
            vnis_a_garder.add(vni)

    # Pour les VLANs sans VXLAN, garder seulement si dans vlans_to_keep
    if vlans_to_keep:
        for vlan_id in vlans_to_keep:
            if vlan_id not in vlans_avec_vxlan:
                vlans_a_garder.add(vlan_id)

    # Deuxième passe : filtrer la configuration
    lignes_filtrees = []
    i = 0
    dans_bloc = False
    bloc_courant = []
    type_bloc = None
    id_bloc = None
    dans_evpn = False  # Flag pour savoir si on est dans le bloc evpn global

    while i < len(lignes):
        ligne = lignes[i]

        # Détection des différents types de blocs
        match_vlan = re.match(r"^vlan\s+(\d+)", ligne)
        match_interface_vlan = re.match(r"^interface\s+vlan\s*(\d+)", ligne)
        match_evpn_bloc = re.match(r"^evpn\s*$", ligne)
        match_vlan_in_evpn = re.match(r"^\s+vlan\s+(\d+)", ligne) if dans_evpn else None

        # Gestion des blocs vlan X
        if match_vlan:
            # Sauvegarder le bloc précédent
            if dans_bloc and bloc_courant:
                if type_bloc == "vlan":
                    if id_bloc in vlans_a_garder:
                        lignes_filtrees.extend(bloc_courant)
                elif type_bloc == "interface_vlan":
                    if id_bloc in vlans_a_garder:
                        lignes_filtrees.extend(bloc_courant)
                elif type_bloc == "evpn_vni":
                    if id_bloc in vnis_a_garder:
                        lignes_filtrees.extend(bloc_courant)

            # Nouveau bloc vlan
            dans_bloc = True
            type_bloc = "vlan"
            id_bloc = int(match_vlan.group(1))
            bloc_courant = [ligne]
            i += 1
            continue

        # Gestion des blocs interface vlan X
        elif match_interface_vlan:
            # Sauvegarder le bloc précédent
            if dans_bloc and bloc_courant:
                if type_bloc == "vlan":
                    if id_bloc in vlans_a_garder:
                        lignes_filtrees.extend(bloc_courant)
                elif type_bloc == "interface_vlan":
                    if id_bloc in vlans_a_garder:
                        lignes_filtrees.extend(bloc_courant)
                elif type_bloc == "evpn_vni":
                    if id_bloc in vnis_a_garder:
                        lignes_filtrees.extend(bloc_courant)

            # Nouveau bloc interface vlan
            dans_bloc = True
            type_bloc = "interface_vlan"
            id_bloc = int(match_interface_vlan.group(1))
            bloc_courant = [ligne]
            i += 1
            continue

        # Gestion du bloc evpn (contient plusieurs vni)
        elif re.match(r"^evpn\s*$", ligne):
            # Sauvegarder le bloc précédent
            if dans_bloc and bloc_courant:
                if type_bloc == "vlan":
                    if id_bloc in vlans_a_garder:
                        lignes_filtrees.extend(bloc_courant)
                elif type_bloc == "interface_vlan":
                    if id_bloc in vlans_a_garder:
                        lignes_filtrees.extend(bloc_courant)
                elif type_bloc == "evpn_vni":
                    if id_bloc in vnis_a_garder:
                        lignes_filtrees.extend(bloc_courant)

            # Entrer dans le bloc evpn - on traite les vni à l'intérieur
            lignes_filtrees.append(ligne)
            i += 1
            dans_bloc = False
            continue

        # Gestion des sous-blocs vni X dans evpn
        elif match_vni:
            # Sauvegarder le bloc evpn vni précédent
            if dans_bloc and bloc_courant and type_bloc == "evpn_vni":
                if id_bloc in vnis_a_garder:
                    lignes_filtrees.extend(bloc_courant)

            # Nouveau bloc evpn vni
            dans_bloc = True
            type_bloc = "evpn_vni"
            id_bloc = int(match_vni.group(1))
            bloc_courant = [ligne]
            i += 1
            continue

        # Si on est dans un bloc
        if dans_bloc:
            # Détection de la fin du bloc (ligne non indentée)
            if ligne and not ligne.startswith(" ") and not ligne.startswith("\t"):
                # Sauvegarder le bloc
                if type_bloc == "vlan":
                    if id_bloc in vlans_a_garder:
                        lignes_filtrees.extend(bloc_courant)
                elif type_bloc == "interface_vlan":
                    if id_bloc in vlans_a_garder:
                        lignes_filtrees.extend(bloc_courant)
                elif type_bloc == "evpn_vni":
                    if id_bloc in vnis_a_garder:
                        lignes_filtrees.extend(bloc_courant)

                # Réinitialiser
                dans_bloc = False
                bloc_courant = []
                type_bloc = None
                id_bloc = None

                # Filtrer les lignes client track ip
                if "client track ip" in ligne:
                    # Vérifier si elle référence un VLAN à supprimer
                    garder_ligne = True
                    for vlan_id in vlans_avec_vxlan.keys():
                        if vlan_id not in vlans_a_garder and str(vlan_id) in ligne:
                            garder_ligne = False
                            break
                    if garder_ligne:
                        lignes_filtrees.append(ligne)
                else:
                    lignes_filtrees.append(ligne)
                i += 1
                continue

            # Ligne dans le bloc
            bloc_courant.append(ligne)
        else:
            # Ligne hors bloc - filtrer client track ip
            if "client track ip" in ligne:
                garder_ligne = True
                for vlan_id in vlans_avec_vxlan.keys():
                    if vlan_id not in vlans_a_garder and str(vlan_id) in ligne:
                        garder_ligne = False
                        break
                if garder_ligne:
                    lignes_filtrees.append(ligne)
            else:
                lignes_filtrees.append(ligne)

        i += 1

    # Sauvegarder le dernier bloc si nécessaire
    if dans_bloc and bloc_courant:
        if type_bloc == "vlan":
            if id_bloc in vlans_a_garder:
                lignes_filtrees.extend(bloc_courant)
        elif type_bloc == "interface_vlan":
            if id_bloc in vlans_a_garder:
                lignes_filtrees.extend(bloc_courant)
        elif type_bloc == "evpn_vni":
            if id_bloc in vnis_a_garder:
                lignes_filtrees.extend(bloc_courant)

    return "\n".join(lignes_filtrees)


def modifier_contenu(texte: str, vxlan_config: dict = None) -> str:
    """
    @brief Transforme le contenu d'un fichier Aruba en configuration propre.

    - Extrait la version logicielle via @ref extraire_version.
    - Extrait la configuration via @ref extraire_config.
    - Supprime les mots de passe admin.
    - Supprime les lignes 'active-gateway l3-src-mac'.
    - Supprime les blocs VSF (Virtual Switching Framework).
    - Supprime les lignes 'client track ip'.
    - Supprime les commandes non supportées (ubt, dhcp standalone, replication-mode).
    - Remappe les interfaces pour compatibilité EVE-NG (1/1/47→1/1/8, 1/1/48→1/1/9, 1/1/49→1/1/7).
    - Filtre les VXLANs selon la configuration.
    - Reconstruit le fichier final avec le préfixe :
      ```
      !Version AOS-CX <version>
      auto-confirm
      configure terminal
      ```

    @param texte Contenu d'origine du fichier.
    @param vxlan_config Dictionnaire avec 'vxlans' et 'vlans' à conserver (None = tous).
    @return Nouveau contenu formaté prêt à être sauvegardé.
    """
    version = extraire_version(texte)
    config = extraire_config(texte)

    # Appliquer les filtres et nettoyages
    config = supprimer_mot_de_passe_admin(config)
    config = supprimer_active_gateway_l3(config)
    config = supprimer_vsf(config)
    config = supprimer_client_track_ip(config)
    config = supprimer_commandes_non_supportees(config)
    config = remapper_interfaces(config)
    config = filtrer_vxlans(config, vxlan_config)

    nouveau_contenu = f"""!Version AOS-CX {version}
auto-confirm
configure terminal

{config}
"""
    return nouveau_contenu


def modifier_fichier(chemin_fichier: str, dossier_sortie: str, racine_base: str, vxlan_config: dict = None):
    """
    @brief Lit, modifie et sauvegarde un fichier Aruba.

    Cette fonction :
    - Lit le contenu du fichier.
    - Applique @ref modifier_contenu.
    - Crée les sous-dossiers nécessaires dans le dossier de sortie.
    - Écrit le nouveau contenu dans `output/`.

    @param chemin_fichier Chemin absolu ou relatif du fichier à traiter.
    @param dossier_sortie Dossier où sauvegarder les fichiers modifiés.
    @param racine_base Chemin de base pour calculer les chemins relatifs.
    @param vxlan_config Dictionnaire avec 'vxlans' et 'vlans' à conserver (None = tous).
    """
    print(f"Modification du fichier : {chemin_fichier}")

    with open(chemin_fichier, "r", encoding="utf-8") as f:
        contenu = f.read()

    contenu_modifie = modifier_contenu(contenu, vxlan_config)

    # Si c'est un fichier unique, on utilise juste le nom du fichier
    # Sinon on préserve la structure de dossiers relative
    if os.path.isfile(racine_base):
        chemin_relatif = os.path.basename(chemin_fichier)
    else:
        chemin_relatif = os.path.relpath(chemin_fichier, racine_base)

    chemin_sortie = os.path.join(dossier_sortie, chemin_relatif)
    os.makedirs(os.path.dirname(chemin_sortie), exist_ok=True)

    with open(chemin_sortie, "w", encoding="utf-8") as f:
        f.write(contenu_modifie)

    print(f"Fichier sauvegardé dans : {chemin_sortie}\n")


def lister_fichiers(chemin: str):
    """
    @brief Liste tous les fichiers `.txt` ou `.conf` à traiter.

    Accepte un fichier unique ou un dossier récursif.
    Si le chemin n'existe pas, affiche un message d'erreur.
    Normalise le chemin en chemin absolu pour gérer les chemins relatifs.

    @param chemin Chemin du fichier ou dossier à analyser.
    @return Liste des chemins complets des fichiers à traiter.
    """
    # Normalisation du chemin (gère les chemins relatifs et absolus)
    chemin_absolu = os.path.abspath(os.path.expanduser(chemin))

    fichiers_a_traiter = []
    if os.path.isfile(chemin_absolu):
        fichiers_a_traiter.append(chemin_absolu)
    elif os.path.isdir(chemin_absolu):
        for racine, _, fichiers in os.walk(chemin_absolu):
            for nom in fichiers:
                if nom.endswith(".txt") or nom.endswith(".conf"):
                    fichiers_a_traiter.append(os.path.join(racine, nom))
    else:
        print(f"Le chemin fourni n'existe pas : {chemin_absolu}")
        return []
    return fichiers_a_traiter


def traiter_chemin(chemin: str, dossier_sortie: str = None, chemin_yaml: str = None):
    """
    @brief Gère le processus complet de traitement des fichiers Aruba.

    Cette fonction :
    - Normalise le chemin d'entrée (gère chemins relatifs, absolus, et avec espaces).
    - Charge la configuration des VXLANs depuis le fichier YAML.
    - Liste les fichiers à traiter via @ref lister_fichiers.
    - Demande confirmation à l'utilisateur.
    - Lance la modification et la sauvegarde de chaque fichier via @ref modifier_fichier.

    @param chemin Chemin du fichier ou dossier fourni par l'utilisateur.
    @param dossier_sortie Dossier de sortie (par défaut: ./output dans le répertoire courant).
    @param chemin_yaml Chemin du fichier YAML de configuration VXLAN (None = par défaut).
    """
    # Normalisation du chemin d'entrée
    chemin_absolu = os.path.abspath(os.path.expanduser(chemin))

    # Charger la configuration VXLAN
    print("\n" + "="*60)
    print("Chargement de la configuration VXLAN...")
    print("="*60)
    vxlan_config = charger_config_vxlan(chemin_yaml)

    if vxlan_config is None:
        reponse = input("\n⚠️  Voulez-vous continuer sans filtrage VXLAN ? (o/n) : ").strip().lower()
        if reponse != "o":
            print("Opération annulée. Éditez le fichier vxlan_config.yaml et relancez le script.")
            return

    fichiers = lister_fichiers(chemin_absolu)
    if not fichiers:
        print("Aucun fichier à traiter trouvé.")
        return

    print("\nFichiers trouvés :")
    for f in fichiers:
        print(f"  - {f}")
    print("\n" + "="*60)

    confirmation = input("\nVoulez-vous vraiment modifier ces fichiers ? (o/n) : ").strip().lower()
    if confirmation != "o":
        print("Opération annulée.")
        return

    # Dossier de sortie : par défaut dans le répertoire courant
    if dossier_sortie is None:
        dossier_sortie = os.path.join(os.getcwd(), "output")
    else:
        dossier_sortie = os.path.abspath(os.path.expanduser(dossier_sortie))

    # Racine de base pour calculer les chemins relatifs
    racine_base = chemin_absolu if os.path.isdir(chemin_absolu) else os.path.dirname(chemin_absolu)

    print(f"\nDossier de sortie : {dossier_sortie}")
    print("\nDémarrage du traitement...\n")
    for fichier in fichiers:
        modifier_fichier(fichier, dossier_sortie, racine_base, vxlan_config)

    print(f"\n" + "="*60)
    print(f"✓ Tous les fichiers ont été traités avec succès !")
    print(f"  Fichiers sauvegardés dans : {dossier_sortie}")
    print("="*60)


if __name__ == "__main__":
    """
    @brief Point d'entrée principal du script.

    Demande à l'utilisateur de fournir un chemin (fichier ou dossier)
    puis appelle @ref traiter_chemin pour lancer le processus.
    Gère les chemins relatifs, absolus et avec espaces.
    Charge la configuration VXLAN depuis le fichier YAML.
    """
    import sys

    # Mode interactif ou arguments en ligne de commande
    if len(sys.argv) > 1:
        # Utilisation : python AnsibleToRawAruba.py <chemin> [dossier_sortie] [chemin_yaml]
        chemin = sys.argv[1]
        dossier_sortie = sys.argv[2] if len(sys.argv) > 2 else None
        chemin_yaml = sys.argv[3] if len(sys.argv) > 3 else None
        traiter_chemin(chemin, dossier_sortie, chemin_yaml)
    else:
        # Mode interactif
        print("="*60)
        print("=== Convertisseur Ansible vers Raw Aruba ===")
        print("="*60)
        print()
        print("Fonctionnalités :")
        print("  ✓ Nettoyage des métadonnées Ansible")
        print("  ✓ Suppression des mots de passe admin")
        print("  ✓ Suppression de 'active-gateway l3-src-mac'")
        print("  ✓ Suppression des blocs VSF")
        print("  ✓ Suppression des commandes non supportées (ubt, dhcp, replication-mode)")
        print("  ✓ Remapping des interfaces pour EVE-NG (1/1/47→1/1/8, 1/1/48→1/1/9, 1/1/49→1/1/7)")
        print("  ✓ Filtrage des VXLANs (max 32)")
        print()

        chemin = input("Entrez le chemin du fichier ou dossier à traiter : ").strip()

        # Supprimer les guillemets si l'utilisateur en a mis
        chemin = chemin.strip('"').strip("'")

        utiliser_sortie_custom = input("Voulez-vous spécifier un dossier de sortie ? (o/n, défaut: ./output) : ").strip().lower()
        dossier_sortie = None
        if utiliser_sortie_custom == "o":
            dossier_sortie = input("Chemin du dossier de sortie : ").strip()
            dossier_sortie = dossier_sortie.strip('"').strip("'")

        utiliser_yaml_custom = input("Voulez-vous spécifier un fichier YAML personnalisé ? (o/n, défaut: vxlan_config.yaml) : ").strip().lower()
        chemin_yaml = None
        if utiliser_yaml_custom == "o":
            chemin_yaml = input("Chemin du fichier YAML : ").strip()
            chemin_yaml = chemin_yaml.strip('"').strip("'")

        traiter_chemin(chemin, dossier_sortie, chemin_yaml)
