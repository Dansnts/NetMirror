#!/usr/bin/env python3
"""
Script P2V complet pour EVE-NG

Automatise le workflow complet:
1. Nettoie les configs physiques brutes (ArubaConfigCleaner.py)
2. Genere la topologie depuis LLDP (LLDPToUNL.py)
3. Embarque les configs nettoyees en base64 dans le fichier UNL
4. Produit un fichier UNL pret a importer dans EVE-NG

Usage:
    python3 P2V_Complete.py <dossier_input> [fichier_output.unl]

Structure requise du dossier input:
    input/
    |---- configs/              # Configs physiques brutes (non traitees)
    |   |---- SWB-CHE-LAB-1.conf
    |   |---- SWB-CHE-LAB-2.conf
    |   `---- ...
    `---- lldp/                 # Fichiers LLDP correspondants
        |---- lldp-SWB-CHE-LAB-1.conf    # Nom commun: SWB-CHE-LAB-1
        |---- lldp-SWB-CHE-LAB-2.conf    # Nom commun: SWB-CHE-LAB-2
        `---- ...

Note importante:
    Les noms de fichiers doivent correspondre:
    - Config brute: <NOM>.conf
    - Fichier LLDP: lldp-<NOM>.conf
    Le <NOM> doit etre identique (ex: SWB-CHE-LAB-1)

Exemple:
    python3 P2V_Complete.py data/lab1 lab1-ready.unl
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path
import tempfile
import zipfile


class P2VConverter:
    """Convertisseur Physical to Virtual."""

    def __init__(self, input_dir: str, output_unl: str):
        self.input_dir = Path(input_dir)
        self.output_unl = output_unl
        self.temp_dir = None

        self.configs_dir = self.input_dir / "configs"
        self.lldp_dir = self.input_dir / "lldp"

        if not self.input_dir.exists():
            raise ValueError(f"Dossier input introuvable: {self.input_dir}")

    def validate_input(self):
        """Valide la structure du dossier input."""
        print(f"\n{'='*60}")
        print("Validation du dossier input")
        print(f"{'='*60}\n")

        errors = []

        if not self.configs_dir.exists():
            errors.append(f"Dossier configs/ manquant: {self.configs_dir}")
        else:
            config_files = list(self.configs_dir.glob("*.conf"))
            if not config_files:
                errors.append("Aucun fichier .conf trouve dans configs/")
            else:
                print(f"[OK] {len(config_files)} fichier(s) de config trouve(s)")

        if not self.lldp_dir.exists():
            errors.append(f"Dossier lldp/ manquant: {self.lldp_dir}")
        else:
            lldp_files = list(self.lldp_dir.glob("lldp-*.conf"))
            if not lldp_files:
                errors.append("Aucun fichier lldp-*.conf trouve dans lldp/")
            else:
                print(f"[OK] {len(lldp_files)} fichier(s) LLDP trouve(s)")

        if errors:
            print(f"\n{'='*60}")
            print("ERREURS DE VALIDATION:")
            print(f"{'='*60}\n")
            for error in errors:
                print(f"  - {error}")
            print()
            return False

        print(f"\n[OK] Structure du dossier valide\n")
        return True

    def convert_configs(self):
        """Nettoie les configs physiques pour environnement virtuel."""
        print(f"\n{'='*60}")
        print("ETAPE 1/4: Nettoyage des configurations")
        print(f"{'='*60}\n")

        self.temp_dir = tempfile.mkdtemp(prefix="p2v_")
        converted_dir = Path(self.temp_dir) / "converted_configs"
        converted_dir.mkdir()

        script_dir = Path(__file__).parent
        cleaner_script = script_dir / "ArubaConfigCleaner.py"

        if not cleaner_script.exists():
            raise FileNotFoundError(f"Script ArubaConfigCleaner.py introuvable: {cleaner_script}")

        cmd = [
            sys.executable,
            str(cleaner_script),
            str(self.configs_dir),
            str(converted_dir)
        ]

        print(f"Commande: {' '.join(cmd)}\n")

        # Passer "o" automatiquement pour la confirmation
        result = subprocess.run(cmd, input="o\n", capture_output=False, text=True)

        if result.returncode != 0:
            raise RuntimeError("Erreur lors du nettoyage des configs")

        print(f"\n[OK] Configs nettoyees dans: {converted_dir}\n")
        return converted_dir

    def generate_unl(self, converted_configs_dir: Path):
        """Genere le fichier UNL avec topologie et configs."""
        print(f"\n{'='*60}")
        print("ETAPE 2/4: Generation du fichier UNL")
        print(f"{'='*60}\n")

        script_dir = Path(__file__).parent
        lldp_script = script_dir / "LLDPToUNL.py"

        if not lldp_script.exists():
            raise FileNotFoundError(f"Script LLDPToUNL.py introuvable: {lldp_script}")

        cmd = [
            sys.executable,
            str(lldp_script),
            str(self.lldp_dir),
            str(self.output_unl),
            str(converted_configs_dir)
        ]

        print(f"Commande: {' '.join(cmd)}\n")
        result = subprocess.run(cmd, capture_output=False, text=True)

        if result.returncode != 0:
            raise RuntimeError("Erreur lors de la generation du fichier UNL")

        print(f"\n[OK] Fichier UNL genere: {self.output_unl}\n")

    def create_zip(self):
        """Compresse le fichier UNL en ZIP pour import direct dans EVE-NG."""
        print(f"\n{'='*60}")
        print("ETAPE 3/4: Compression du fichier UNL")
        print(f"{'='*60}\n")

        unl_path = Path(self.output_unl)
        if not unl_path.exists():
            raise FileNotFoundError(f"Fichier UNL introuvable: {self.output_unl}")

        # Nom du fichier ZIP (meme nom que UNL mais avec .zip)
        zip_path = unl_path.with_suffix('.zip')

        # Creer le ZIP
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            zipf.write(unl_path, unl_path.name)

        zip_size_kb = zip_path.stat().st_size / 1024
        print(f"[OK] Fichier ZIP cree: {zip_path}")
        print(f"[OK] Taille: {zip_size_kb:.2f} KB\n")

        return zip_path

    def cleanup(self):
        """Nettoie les fichiers temporaires."""
        if self.temp_dir and os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
            print(f"[OK] Fichiers temporaires nettoyes\n")

    def run(self):
        """Execute le workflow complet."""
        print("="*60)
        print("=== Conversion P2V Complete ===")
        print("="*60)
        print(f"\nInput : {self.input_dir}")
        print(f"Output: {self.output_unl}")

        try:
            # Validation
            if not self.validate_input():
                print("Validation echouee. Corrigez les erreurs et reessayez.\n")
                sys.exit(1)

            # Etape 1: Nettoyage des configs
            converted_configs = self.convert_configs()

            # Etape 2: Generation du UNL
            self.generate_unl(converted_configs)

            # Etape 3: Compression ZIP
            zip_path = self.create_zip()

            # Etape 4: Resume
            print(f"\n{'='*60}")
            print("CONVERSION P2V TERMINEE AVEC SUCCES")
            print(f"{'='*60}\n")
            print(f"Fichiers generes:")
            print(f"  - UNL: {os.path.abspath(self.output_unl)}")
            print(f"  - ZIP: {os.path.abspath(zip_path)}")
            print()
            print("Import dans EVE-NG:")
            print("  1. Ouvrir EVE-NG")
            print("  2. Import -> Browse -> Selectionner le fichier .zip")
            print("  3. Demarrer les switches")
            print("  4. Les configs sont deja chargees")
            print(f"\n{'='*60}\n")

        except Exception as e:
            print(f"\n{'='*60}")
            print(f"ERREUR: {e}")
            print(f"{'='*60}\n")
            sys.exit(1)

        finally:
            self.cleanup()


def main():
    """Point d'entree du script."""
    if len(sys.argv) < 2:
        print(__doc__)
        print("\nERREUR: Dossier input manquant\n")
        sys.exit(1)

    input_dir = sys.argv[1]
    output_unl = sys.argv[2] if len(sys.argv) > 2 else "lab-ready.unl"

    converter = P2VConverter(input_dir, output_unl)
    converter.run()


if __name__ == "__main__":
    main()
