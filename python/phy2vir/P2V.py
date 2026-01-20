#!/usr/bin/env python3
"""P2V - Convertit infrastructure physique Aruba AOS-CX vers EVE-NG."""

import os
import sys
import subprocess
import shutil
import tempfile
import zipfile
from pathlib import Path


class P2VConverter:
    """Orchestrateur du workflow P2V complet."""

    def __init__(self, input_dir, output_unl):
        self.input_dir = Path(input_dir)
        self.output_unl = output_unl
        self.configs_dir = self.input_dir / "configs"
        self.lldp_dir = self.input_dir / "lldp"
        self.temp_dir = None

        if not self.input_dir.exists():
            raise ValueError(f"Dossier introuvable: {self.input_dir}")

    def validate_input(self):
        """Verifie que configs/ et lldp/ existent avec fichiers."""
        print(f"\n{'='*60}")
        print("Validation du dossier input")
        print(f"{'='*60}\n")

        errors = []
        checks = [
            ("configs", self.configs_dir, "*.conf"),
            ("lldp", self.lldp_dir, "lldp-*.conf")
        ]

        for name, path, pattern in checks:
            if not path.exists():
                errors.append(f"Dossier {name}/ manquant")
            else:
                files = list(path.glob(pattern))
                if not files:
                    errors.append(f"Aucun fichier {pattern} dans {name}/")
                else:
                    print(f"[OK] {len(files)} fichier(s) {name}")

        if errors:
            print(f"\nERREURS:")
            for e in errors:
                print(f"  - {e}")
            return False

        print(f"\n[OK] Structure valide\n")
        return True

    def convert_configs(self):
        """Appelle ArubaConfigCleaner pour nettoyer les configs."""
        print(f"\n{'='*60}")
        print("ETAPE 1/4: Nettoyage des configurations")
        print(f"{'='*60}\n")

        self.temp_dir = tempfile.mkdtemp(prefix="p2v_")
        converted = Path(self.temp_dir) / "converted_configs"
        converted.mkdir()

        script = Path(__file__).parent / "ArubaConfigCleaner.py"
        if not script.exists():
            raise FileNotFoundError(f"Script introuvable: {script}")

        cmd = [sys.executable, str(script), str(self.configs_dir), str(converted)]
        print(f"Commande: {' '.join(cmd)}\n")

        result = subprocess.run(cmd, input="o\n", text=True)
        if result.returncode != 0:
            raise RuntimeError("Erreur nettoyage configs")

        print(f"\n[OK] Configs nettoyees: {converted}\n")
        return converted

    def generate_unl(self, converted_dir):
        """Appelle LLDPToUNL pour generer le fichier UNL."""
        print(f"\n{'='*60}")
        print("ETAPE 2/4: Generation du fichier UNL")
        print(f"{'='*60}\n")

        script = Path(__file__).parent / "LLDPToUNL.py"
        if not script.exists():
            raise FileNotFoundError(f"Script introuvable: {script}")

        cmd = [
            sys.executable,
            str(script),
            str(self.lldp_dir),
            str(self.output_unl),
            str(converted_dir)
        ]
        print(f"Commande: {' '.join(cmd)}\n")

        result = subprocess.run(cmd, text=True)
        if result.returncode != 0:
            raise RuntimeError("Erreur generation UNL")

        print(f"\n[OK] UNL genere: {self.output_unl}\n")

    def create_zip(self):
        """Compresse le UNL en ZIP pour import EVE-NG."""
        print(f"\n{'='*60}")
        print("ETAPE 3/4: Compression ZIP")
        print(f"{'='*60}\n")

        unl = Path(self.output_unl)
        if not unl.exists():
            raise FileNotFoundError(f"UNL introuvable: {self.output_unl}")

        zip_path = unl.with_suffix('.zip')
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
            z.write(unl, unl.name)

        size_kb = zip_path.stat().st_size / 1024
        print(f"[OK] ZIP: {zip_path} ({size_kb:.2f} KB)\n")
        return zip_path

    def cleanup(self):
        """Supprime les fichiers temporaires."""
        if self.temp_dir and os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
            print("[OK] Temporaires nettoyes\n")

    def run(self):
        """Execute le workflow complet: validation -> nettoyage -> UNL -> ZIP."""
        print(f"{'='*60}")
        print("=== Conversion P2V Complete ===")
        print(f"{'='*60}")
        print(f"\nInput: {self.input_dir}")
        print(f"Output: {self.output_unl}")

        try:
            if not self.validate_input():
                print("Validation echouee.")
                sys.exit(1)

            converted = self.convert_configs()
            self.generate_unl(converted)
            zip_path = self.create_zip()

            print(f"\n{'='*60}")
            print("CONVERSION P2V TERMINEE")
            print(f"{'='*60}\n")
            print(f"Fichiers:")
            print(f"  - UNL: {os.path.abspath(self.output_unl)}")
            print(f"  - ZIP: {os.path.abspath(zip_path)}")
            print(f"\nImport EVE-NG: Import -> Browse -> .zip -> Demarrer")
            print(f"{'='*60}\n")

        except Exception as e:
            print(f"\n{'='*60}")
            print(f"ERREUR: {e}")
            print(f"{'='*60}\n")
            sys.exit(1)

        finally:
            self.cleanup()


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 P2V.py <dossier_input> [output.unl]")
        sys.exit(1)

    input_dir = sys.argv[1]
    output_unl = sys.argv[2] if len(sys.argv) > 2 else "lab-ready.unl"

    converter = P2VConverter(input_dir, output_unl)
    converter.run()


if __name__ == "__main__":
    main()
