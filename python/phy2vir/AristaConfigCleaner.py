#!/usr/bin/env python3
"""AristaConfigCleaner - Nettoie configs Arista EOS pour EVE-NG."""

import os
import sys
import re
import yaml
from pathlib import Path

# Remapping ports physiques -> virtuels
DEFAULT_PORT_MAPPING = {
    'Ethernet31/1': 'Ethernet7',
    'Ethernet32/1': 'Ethernet8',
    'Ethernet33': 'Ethernet7',
    'Ethernet34': 'Ethernet8'
}

# Commandes a supprimer (non supportees vEOS)
SKIP_CMDS = [
    'service unsupported-transceiver',
    'transceiver qsfp',
    'no aaa root',
    'unsupported speed action',
    'unsupported error-correction action',
    'passive-interface Ethernet'
]

# Blocs entiers a supprimer
SKIP_BLOCS = [
    'aaa group server',
    'aaa authentication',
    'aaa authorization',
    'radius-server host',
    'tacacs-server host',
    'system l1'
]

# Lignes a toujours preserver
PRESERVE = [
    'hostname ',
    'boot system',
    'banner motd',
    'banner login'
]

# Patterns de passwords a supprimer
PWD_PATTERNS = [
    r'username .* secret',
    r'enable secret',
    r'radius-server .* key',
    r'snmp-server user .* auth .* priv',
    r'tacacs-server .* key'
]


def extraire_version(contenu):
    """Extrait la version EOS du fichier."""
    for l in contenu.split('\n'):
        if 'device:' in l and 'EOS-' in l:
            m = re.search(r'EOS-[\d.M]+', l)
            if m:
                return m.group(0)
    return "UNKNOWN"


def extraire_config(contenu):
    """Extrait la config depuis le format Ansible brut."""
    lignes = contenu.split('\n')
    result = []
    dans_config = False

    for l in lignes:
        if 'show running-config' in l:
            dans_config = True
            continue

        if dans_config:
            if l.strip().startswith('command:') or l.strip() == '--' * 21:
                break
            if l.strip().startswith('response:') and 'Current configuration:' in l:
                continue
            if not l.strip().startswith('response:'):
                result.append(l)

    while result and not result[0].strip():
        result.pop(0)

    return '\n'.join(result)


def filtrer_passwords(config):
    """Supprime les lignes contenant des passwords."""
    result = []

    for l in config.split('\n'):
        skip = False
        for p in PWD_PATTERNS:
            if re.search(p, l):
                skip = True
                break
        if not skip:
            result.append(l)

    return '\n'.join(result)


def filtrer_commandes(config):
    """Supprime commandes non supportees et blocs AAA/RADIUS/TACACS."""
    lignes = config.split('\n')
    result = []
    skip = False
    bloc_indent = 0

    for l in lignes:
        ls = l.strip()

        # Toujours preserver certaines lignes
        preserve = False
        for p in PRESERVE:
            if ls.startswith(p):
                preserve = True
                break
        if preserve:
            result.append(l)
            continue

        # Skip commandes individuelles
        skip_cmd = False
        for cmd in SKIP_CMDS:
            if cmd in ls:
                skip_cmd = True
                break
        if skip_cmd:
            continue

        # Debut d'un bloc a skipper
        start_bloc = False
        for b in SKIP_BLOCS:
            if ls.startswith(b):
                start_bloc = True
                break
        if start_bloc:
            skip = True
            bloc_indent = len(l) - len(l.lstrip())
            continue

        # Gestion du skip de bloc
        if skip:
            indent = len(l) - len(l.lstrip()) if ls else 0

            # Fin du bloc?
            if ls in ('!', ''):
                skip = False
                result.append(l)
                continue
            elif indent <= bloc_indent and ls and not l[0].isspace():
                skip = False
            elif ls.startswith(('interface ', 'router ', 'vrf ')):
                skip = False
            else:
                continue

        result.append(l)

    return '\n'.join(result)


def filtrer_externes(config):
    """Supprime logging/ntp externes."""
    result = []

    for l in config.split('\n'):
        if re.search(r'logging .* host|ntp server', l):
            continue
        result.append(l)

    return '\n'.join(result)


def ajouter_zerotouch(config):
    """Injecte 'zerotouch disable' apres hostname (evite reset config)."""
    if 'zerotouch disable' in config:
        return config

    lignes = config.split('\n')
    result = []
    done = False

    for l in lignes:
        result.append(l)

        if not done and l.strip().startswith('hostname '):
            result.append('!')
            result.append('zerotouch disable')
            done = True

    return '\n'.join(result)


def charger_port_mapping(yaml_path):
    """Charge le mapping de ports depuis YAML."""
    if yaml_path and os.path.exists(yaml_path):
        try:
            with open(yaml_path) as f:
                data = yaml.safe_load(f)
                return data.get('port_mapping', DEFAULT_PORT_MAPPING)
        except (OSError, yaml.YAMLError) as e:
            print(f"ATTENTION: {yaml_path} illisible ({e}), mapping par defaut utilise")

    return DEFAULT_PORT_MAPPING


def remapper_ports(config, mapping):
    """Applique le remapping des ports."""
    for old, new in mapping.items():
        config = re.sub(rf'\b{re.escape(old)}\b', new, config)
    return config


def limiter_interfaces(config, max_eth=8):
    """Supprime interfaces Ethernet > max_eth (limite vEOS)."""
    lignes = config.split('\n')
    result = []
    skip = False

    for l in lignes:
        if l.strip().startswith('interface Ethernet'):
            m = re.search(r'Ethernet(\d+)', l)
            if m:
                if int(m.group(1)) > max_eth:
                    skip = True
                    continue
                else:
                    skip = False

        elif l.strip() == '!' and skip:
            skip = False
            continue

        elif skip:
            continue

        result.append(l)

    return '\n'.join(result)


def nettoyer_config(fichier_in, fichier_out, port_yaml=None):
    """Pipeline complet de nettoyage."""
    with open(fichier_in, 'r', encoding='utf-8', errors='ignore') as f:
        contenu = f.read()

    config = extraire_config(contenu) or contenu
    config = filtrer_passwords(config)
    config = filtrer_commandes(config)
    config = filtrer_externes(config)
    config = ajouter_zerotouch(config)
    config = remapper_ports(config, charger_port_mapping(port_yaml))
    config = limiter_interfaces(config)

    with open(fichier_out, 'w', encoding='utf-8') as f:
        f.write(config)

    print(f"[OK] {Path(fichier_in).name}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 AristaConfigCleaner.py <input> [output_dir] [port_mapping.yaml]")
        sys.exit(1)

    input_path = Path(sys.argv[1])
    output_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("cleaned_configs")
    port_yaml = sys.argv[3] if len(sys.argv) > 3 else None

    if not input_path.exists():
        print(f"ERREUR: {input_path} introuvable")
        sys.exit(1)

    output_dir.mkdir(parents=True, exist_ok=True)

    # Collecter fichiers
    if input_path.is_file():
        fichiers = [input_path]
    else:
        fichiers = list(input_path.glob("*.conf"))

    if not fichiers:
        print("Aucun fichier .conf trouve")
        sys.exit(1)

    print(f"\n{len(fichiers)} fichier(s) a traiter")
    if input("Continuer? (o/n): ").strip().lower() != 'o':
        sys.exit(0)

    # Traiter chaque fichier
    for f in fichiers:
        try:
            nettoyer_config(f, output_dir / f.name, port_yaml)
        except Exception as e:
            print(f"ERREUR {f.name}: {e}")

    print(f"\n[OK] Configs dans: {output_dir.absolute()}")


if __name__ == "__main__":
    main()
