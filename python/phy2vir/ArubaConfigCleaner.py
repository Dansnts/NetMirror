#!/usr/bin/env python3
"""ArubaConfigCleaner - Nettoie configs Aruba AOS-CX pour EVE-NG."""

import os
import sys
import re
import yaml

# Remapping ports physiques -> virtuels (limite 9 ports)
PORT_MAPPING = {
    "1/1/47": "1/1/8",
    "1/1/48": "1/1/9",
    "1/1/49": "1/1/7"
}

# Patterns de lignes a supprimer
SKIP_PATTERNS = [
    r"user\s+admin\s+group\s+administrators\s+password\s+ciphertext",
    r"active-gateway l3-src-mac",
    r"client track ip",
    r"ip source-interface ubt",
    r"replication-mode",
    r"^ip dhcp$",
    r"^no ipv6 dhcp$"
]


def extraire_version(contenu):
    """Extrait la version AOS-CX du fichier."""
    m = re.search(r"!Version AOS-CX\s+([^\s]+)", contenu)
    return m.group(1) if m else "UNKNOWN"


def extraire_config(contenu):
    """Extrait la config depuis le format Ansible brut."""
    m = re.search(r"response:\s*Current configuration:\n!.*?\n(.*?)\n-+", contenu, re.DOTALL)
    if not m:
        return contenu

    lignes = []
    for l in m.group(1).splitlines():
        if not l.strip().startswith(("!Version AOS-CX", "!export-password")):
            lignes.append(l)

    while lignes and not lignes[0].strip():
        lignes.pop(0)

    return "\n".join(lignes).strip()


def charger_config_vxlan(chemin_yaml=None):
    """Charge la config VXLAN depuis fichier YAML."""
    if chemin_yaml is None:
        chemin_yaml = os.path.join(os.path.dirname(__file__), "vxlan_config.yaml")

    if not os.path.exists(chemin_yaml):
        print(f"ATTENTION: {chemin_yaml} non trouve, tous VXLANs conserves")
        return None

    try:
        with open(chemin_yaml, "r") as f:
            cfg = yaml.safe_load(f) or {}

        vxlans = [v for v in (cfg.get("vxlans_to_keep") or []) if v]
        vlans = [v for v in (cfg.get("vlans_to_keep") or []) if v]

        if not vxlans and not vlans:
            return None

        print(f"[OK] VXLAN config: {len(vxlans)} VNI, {len(vlans)} VLANs")
        return {"vxlans": vxlans, "vlans": vlans}

    except Exception as e:
        print(f"Erreur YAML: {e}")
        return None


def supprimer_vsf(config):
    """Supprime les blocs VSF (non supportes en virtuel)."""
    lignes = config.splitlines()
    result = []
    skip = False

    for l in lignes:
        if re.match(r"^vsf\s+member\s+\d+", l):
            skip = True
            continue

        if skip and l and not l[0].isspace():
            skip = False

        if not skip:
            result.append(l)

    return "\n".join(result)


def filtrer_lignes(config):
    """Supprime les lignes matchant SKIP_PATTERNS."""
    result = []

    for l in config.splitlines():
        skip = False
        for p in SKIP_PATTERNS:
            if re.search(p, l.strip()):
                skip = True
                break
        if not skip:
            result.append(l)

    return "\n".join(result)


def remapper_interfaces(config):
    """Applique le remapping des ports."""
    for old, new in PORT_MAPPING.items():
        config = config.replace(old, new)
    return config


def filtrer_vxlans(config, vxlan_config):
    """Filtre les VXLANs selon la config YAML (limite 32 max)."""
    if not vxlan_config:
        return config

    vxlans_keep = set(vxlan_config.get("vxlans", []))
    vlans_keep = set(vxlan_config.get("vlans", []))

    if not vxlans_keep and not vlans_keep:
        return config

    lignes = config.splitlines()
    vlans_avec_vxlan = {}

    # Pass 1: map VLANs to VNIs
    i = 0
    dans_vxlan = False

    while i < len(lignes):
        l = lignes[i]

        if re.match(r"^interface\s+vxlan\s+\d+", l):
            dans_vxlan = True
        elif dans_vxlan and l and not l[0].isspace():
            dans_vxlan = False

        if dans_vxlan:
            m = re.match(r"^\s+vni\s+(\d+)", l)
            if m and i + 1 < len(lignes):
                m2 = re.search(r"vlan\s+(\d+)", lignes[i + 1])
                if m2:
                    vlans_avec_vxlan[int(m2.group(1))] = int(m.group(1))

        m = re.match(r"^vlan\s+(\d+)", l)
        if m:
            vid = int(m.group(1))
            for j in range(i + 1, len(lignes)):
                if lignes[j] and not lignes[j][0].isspace():
                    break
                m2 = re.search(r"vxlan\s+vni\s+(\d+)", lignes[j])
                if m2:
                    vlans_avec_vxlan[vid] = int(m2.group(1))
                    break

        i += 1

    # Determine VLANs/VNIs a garder
    vlans_a_garder = set(vlans_keep)
    for vid, vni in vlans_avec_vxlan.items():
        if vni in vxlans_keep or vid in vlans_keep:
            vlans_a_garder.add(vid)

    vnis_a_garder = set()
    for v in vlans_a_garder:
        if v in vlans_avec_vxlan:
            vnis_a_garder.add(vlans_avec_vxlan[v])

    # Pass 2: filtre les blocs non desires
    result = []
    i = 0
    skip = False
    resume_indent = -1
    dans_evpn = False
    dans_vxlan = False

    while i < len(lignes):
        l = lignes[i]
        indent = len(l) - len(l.lstrip()) if l.strip() else 999

        if skip and l.strip() and indent <= resume_indent:
            skip = False
            resume_indent = -1

        if skip:
            i += 1
            continue

        if re.match(r"^interface\s+vxlan\s+\d+", l):
            dans_vxlan = True
        elif dans_vxlan and l.strip() and indent == 0:
            dans_vxlan = False

        if re.match(r"^evpn\s*$", l):
            dans_evpn = True
        elif dans_evpn and l.strip() and indent == 0:
            dans_evpn = False

        # Filtrer VNI dans interface vxlan
        if dans_vxlan:
            m = re.match(r"^\s+vni\s+(\d+)", l)
            if m and int(m.group(1)) not in vnis_a_garder:
                skip = True
                resume_indent = 4
                i += 1
                continue

        # Filtrer vlan X
        m = re.match(r"^vlan\s+(\d+)", l)
        if m and int(m.group(1)) not in vlans_a_garder:
            skip = True
            resume_indent = 0
            i += 1
            continue

        # Filtrer vlan dans evpn
        if dans_evpn:
            m = re.match(r"^\s+vlan\s+(\d+)", l)
            if m and int(m.group(1)) not in vlans_a_garder:
                skip = True
                resume_indent = 4
                i += 1
                continue

        # Filtrer interface vlan X
        m = re.match(r"^interface\s+vlan\s*(\d+)", l)
        if m and int(m.group(1)) not in vlans_a_garder:
            skip = True
            resume_indent = 0
            i += 1
            continue

        result.append(l)
        i += 1

    return "\n".join(result)


def modifier_contenu(texte, vxlan_config=None):
    """Pipeline complet de nettoyage."""
    version = extraire_version(texte)
    config = extraire_config(texte)
    config = supprimer_vsf(config)
    config = filtrer_lignes(config)
    config = remapper_interfaces(config)
    config = filtrer_vxlans(config, vxlan_config)

    return f"!Version AOS-CX {version}\nauto-confirm\nconfigure terminal\n\n{config}\n"


def traiter_chemin(chemin, dossier_sortie=None, chemin_yaml=None):
    """Traite un fichier ou dossier de configs."""
    chemin = os.path.abspath(chemin)
    vxlan_config = charger_config_vxlan(chemin_yaml)

    # Collecter les fichiers
    fichiers = []
    if os.path.isfile(chemin):
        fichiers = [chemin]
    elif os.path.isdir(chemin):
        for r, _, fs in os.walk(chemin):
            for f in fs:
                if f.endswith(('.txt', '.conf')):
                    fichiers.append(os.path.join(r, f))

    if not fichiers:
        print("Aucun fichier trouve")
        return

    print(f"\n{len(fichiers)} fichier(s) a traiter")
    if input("Continuer? (o/n): ").strip().lower() != "o":
        return

    # Creer dossier sortie
    dossier_sortie = dossier_sortie or os.path.join(os.getcwd(), "output")
    os.makedirs(dossier_sortie, exist_ok=True)

    # Traiter chaque fichier
    for f in fichiers:
        with open(f, "r", encoding="utf-8") as file:
            contenu = modifier_contenu(file.read(), vxlan_config)

        sortie = os.path.join(dossier_sortie, os.path.basename(f))
        with open(sortie, "w", encoding="utf-8") as file:
            file.write(contenu)

        print(f"[OK] {os.path.basename(f)}")

    print(f"\n[OK] Fichiers dans: {dossier_sortie}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        traiter_chemin(
            sys.argv[1],
            sys.argv[2] if len(sys.argv) > 2 else None,
            sys.argv[3] if len(sys.argv) > 3 else None
        )
    else:
        print("Usage: python3 ArubaConfigCleaner.py <input> [output_dir] [vxlan_config.yaml]")
