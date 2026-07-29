#!/usr/bin/env python3
"""LLDPToUNL - Genere fichier UNL EVE-NG depuis fichiers LLDP Aruba AOS-CX."""

import os
import sys
import re
import base64
from pathlib import Path
from collections import defaultdict
from xml.etree import ElementTree as ET
from xml.dom import minidom

# Remapping ports physiques -> virtuels (limite 9 ports)
PORT_MAP = {
    "1/1/47": "1/1/8",
    "1/1/48": "1/1/9",
    "1/1/49": "1/1/7"
}

# Config par defaut des nodes EVE-NG
NODE_CFG = {
    'type': 'qemu',
    'template': 'arubacx',
    'image': 'arubacx-10.15_1030',
    'console': 'telnet',
    'cpu': '2',
    'cpulimit': '0',
    'ram': '4096',
    'ethernet': '10',
    'delay': '0',
    'sat': '-1',
    'icon': 'Switch-2D-L2-Aruba-S.svg',
    'shutdown': '1',
    'qemu_version': '2.4.0',
    'qemu_arch': 'x86_64',
    'qemu_nic': 'virtio-net-pci',
    'qemu_options': '-machine type=pc-1.0,accel=kvm -serial mon:stdio -nographic -no-user-config -nodefaults -rtc base=utc'
}


class LLDPToUNL:
    """Parseur LLDP et generateur UNL."""

    def __init__(self, configs_dir=None):
        self.connections = []
        self.switches = set()
        self.switch_map = {}
        self.configs_dir = configs_dir
        self.remapped = {}

    def remap_port(self, sw, port):
        """Remappe un port physique vers virtuel si necessaire."""
        m = re.match(r'(\d+/\d+/)(\d+)', port)
        if m:
            if int(m.group(2)) <= 9:
                return port
            if port in PORT_MAP:
                self.remapped[(sw, port)] = PORT_MAP[port]
                return PORT_MAP[port]
        return port

    def add_switch(self, name):
        """Ajoute un switch (normalise la casse)."""
        low = name.lower()
        if low not in self.switch_map:
            self.switch_map[low] = name
            self.switches.add(name)
        return self.switch_map[low]

    def parse_file(self, filepath):
        """Parse un fichier LLDP et extrait les connexions."""
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        m = re.search(r'lldp-(.+)\.conf', os.path.basename(filepath))
        if not m:
            return

        local_sw = self.add_switch(m.group(1))

        # Split par separateur LLDP
        for block in re.split(r'-{20,}', content):
            port_m = re.search(r'^Port\s+:\s+(\S+)', block, re.MULTILINE)
            name_m = re.search(r'Neighbor System-Name\s+:\s+(.+)', block)
            nport_m = re.search(r'Neighbor Port-ID\s+:\s+(\S+)', block)

            if not (port_m and name_m and nport_m):
                continue

            local_port = port_m.group(1)
            neighbor = name_m.group(1).strip()
            neighbor_port = nport_m.group(1).strip()

            # Ignorer mgmt et non-Aruba
            if local_port == 'mgmt' or neighbor in ['6300', 'GS1350']:
                continue

            neighbor = self.add_switch(neighbor)
            lp = self.remap_port(local_sw, local_port)
            np = self.remap_port(neighbor, neighbor_port)
            self.connections.append((local_sw, lp, neighbor, np))

    def normalize_connections(self):
        """Deduplique les connexions bidirectionnelles."""
        unique = set()

        for s1, p1, s2, p2 in self.connections:
            if (s1, p1) < (s2, p2):
                unique.add((s1, p1, s2, p2))
            else:
                unique.add((s2, p2, s1, p1))

        return sorted(unique)

    def validate_ports(self, connections):
        """Verifie la limite de 9 ports par switch."""
        usage = defaultdict(set)

        for s1, p1, s2, p2 in connections:
            usage[s1].add(p1)
            usage[s2].add(p2)

        violations = []
        for s, p in usage.items():
            if len(p) > 9:
                violations.append((s, len(p), p))

        if violations:
            print("\n[ERREUR] Switches depassant 9 ports:")
            for s, c, p in violations:
                print(f"  {s}: {c} ports ({', '.join(sorted(p))})")
            return False

        return True

    def load_config(self, name):
        """Charge et encode une config en base64."""
        if not self.configs_dir:
            return None

        for ext in ['.conf', '.cfg', '.txt', '']:
            p = Path(self.configs_dir) / f"{name}{ext}"
            if p.exists():
                try:
                    content = p.read_text(encoding='utf-8')
                    return base64.b64encode(content.encode()).decode()
                except OSError as e:
                    print(f"ATTENTION: lecture de {p} impossible ({e})")

        return None

    def generate_unl(self, output_file, lab_name="LLDP-Topology"):
        """Genere le fichier UNL avec topologie et configs."""
        connections = self.normalize_connections()
        print(f"\n[OK] {len(self.switches)} switches, {len(connections)} liens")

        # Afficher remapping
        if self.remapped:
            print("\nPort remapping:")
            for (sw, old), new in sorted(self.remapped.items()):
                print(f"  {sw}: {old} -> {new}")

        # Validation
        if not self.validate_ports(connections):
            response = input("\nContinuer malgre les erreurs? (o/n): ")
            if response.lower() != 'o':
                return

        # Creation des nodes
        nodes = {}
        configs = {}
        node_map = {}

        for i, sw in enumerate(sorted(self.switches), 1):
            node_map[sw] = i
            cfg_b64 = self.load_config(sw)

            if cfg_b64:
                configs[i] = cfg_b64

            nodes[i] = {
                'id': str(i),
                'name': sw,
                'left': str(100 + (i - 1) % 4 * 200),
                'top': str(100 + (i - 1) // 4 * 200),
                'firstmac': f"50:03:00:{i:02x}:00:00",
                'uuid': f"00000000-0000-0000-0000-{i:012d}",
                'config': '1' if cfg_b64 else '0',
                **NODE_CFG
            }

        # Creation des networks (liens)
        networks = {}
        interfaces = defaultdict(dict)

        iface_attrs = {
            'type': 'ethernet',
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
        }

        for i, (s1, p1, s2, p2) in enumerate(connections, 1):
            networks[i] = {
                'id': str(i),
                'type': 'bridge',
                'name': f'Net-{s1}-{p1}',
                'left': '300',
                'top': '300',
                'smart': '0',
                'vlan8021ad': '0',
                'style': 'Solid',
                'linkstyle': 'Straight',
                'color': '',
                'label': '',
                'visibility': '0',
                'icon': 'lan.png'
            }

            for sw, port in [(s1, p1), (s2, p2)]:
                m = re.search(r'/(\d+)$', port)
                iface_id = int(m.group(1)) if m else 1

                interfaces[node_map[sw]][iface_id] = {
                    'id': str(iface_id),
                    'name': port,
                    'network_id': str(i),
                    **iface_attrs
                }

        # Generation XML
        lab = ET.Element('lab', {
            'name': lab_name,
            'version': '1',
            'scripttimeout': '300',
            'countdown': '0',
            'linkwidth': '2',
            'lock': '0',
            'grid': '1',
            'sat': '-1'
        })

        topo = ET.SubElement(lab, 'topology')

        # Nodes
        nodes_el = ET.SubElement(topo, 'nodes')
        for nid in sorted(nodes):
            node_el = ET.SubElement(nodes_el, 'node', nodes[nid])
            for iid in sorted(interfaces[nid]):
                ET.SubElement(node_el, 'interface', interfaces[nid][iid])

        # Networks
        networks_el = ET.SubElement(topo, 'networks')
        for nid in sorted(networks):
            ET.SubElement(networks_el, 'network', networks[nid])

        # Configs
        if configs:
            objs = ET.SubElement(lab, 'objects')
            cfgs = ET.SubElement(objs, 'configs')
            for cid in sorted(configs):
                c = ET.SubElement(cfgs, 'config', {'id': str(cid)})
                c.text = configs[cid]

        # Ecriture fichier
        xml_str = ET.tostring(lab, encoding='unicode')
        pretty = minidom.parseString(xml_str).toprettyxml(indent='  ')
        xml = '\n'.join(l for l in pretty.split('\n') if l.strip())

        Path(output_file).write_text(xml, encoding='utf-8')
        print(f"\n[OK] Fichier genere: {output_file}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python LLDPToUNL.py <lldp_dir> [output.unl] [configs_dir]")
        sys.exit(1)

    lldp_path = sys.argv[1]
    output = sys.argv[2] if len(sys.argv) > 2 else "output.unl"
    configs = sys.argv[3] if len(sys.argv) > 3 else None

    # Collecter fichiers LLDP
    if os.path.isfile(lldp_path):
        files = [lldp_path]
    else:
        files = []
        for r, _, fs in os.walk(lldp_path):
            for f in fs:
                if 'lldp' in f.lower() and f.endswith('.conf'):
                    files.append(os.path.join(r, f))

    if not files:
        print("Aucun fichier LLDP trouve")
        sys.exit(1)

    print(f"[OK] {len(files)} fichier(s) LLDP")

    # Parser et generer
    parser = LLDPToUNL(configs)
    for f in files:
        parser.parse_file(f)

    parser.generate_unl(output)


if __name__ == "__main__":
    main()
