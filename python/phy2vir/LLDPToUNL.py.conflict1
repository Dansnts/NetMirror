#!/usr/bin/env python3
"""
LLDPToUNL - Generateur de topologie EVE-NG depuis fichiers LLDP

Cree un fichier UNL (EVE-NG) depuis les sorties LLDP Aruba AOS-CX.

Fonctionnalites:
- Parse les fichiers LLDP pour extraire la topologie reseau
- Genere le fichier UNL avec nodes et liens
- Injection optionnelle des configs en base64 dans le UNL
- Remapping automatique des ports physiques vers ports virtuels (47->8, 48->9, 49->7)
- Validation des limites EVE-NG (9 ports max par switch virtuel)

Convention de nommage:
- Fichiers LLDP: lldp-<NOM_SWITCH>.conf
- Fichiers config: <NOM_SWITCH>.conf
Le <NOM_SWITCH> doit correspondre entre LLDP et config.

Usage:
    python LLDPToUNL.py <dossier_lldp> [fichier_sortie.unl] [dossier_configs]

Exemples:
    # Sans configs
    python LLDPToUNL.py lldp/ topology.unl

    # Avec configs embarquees en base64
    python LLDPToUNL.py lldp/ topology.unl configs_cleaned/
"""

import os
import re
import sys
import base64
from typing import Dict, List, Set, Tuple, Optional
from xml.etree import ElementTree as ET
from xml.dom import minidom
from collections import defaultdict
from pathlib import Path


class LLDPParser:
    """Parse les fichiers LLDP pour extraire les connexions réseau."""

    # Mapping des ports physiques vers ports virtuels EVE-NG
    # Les switches virtuels ont seulement 9 ports réseau (1/1/1 à 1/1/9)
    PORT_MAPPING = {
        "1/1/47": "1/1/8",   # Uplink vers Spine 1
        "1/1/48": "1/1/9",   # Uplink vers Spine 2
        "1/1/49": "1/1/7",   # Uplink externe
        # Ports 1/1/1 à 1/1/6 restent inchangés
    }

    def __init__(self):
        self.connections = []  # Liste de (switch_local, port_local, switch_distant, port_distant)
        self.switches = set()   # Ensemble des noms de switches uniques
        self.switch_macs = {}   # Mapping nom_switch -> MAC address
        self.switch_ips = {}    # Mapping nom_switch -> IP management
        self.switch_name_map = {}  # Mapping lowercase -> canonical name
        self.port_remapping_applied = {}  # Tracking des ports remappés : (switch, old_port) -> new_port

    def parse_lldp_file(self, filepath: str) -> None:
        """
        Parse un fichier LLDP pour extraire les connexions.

        @param filepath Chemin du fichier LLDP à parser
        """
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        # Extraire le nom du switch local depuis le nom du fichier
        # Format attendu: lldp-<SWITCH_NAME>.conf
        filename = os.path.basename(filepath)
        match = re.search(r'lldp-(.+)\.conf', filename)
        if not match:
            print(f"Impossible d'extraire le nom du switch depuis : {filename}")
            return

        local_switch = match.group(1)
        self._add_switch(local_switch)

        # Parser les entrées LLDP détaillées
        self._parse_detailed_neighbors(content, local_switch)

    def _remap_port(self, switch_name: str, port: str) -> str:
        """
        Remappe un port physique vers un port virtuel EVE-NG.

        Les switches virtuels Aruba AOS-CX sur EVE-NG ont seulement 9 ports réseau.
        Convention :
        - Ports 1/1/1 à 1/1/6 : Downlinks/Access (devices, autres switches)
        - Ports 1/1/7 à 1/1/9 : Uplinks (vers spines, réseau externe)

        @param switch_name Nom du switch
        @param port Port physique (ex: "1/1/47")
        @return Port virtuel remappé (ex: "1/1/8")
        """
        # Extraire le numéro de port
        match = re.match(r'(\d+/\d+/)(\d+)', port)
        if not match:
            # Format non standard (ex: Te1/1/3), on le garde tel quel
            return port

        prefix = match.group(1)  # "1/1/"
        port_num = int(match.group(2))  # 47

        # Si le port est déjà dans la plage 1-9, pas de remapping
        if port_num <= 9:
            return port

        # Appliquer le remapping si disponible
        if port in self.PORT_MAPPING:
            new_port = self.PORT_MAPPING[port]
            self.port_remapping_applied[(switch_name, port)] = new_port
            return new_port

        # Port > 9 mais pas dans le mapping : WARNING
        # On va le mapper automatiquement sur les ports disponibles
        # mais on signalera le problème plus tard
        return port

    def _add_switch(self, switch_name: str) -> str:
        """
        Ajoute un switch en normalisant son nom (gestion de la casse).

        @param switch_name Nom du switch à ajouter
        @return Nom canonique du switch
        """
        lower_name = switch_name.lower()
        if lower_name not in self.switch_name_map:
            # Premier switch avec ce nom (ignorer la casse), on le garde
            self.switch_name_map[lower_name] = switch_name
            self.switches.add(switch_name)
            return switch_name
        else:
            # On utilise le nom canonique déjà enregistré
            return self.switch_name_map[lower_name]

    def _parse_detailed_neighbors(self, content: str, local_switch: str) -> None:
        """
        Parse les informations détaillées des voisins LLDP.

        Format attendu:
        Port                           : 1/1/1
        Neighbor System-Name           : SWB-CHE-LAB-1
        Neighbor Chassis-ID            : ec:67:94:6a:2b:00
        Neighbor Management-Address    : 172.18.0.1
        Neighbor Port-ID               : 1/1/47
        """
        # Split par les séparateurs de blocs
        blocks = re.split(r'-{20,}', content)

        for block in blocks:
            # Extraire les informations du bloc
            port_match = re.search(r'^Port\s+:\s+(\S+)', block, re.MULTILINE)
            neighbor_name_match = re.search(r'Neighbor System-Name\s+:\s+(.+)', block)
            neighbor_port_match = re.search(r'Neighbor Port-ID\s+:\s+(\S+)', block)
            chassis_id_match = re.search(r'Neighbor Chassis-ID\s+:\s+(\S+)', block)
            mgmt_addr_match = re.search(r'Neighbor Management-Address\s+:\s+([0-9.]+)', block)

            if not (port_match and neighbor_name_match and neighbor_port_match):
                continue

            local_port = port_match.group(1)
            neighbor_name = neighbor_name_match.group(1).strip()
            neighbor_port = neighbor_port_match.group(1).strip()

            # Ignorer les connexions mgmt et les équipements non-switch
            if local_port == 'mgmt' or neighbor_name in ['6300', 'GS1350']:
                continue

            # Normaliser les noms des switches
            local_switch_canonical = self._add_switch(local_switch)
            neighbor_name_canonical = self._add_switch(neighbor_name)

            # REMAPPER LES PORTS pour compatibilité EVE-NG (9 ports max)
            local_port_remapped = self._remap_port(local_switch_canonical, local_port)
            neighbor_port_remapped = self._remap_port(neighbor_name_canonical, neighbor_port)

            # Afficher le remapping si appliqué
            remap_info = ""
            if local_port != local_port_remapped:
                remap_info += f" (local: {local_port}->{local_port_remapped})"
            if neighbor_port != neighbor_port_remapped:
                remap_info += f" (remote: {neighbor_port}->{neighbor_port_remapped})"

            # Stocker la MAC et l'IP si disponibles
            if chassis_id_match:
                self.switch_macs[neighbor_name_canonical] = chassis_id_match.group(1)
            if mgmt_addr_match:
                self.switch_ips[neighbor_name_canonical] = mgmt_addr_match.group(1)

            # Ajouter la connexion avec ports remappés
            connection = (local_switch_canonical, local_port_remapped, neighbor_name_canonical, neighbor_port_remapped)
            self.connections.append(connection)

            print(f"  Connexion: {local_switch_canonical}:{local_port_remapped} <-> {neighbor_name_canonical}:{neighbor_port_remapped}{remap_info}")

    def normalize_connections(self) -> List[Tuple[str, str, str, str]]:
        """
        Normalise les connexions pour éviter les doublons bidirectionnels.

        Si on a A:1 -> B:2 et B:2 -> A:1, on ne garde qu'une seule connexion.

        @return Liste unique de connexions normalisées
        """
        unique_connections = set()

        for sw1, port1, sw2, port2 in self.connections:
            # Créer une version normalisée (ordre alphabétique)
            if (sw1, port1) < (sw2, port2):
                unique_connections.add((sw1, port1, sw2, port2))
            else:
                unique_connections.add((sw2, port2, sw1, port1))

        return sorted(unique_connections)

    def validate_port_limits(self, connections: List[Tuple[str, str, str, str]]) -> Dict[str, List[str]]:
        """
        Valide que chaque switch ne dépasse pas la limite de 9 ports réseau.

        LIMITATION EVE-NG: Les switches virtuels Aruba AOS-CX ont seulement:
        - 1 port management (mgmt)
        - 9 ports réseau (1/1/1 à 1/1/9)

        @param connections Liste des connexions normalisées
        @return Dictionnaire {switch_name: [liste_des_ports_utilisés]}
        """
        port_usage = defaultdict(set)

        # Compter les ports utilisés par switch
        for sw1, port1, sw2, port2 in connections:
            port_usage[sw1].add(port1)
            port_usage[sw2].add(port2)

        # Convertir en dict avec listes triées
        port_usage_sorted = {
            switch: sorted(ports)
            for switch, ports in port_usage.items()
        }

        return port_usage_sorted

    def print_remapping_report(self) -> None:
        """Affiche un rapport des ports remappés."""
        if not self.port_remapping_applied:
            return

        print(f"\n{'='*60}")
        print("Remapping des ports effectué (Physical -> Virtual)")
        print(f"{'='*60}\n")

        # Grouper par switch
        remapping_by_switch = defaultdict(list)
        for (switch, old_port), new_port in self.port_remapping_applied.items():
            remapping_by_switch[switch].append((old_port, new_port))

        for switch in sorted(remapping_by_switch.keys()):
            print(f"{switch}:")
            for old_port, new_port in sorted(remapping_by_switch[switch]):
                print(f"   {old_port} -> {new_port}")
            print()

        print(f"{'='*60}\n")

    def check_port_violations(self, port_usage: Dict[str, List[str]]) -> bool:
        """
        Vérifie si des switches dépassent la limite de 9 ports réseau.

        @param port_usage Dictionnaire de l'utilisation des ports par switch
        @return True si tout est OK, False si des violations sont détectées
        """
        MAX_NETWORK_PORTS = 9
        has_violations = False

        print(f"\n{'='*60}")
        print("Validation des limites de ports EVE-NG")
        print(f"{'='*60}")
        print(f"LIMITATION: Max {MAX_NETWORK_PORTS} ports reseau par switch virtuel")
        print(f"{'='*60}\n")

        violations = []
        for switch, ports in sorted(port_usage.items()):
            port_count = len(ports)
            status = "[OK]" if port_count <= MAX_NETWORK_PORTS else "[ERREUR]"

            if port_count <= MAX_NETWORK_PORTS:
                print(f"{status} {switch}: {port_count}/{MAX_NETWORK_PORTS} ports")
            else:
                print(f"{status} {switch}: {port_count}/{MAX_NETWORK_PORTS} ports - DEPASSEMENT")
                violations.append((switch, port_count, ports))
                has_violations = True

        if has_violations:
            print(f"\n{'='*60}")
            print("AVERTISSEMENT: Limites depassees")
            print(f"{'='*60}\n")
            print("Les switches suivants depassent la limite de 9 ports:\n")

            for switch, count, ports in violations:
                print(f"  {switch}: {count} ports utilises")
                print(f"     Ports: {', '.join(ports)}")
                print()

            print("SOLUTIONS POSSIBLES:")
            print("  1. Réduire le nombre de connexions par switch")
            print("  2. Restructurer la topologie (ajouter des switches intermédiaires)")
            print("  3. Utiliser des LAG/LACP pour agréger plusieurs liens")
            print("  4. Certains ports peuvent ne pas être critiques (à supprimer)")
            print(f"\n{'='*60}\n")

        return not has_violations


class UNLGenerator:
    """Génère un fichier UNL (EVE-NG) depuis une topologie parsée."""

    # Configuration par défaut des nodes Aruba CX
    DEFAULT_NODE_CONFIG = {
        'type': 'qemu',
        'template': 'arubacx',
        'image': 'arubacx-10.15_1030',
        'console': 'telnet',
        'cpu': '2',
        'cpulimit': '0',
        'ram': '4096',
        'ethernet': '10',
        'qemu_options': '-machine type=pc-1.0,accel=kvm -serial mon:stdio -nographic -no-user-config -nodefaults -rtc base=utc',
        'qemu_version': '2.4.0',
        'qemu_arch': 'x86_64',
        'qemu_nic': 'virtio-net-pci',
        'delay': '0',
        'sat': '-1',
        'icon': 'Switch-2D-L2-Aruba-S.svg',
        'config': '0',
        'shutdown': '1'
    }

    def __init__(self, lab_name: str = "LLDP-Topology", configs_dir: Optional[str] = None):
        self.lab_name = lab_name
        self.configs_dir = configs_dir
        self.nodes = {}  # node_id -> node_info
        self.networks = {}  # network_id -> network_info
        self.node_id_counter = 1
        self.network_id_counter = 1
        self.config_id_counter = 1
        self.switch_to_node_id = {}  # switch_name -> node_id
        self.node_interfaces = defaultdict(lambda: defaultdict(dict))  # node_id -> interface_id -> {name, network_id}
        self.node_configs = {}  # node_id -> config_id
        self.configs = {}  # config_id -> base64_content

    def _load_config_for_switch(self, switch_name: str) -> Optional[str]:
        """
        Charge et encode en base64 le fichier de configuration d'un switch.

        @param switch_name Nom du switch
        @return Contenu base64 de la config, ou None si non trouvé
        """
        if not self.configs_dir:
            return None

        # Chercher le fichier de config (plusieurs formats possibles)
        config_path = Path(self.configs_dir)
        possible_names = [
            f"{switch_name}.conf",
            f"{switch_name}.cfg",
            f"{switch_name}.txt",
            switch_name,  # Sans extension
        ]

        for name in possible_names:
            config_file = config_path / name
            if config_file.exists():
                print(f"  [OK] Config trouvee: {config_file.name}")
                try:
                    with open(config_file, 'r', encoding='utf-8') as f:
                        content = f.read()

                    # Encoder en base64
                    base64_content = base64.b64encode(content.encode('utf-8')).decode('ascii')
                    return base64_content

                except Exception as e:
                    print(f"  Erreur lors de la lecture de {config_file.name}: {e}")
                    return None

        print(f"  Aucune config trouvee pour {switch_name}")
        return None

    def generate_unl(self, parser: LLDPParser, output_file: str) -> None:
        """
        Génère le fichier UNL complet.

        @param parser LLDPParser contenant la topologie
        @param output_file Chemin du fichier UNL à créer
        """
        print(f"\n{'='*60}")
        print("Génération du fichier UNL...")
        print(f"{'='*60}\n")

        # Normaliser les connexions
        connections = parser.normalize_connections()

        # Afficher le rapport de remapping des ports
        parser.print_remapping_report()

        # VALIDATION CRITIQUE: Vérifier les limites de ports EVE-NG (APRÈS remapping)
        port_usage = parser.validate_port_limits(connections)
        validation_ok = parser.check_port_violations(port_usage)

        if not validation_ok:
            print("\nAVERTISSEMENT: La topologie generee peut ne pas fonctionner correctement")
            print("sur EVE-NG en raison de depassements de limites de ports.\n")
            response = input("Voulez-vous continuer la generation malgre tout ? (o/n): ").strip().lower()
            if response != 'o':
                print("\nGeneration annulee par l'utilisateur.")
                print("Veuillez ajuster votre topologie pour respecter la limite de 9 ports/switch.\n")
                return

        # Créer les nodes pour chaque switch
        self._create_nodes(parser.switches)

        # Créer les networks et les connexions
        self._create_networks_and_connections(connections)

        # Générer le XML
        xml_content = self._generate_xml()

        # Sauvegarder le fichier
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(xml_content)

        print(f"\n{'='*60}")
        print(f"[OK] Fichier UNL genere avec succes")
        print(f"Fichier : {output_file}")
        print(f"Nodes   : {len(self.nodes)}")
        print(f"Links   : {len(self.networks)}")
        print(f"{'='*60}\n")

    def _create_nodes(self, switches: Set[str]) -> None:
        """Crée les nodes pour chaque switch."""
        print("Création des nodes...")
        if self.configs_dir:
            print(f"Chargement des configs depuis: {self.configs_dir}\n")

        # Position initiale et espacement
        x_start, y_start = 100, 100
        x_spacing, y_spacing = 200, 200
        nodes_per_row = 4

        for idx, switch_name in enumerate(sorted(switches)):
            node_id = self.node_id_counter
            self.switch_to_node_id[switch_name] = node_id

            # Calculer la position
            row = idx // nodes_per_row
            col = idx % nodes_per_row
            x_pos = x_start + col * x_spacing
            y_pos = y_start + row * y_spacing

            # Générer une MAC unique pour le node
            mac_suffix = f"{node_id:02x}:00:00"
            firstmac = f"50:03:00:{mac_suffix}"

            # Charger la configuration si disponible
            config_b64 = self._load_config_for_switch(switch_name)
            config_attr = '0'  # Par défaut, pas de config

            if config_b64:
                config_id = self.config_id_counter
                self.configs[config_id] = config_b64
                self.node_configs[node_id] = config_id
                config_attr = '1'  # Indiquer qu'une config est présente
                self.config_id_counter += 1

            # Créer le node
            self.nodes[node_id] = {
                'id': str(node_id),
                'name': switch_name,
                'left': str(x_pos),
                'top': str(y_pos),
                'firstmac': firstmac,
                'uuid': self._generate_uuid(node_id),
                'config': config_attr,
                **{k: v for k, v in self.DEFAULT_NODE_CONFIG.items() if k != 'config'}
            }

            config_status = f"[config: {config_attr}]" if config_b64 else ""
            print(f"  Node {node_id}: {switch_name} @ ({x_pos}, {y_pos}) {config_status}")
            self.node_id_counter += 1

    def _create_networks_and_connections(self, connections: List[Tuple[str, str, str, str]]) -> None:
        """Crée les networks et assigne les interfaces."""
        print("\nCréation des liens...")

        for sw1, port1, sw2, port2 in connections:
            network_id = self.network_id_counter
            node1_id = self.switch_to_node_id[sw1]
            node2_id = self.switch_to_node_id[sw2]

            # Créer le network
            self.networks[network_id] = {
                'id': str(network_id),
                'smart': '0',
                'vlan8021ad': '0',
                'type': 'bridge',
                'name': f'Net-{sw1}-{port1}',
                'left': '300',
                'top': '300',
                'style': 'Solid',
                'linkstyle': 'Straight',
                'color': '',
                'label': '',
                'visibility': '0',
                'icon': 'lan.png'
            }

            # Déterminer l'interface ID depuis le nom du port (ex: 1/1/8 -> interface 8)
            iface1_id = self._extract_interface_id(port1)
            iface2_id = self._extract_interface_id(port2)

            # Assigner les interfaces aux nodes
            self.node_interfaces[node1_id][iface1_id] = {
                'id': str(iface1_id),
                'name': port1,
                'type': 'ethernet',
                'network_id': str(network_id)
            }

            self.node_interfaces[node2_id][iface2_id] = {
                'id': str(iface2_id),
                'name': port2,
                'type': 'ethernet',
                'network_id': str(network_id)
            }

            print(f"  Link {network_id}: {sw1}:{port1} <-> {sw2}:{port2}")
            self.network_id_counter += 1

    def _extract_interface_id(self, port_name: str) -> int:
        """
        Extrait l'ID d'interface depuis le nom du port.
        Ex: 1/1/8 -> 8, 1/1/47 -> 47
        """
        match = re.search(r'/(\d+)$', port_name)
        if match:
            return int(match.group(1))
        return 1  # Par défaut

    def _generate_xml(self) -> str:
        """Génère le contenu XML du fichier UNL."""
        # Créer l'élément racine
        lab = ET.Element('lab', {
            'name': self.lab_name,
            'version': '1',
            'scripttimeout': '300',
            'countdown': '0',
            'linkwidth': '2',
            'lock': '0',
            'grid': '1',
            'sat': '-1'
        })

        topology = ET.SubElement(lab, 'topology')
        nodes_elem = ET.SubElement(topology, 'nodes')

        # Ajouter les nodes
        for node_id in sorted(self.nodes.keys()):
            node_info = self.nodes[node_id]
            node_elem = ET.SubElement(nodes_elem, 'node', {
                k: v for k, v in node_info.items() if k != 'interfaces'
            })

            # Ajouter les interfaces
            for iface_id in sorted(self.node_interfaces[node_id].keys()):
                iface_info = self.node_interfaces[node_id][iface_id]
                ET.SubElement(node_elem, 'interface', {
                    'id': iface_info['id'],
                    'name': iface_info['name'],
                    'type': iface_info['type'],
                    'network_id': iface_info['network_id'],
                    'vid': '1',
                    'labelpos': '0.5',
                    'stub': '0',
                    'width': '2',
                    'curviness': '10',
                    'beziercurviness': '150',
                    'round': '0',
                    'midpoint': '0.5',
                    'srcpos': '0.15',
                    'dstpos': '0.85'
                })

        # Ajouter les networks
        networks_elem = ET.SubElement(topology, 'networks')
        for network_id in sorted(self.networks.keys()):
            network_info = self.networks[network_id]
            ET.SubElement(networks_elem, 'network', network_info)

        # Ajouter les configurations si présentes
        if self.configs:
            objects_elem = ET.SubElement(lab, 'objects')
            configs_elem = ET.SubElement(objects_elem, 'configs')

            # Ajouter chaque config encodée en base64
            for config_id in sorted(self.configs.keys()):
                config_elem = ET.SubElement(configs_elem, 'config', {'id': str(config_id)})
                config_elem.text = self.configs[config_id]

        # Convertir en string avec indentation
        xml_string = ET.tostring(lab, encoding='unicode')
        dom = minidom.parseString(xml_string)
        pretty_xml = dom.toprettyxml(indent='  ')

        # Nettoyer les lignes vides en trop
        lines = [line for line in pretty_xml.split('\n') if line.strip()]
        return '\n'.join(lines)

    def _generate_uuid(self, node_id: int) -> str:
        """Génère un UUID fictif pour un node."""
        return f"00000000-0000-0000-0000-{node_id:012d}"


def find_lldp_files(directory: str) -> List[str]:
    """
    Trouve tous les fichiers LLDP dans un répertoire.

    @param directory Répertoire à scanner
    @return Liste des chemins vers les fichiers LLDP
    """
    lldp_files = []

    if os.path.isfile(directory):
        # Si c'est un fichier unique
        if 'lldp' in directory.lower():
            lldp_files.append(directory)
    else:
        # Scanner le répertoire
        for root, _, files in os.walk(directory):
            for filename in files:
                if 'lldp' in filename.lower() and filename.endswith('.conf'):
                    lldp_files.append(os.path.join(root, filename))

    return sorted(lldp_files)


def main():
    """Point d'entrée principal du script."""
    print("="*60)
    print("=== Générateur UNL depuis LLDP ===")
    print("="*60)
    print()

    # Vérifier les arguments
    if len(sys.argv) < 2:
        print("Usage: python LLDPToUNL.py <dossier_lldp> [fichier_sortie.unl] [dossier_configs]")
        print()
        print("Arguments:")
        print("  <dossier_lldp>      : Dossier contenant les fichiers LLDP (requis)")
        print("  [fichier_sortie.unl]: Fichier UNL à générer (optionnel)")
        print("  [dossier_configs]   : Dossier contenant les configs des switches (optionnel)")
        print()
        print("Si le fichier de sortie n'est pas spécifié, le fichier sera créé dans:")
        print("  python/output/output_topology.unl")
        print()
        print("Exemples:")
        print("  # Sans configs")
        print("  python LLDPToUNL.py \"references/aos-cx lab/\"")
        print()
        print("  # Avec fichier de sortie personnalisé")
        print("  python LLDPToUNL.py \"references/aos-cx lab/\" ma_topologie.unl")
        print()
        print("  # Avec configs embarquées en base64")
        print("  python LLDPToUNL.py \"references/aos-cx lab/\" topology.unl python/output/")
        print()
        sys.exit(1)

    input_path = sys.argv[1]

    # Définir le fichier de sortie par défaut dans le dossier output/
    if len(sys.argv) > 2:
        output_file = sys.argv[2]
    else:
        # Créer le dossier output s'il n'existe pas
        output_dir = os.path.join(os.path.dirname(__file__), "output")
        os.makedirs(output_dir, exist_ok=True)
        output_file = os.path.join(output_dir, "output_topology.unl")

    # Récupérer le dossier de configs si fourni
    configs_dir = sys.argv[3] if len(sys.argv) > 3 else None

    # Trouver les fichiers LLDP
    print(f"Recherche des fichiers LLDP dans : {input_path}\n")
    lldp_files = find_lldp_files(input_path)

    if not lldp_files:
        print("Aucun fichier LLDP trouve.")
        sys.exit(1)

    print(f"[OK] {len(lldp_files)} fichier(s) LLDP trouve(s):\n")
    for f in lldp_files:
        print(f"  - {os.path.basename(f)}")

    print(f"\n{'='*60}")
    print("Analyse des fichiers LLDP...")
    print(f"{'='*60}\n")

    # Parser tous les fichiers LLDP
    parser = LLDPParser()
    for lldp_file in lldp_files:
        print(f"Parsing: {os.path.basename(lldp_file)}")
        parser.parse_lldp_file(lldp_file)

    print(f"\n[OK] Topologie decouverte:")
    print(f"  - Switches   : {len(parser.switches)}")
    print(f"  - Connexions : {len(parser.normalize_connections())}")

    # Générer le fichier UNL
    if configs_dir:
        print(f"  - Configs    : {configs_dir}")
    generator = UNLGenerator(lab_name="LLDP-Topology", configs_dir=configs_dir)
    generator.generate_unl(parser, output_file)


if __name__ == "__main__":
    main()
