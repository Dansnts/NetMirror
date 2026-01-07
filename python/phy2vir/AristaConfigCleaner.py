#!/usr/bin/env python3
"""
AristaConfigCleaner

Nettoie les configurations physiques brutes Arista EOS pour environnement virtuel EVE-NG.

Transformations appliquees:
- Extraction de la config depuis le format Ansible
- Suppression des passwords admin et radius keys
- Suppression des commandes non supportees (aaa externe, snmp sensitive, etc.)
- Remapping des ports physiques vers ports virtuels
- Nettoyage blocs management non supportes en virtuel

Usage:
    python3 AristaConfigCleaner.py <input_file_or_dir> [output_dir] [port_mapping_yaml]

Arguments:
    input_file_or_dir : Fichier .conf ou dossier contenant configs Arista
    output_dir        : Dossier de sortie (defaut: cleaned_configs/)
    port_mapping_yaml : Fichier YAML optionnel pour remapping custom

Exemple:
    python3 AristaConfigCleaner.py configs/ cleaned_configs/
"""

import os
import sys
import re
import yaml
from pathlib import Path


def extraire_version_eos(contenu):
    """Extrait version EOS depuis le contenu du fichier."""
    for ligne in contenu.split('\n'):
        if 'device:' in ligne and 'EOS-' in ligne:
            match = re.search(r'EOS-[\d.M]+', ligne)
            if match:
                return match.group(0)
    return "UNKNOWN"


def extraire_config_depuis_ansible(contenu):
    """Extrait config depuis format sortie Ansible."""
    lignes = contenu.split('\n')
    config_lignes = []
    dans_config = False

    for ligne in lignes:
        if 'show running-config' in ligne:
            dans_config = True
            continue

        if dans_config:
            if ligne.strip().startswith('command:') or ligne.strip() == '------------------------------------------':
                break

            if ligne.strip().startswith('response:'):
                if 'Current configuration:' in ligne:
                    continue
                continue

            config_lignes.append(ligne)

    while config_lignes and not config_lignes[0].strip():
        config_lignes.pop(0)

    return '\n'.join(config_lignes)


def supprimer_passwords(config):
    """Supprime lignes contenant passwords et secrets."""
    lignes = config.split('\n')
    lignes_nettoyees = []

    patterns_skip = [
        r'username .* secret',
        r'enable secret',
        r'radius-server .* key',
        r'snmp-server user .* auth .* priv',
        r'tacacs-server .* key',
    ]

    for ligne in lignes:
        skip = False
        for pattern in patterns_skip:
            if re.search(pattern, ligne):
                skip = True
                break

        if not skip:
            lignes_nettoyees.append(ligne)

    return '\n'.join(lignes_nettoyees)


def supprimer_commandes_non_supportees(config):
    """Supprime commandes non supportees en environnement virtuel."""
    lignes = config.split('\n')
    lignes_nettoyees = []

    commandes_skip = [
        'service unsupported-transceiver',
        'transceiver qsfp',
        'no aaa root',
        'unsupported speed action',
        'unsupported error-correction action',
        'passive-interface Ethernet',
    ]

    blocs_skip = [
        'aaa group server',
        'aaa authentication',
        'aaa authorization',
        'radius-server host',
        'tacacs-server host',
        'system l1',
    ]

    # Lignes critiques a TOUJOURS preserver
    lignes_preserve = [
        'hostname ',
        'boot system',
        'banner motd',
        'banner login',
    ]

    skip_ligne = False
    bloc_indent_level = 0

    for ligne in lignes:
        ligne_stripped = ligne.strip()

        # TOUJOURS preserver lignes critiques
        if any(ligne_stripped.startswith(preserve) for preserve in lignes_preserve):
            lignes_nettoyees.append(ligne)
            continue

        # Check commandes simples
        if any(cmd in ligne_stripped for cmd in commandes_skip):
            continue

        # Check debut blocs
        if any(ligne_stripped.startswith(bloc) for bloc in blocs_skip):
            skip_ligne = True
            # Detecte niveau indentation du bloc (0 si pas d'espaces au debut)
            bloc_indent_level = len(ligne) - len(ligne.lstrip())
            continue

        # Check fin blocs
        if skip_ligne:
            # Fin bloc si:
            # - Ligne vide ou '!'
            # - Nouvelle commande au meme niveau d'indentation ou moins
            # - Nouvelle interface/router/vrf
            current_indent = len(ligne) - len(ligne.lstrip()) if ligne.strip() else 0

            if (ligne_stripped == '!' or
                ligne_stripped == '' or
                (current_indent <= bloc_indent_level and ligne_stripped and not ligne.startswith(' ')) or
                ligne_stripped.startswith('interface ') or
                ligne_stripped.startswith('router ') or
                ligne_stripped.startswith('vrf ')):
                skip_ligne = False
                bloc_indent_level = 0
                # Ne pas skip cette ligne, la traiter normalement
                if ligne_stripped == '!' or ligne_stripped == '':
                    lignes_nettoyees.append(ligne)
                    continue
            else:
                # Toujours dans le bloc, skip
                continue

        lignes_nettoyees.append(ligne)

    return '\n'.join(lignes_nettoyees)


def charger_port_mapping(chemin_yaml=None):
    """Charge configuration port mapping depuis YAML."""
    if chemin_yaml and os.path.exists(chemin_yaml):
        try:
            with open(chemin_yaml, 'r') as f:
                config = yaml.safe_load(f)
                return config.get('port_mapping', {})
        except Exception as e:
            print(f"ATTENTION: Erreur lecture {chemin_yaml}: {e}")

    # Port mapping par defaut pour vEOS (8 ports Ethernet)
    # Remappe les ports hauts vers ports bas disponibles
    return {
        'Ethernet31/1': 'Ethernet7',
        'Ethernet32/1': 'Ethernet8',
        'Ethernet33': 'Ethernet7',
        'Ethernet34': 'Ethernet8',
    }


def remapper_ports(config, port_mapping):
    """Remappe les interfaces selon le mapping fourni."""
    if not port_mapping:
        return config

    lignes = config.split('\n')
    lignes_remappees = []

    for ligne in lignes:
        ligne_modifiee = ligne

        for ancien_port, nouveau_port in port_mapping.items():
            # Remplace dans definitions interface
            ligne_modifiee = re.sub(
                rf'\binterface {re.escape(ancien_port)}\b',
                f'interface {nouveau_port}',
                ligne_modifiee
            )

            # Remplace dans descriptions et references
            ligne_modifiee = re.sub(
                rf'\b{re.escape(ancien_port)}\b',
                nouveau_port,
                ligne_modifiee
            )

        lignes_remappees.append(ligne_modifiee)

    return '\n'.join(lignes_remappees)


def limiter_interfaces(config, max_ethernet=8):
    """Limite le nombre d'interfaces Ethernet au max supporte par virtuel."""
    lignes = config.split('\n')
    lignes_filtrees = []
    interface_actuelle = None
    dans_interface = False
    interface_count = {}

    for ligne in lignes:
        ligne_stripped = ligne.strip()

        # Detecte debut interface Ethernet
        if ligne_stripped.startswith('interface Ethernet'):
            match = re.search(r'interface Ethernet(\d+)', ligne_stripped)
            if match:
                num = int(match.group(1))
                interface_actuelle = num

                if num > max_ethernet:
                    dans_interface = True
                    continue
                else:
                    dans_interface = False
                    lignes_filtrees.append(ligne)
            else:
                lignes_filtrees.append(ligne)

        # Detecte fin interface
        elif ligne_stripped == '!' and dans_interface:
            dans_interface = False
            continue

        # Skip lignes dans interface a filtrer
        elif dans_interface:
            continue

        else:
            lignes_filtrees.append(ligne)

    return '\n'.join(lignes_filtrees)


def nettoyer_logging_externe(config):
    """Supprime les logging vers serveurs externes."""
    lignes = config.split('\n')
    lignes_nettoyees = []

    for ligne in lignes:
        if re.search(r'logging .* host', ligne):
            continue
        lignes_nettoyees.append(ligne)

    return '\n'.join(lignes_nettoyees)


def nettoyer_ntp_externe(config):
    """Supprime les serveurs NTP externes."""
    lignes = config.split('\n')
    lignes_nettoyees = []

    for ligne in lignes:
        if re.search(r'ntp server', ligne):
            continue
        lignes_nettoyees.append(ligne)

    return '\n'.join(lignes_nettoyees)


def ajouter_commandes_virtuel(config):
    """Ajoute commandes necessaires pour environnement virtuel."""
    lignes = config.split('\n')
    nouvelles_lignes = []

    # Trouver position apres hostname pour inserer
    hostname_trouve = False
    zerotouch_present = False

    # Check si zerotouch disable deja present
    for ligne in lignes:
        if 'zerotouch disable' in ligne:
            zerotouch_present = True
            break

    for ligne in lignes:
        nouvelles_lignes.append(ligne)

        # Ajouter zerotouch disable apres hostname
        if not hostname_trouve and ligne.strip().startswith('hostname '):
            hostname_trouve = True
            if not zerotouch_present:
                nouvelles_lignes.append('!')
                nouvelles_lignes.append('zerotouch disable')

    return '\n'.join(nouvelles_lignes)


def nettoyer_config_arista(fichier_entree, fichier_sortie, port_mapping_yaml=None):
    """Nettoie une config Arista pour environnement virtuel."""

    print(f"\nTraitement de {os.path.basename(fichier_entree)}...")

    with open(fichier_entree, 'r', encoding='utf-8', errors='ignore') as f:
        contenu = f.read()

    version = extraire_version_eos(contenu)
    print(f"  Version EOS detectee: {version}")

    # Etape 1: Extraction depuis format Ansible
    config = extraire_config_depuis_ansible(contenu)
    if not config.strip():
        config = contenu
    print("  - Extraction config depuis format Ansible")

    # Etape 2: Suppression passwords
    config = supprimer_passwords(config)
    print("  - Suppression passwords admin et radius keys")

    # Etape 3: Suppression commandes non supportees
    config = supprimer_commandes_non_supportees(config)
    print("  - Suppression commandes non supportees (aaa, radius, transceiver)")

    # Etape 4: Nettoyage logging et NTP externes
    config = nettoyer_logging_externe(config)
    config = nettoyer_ntp_externe(config)
    print("  - Suppression logging et NTP externes")

    # Etape 5: Ajout commandes pour virtuel (zerotouch disable)
    config = ajouter_commandes_virtuel(config)
    print("  - Ajout 'zerotouch disable' pour environnement virtuel")

    # Etape 6: Remapping ports
    port_mapping = charger_port_mapping(port_mapping_yaml)
    if port_mapping:
        config = remapper_ports(config, port_mapping)
        print(f"  - Remapping ports applique ({len(port_mapping)} mappings)")

    # Etape 7: Limitation interfaces
    config = limiter_interfaces(config, max_ethernet=8)
    print("  - Limitation interfaces Ethernet (max 8 pour vEOS)")

    # Ecriture
    with open(fichier_sortie, 'w', encoding='utf-8') as f:
        f.write(config)

    print(f"  [OK] Config nettoyee: {fichier_sortie}\n")


def main():
    """Point d'entree du script."""

    if len(sys.argv) < 2:
        print(__doc__)
        print("\nERREUR: Argument input manquant\n")
        sys.exit(1)

    input_path = Path(sys.argv[1])
    output_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("cleaned_configs")
    port_mapping_yaml = sys.argv[3] if len(sys.argv) > 3 else None

    if not input_path.exists():
        print(f"ERREUR: Chemin introuvable: {input_path}")
        sys.exit(1)

    # Creer dossier sortie
    output_dir.mkdir(parents=True, exist_ok=True)

    print("="*60)
    print("=== Arista Config Cleaner ===")
    print("="*60)
    print(f"\nInput : {input_path}")
    print(f"Output: {output_dir}")
    if port_mapping_yaml:
        print(f"Port mapping: {port_mapping_yaml}")
    print()

    # Traiter fichier ou dossier
    fichiers = []
    if input_path.is_file():
        fichiers = [input_path]
    elif input_path.is_dir():
        fichiers = list(input_path.glob("*.conf"))

    if not fichiers:
        print("ERREUR: Aucun fichier .conf trouve")
        sys.exit(1)

    print(f"Fichiers a traiter: {len(fichiers)}\n")

    # Confirmation
    reponse = input("Continuer? [o/N]: ").strip().lower()
    if reponse != 'o':
        print("Annule.")
        sys.exit(0)

    # Traiter chaque fichier
    for fichier in fichiers:
        fichier_sortie = output_dir / fichier.name
        try:
            nettoyer_config_arista(fichier, fichier_sortie, port_mapping_yaml)
        except Exception as e:
            print(f"ERREUR lors du traitement de {fichier.name}: {e}\n")

    print("="*60)
    print(f"[OK] Traitement termine")
    print(f"[OK] Configs nettoyees dans: {output_dir.absolute()}")
    print("="*60)
    print()


if __name__ == "__main__":
    main()
