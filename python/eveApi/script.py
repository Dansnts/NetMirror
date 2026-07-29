import json
import os
import subprocess
import sys
from pathlib import Path

from eve_ng_api import EveNgAPI

SECRETS_FILE = Path(__file__).parent / "secrets.enc.yaml"
PROJECT_AGE_KEY = Path(__file__).parent.parent.parent / ".sops" / "age-key.txt"
LAB_PATH = "Arista%20DC.unl"  # Adjust this if needed


def load_secrets():
    """Decrypt base_url/username/password via SOPS (see docs/EVE_API_SECRETS.md)."""
    env = os.environ.copy()
    if "SOPS_AGE_KEY_FILE" not in env and PROJECT_AGE_KEY.exists():
        env["SOPS_AGE_KEY_FILE"] = str(PROJECT_AGE_KEY)

    try:
        result = subprocess.run(
            ["sops", "--decrypt", "--output-type", "json", str(SECRETS_FILE)],
            capture_output=True, text=True, check=True, env=env
        )
    except FileNotFoundError:
        sys.exit("Erreur: 'sops' introuvable. Voir docs/EVE_API_SECRETS.md pour l'installation.")
    except subprocess.CalledProcessError as e:
        sys.exit(f"Erreur dechiffrement de {SECRETS_FILE}: {e.stderr}")

    return json.loads(result.stdout)


def main():
    secrets = load_secrets()
    eve = EveNgAPI(secrets["base_url"], secrets["username"], secrets["password"], verify_ssl=False)
    eve.login()
    print("[+] Connected to EVE-NG")

    while True:
        print("\n=== EVE-NG MENU ===")
        print("1. Show lab info")
        print("2. List nodes in lab")
        print("3. Show node details")
        print("4. Start node")
        print("5. Stop node")
        print("6. Import to YAML")
        print("0. Exit")
        choice = input("Choose option: ")

        if choice == "1":
            lab = eve.get_lab(LAB_PATH)
            print(f"Lab: {lab.get('name')} (path={LAB_PATH})")

        elif choice == "2":
            nodes = eve.get_lab_nodes(LAB_PATH)
            for nid, ninfo in nodes.items():
                print(f"[{nid}] {ninfo['name']} (status={ninfo['status']}, type={ninfo['type']})")

        elif choice == "3":
            node_id = input("Enter node ID: ")
            node = eve.get_node(LAB_PATH, node_id)
            for k, v in node.items():
                print(f"{k}: {v}")

        elif choice == "4":
            node_id = input("Enter node ID to start: ")
            result = eve.start_node(LAB_PATH, node_id)
            print(result)

        elif choice == "5":
            node_id = input("Enter node ID to stop: ")
            result = eve.stop_node(LAB_PATH, node_id)
            print(result)

        elif choice == "6":
            print("\n[+] Fetching labs from EVE-NG...")
            labs = eve.list_labs()
            if not labs:
                print("[-] No labs found on the server.")
                continue

            print("\n=== AVAILABLE LABS ===")
            lab_paths = list(labs.keys())
            for i, path in enumerate(lab_paths, 1):
                print(f"{i}. {labs[path]['name']}  ({path})")

            try:
                choice_idx = int(input("\nSelect lab number: "))
                lab_path = lab_paths[choice_idx - 1]
            except (ValueError, IndexError):
                print("[-] Invalid selection.")
                continue

            filename = input("Enter file name (default: config.yaml): ") or "config.yaml"
            result = eve.export_config(lab_path, filename)
            print(result)

        elif choice == "0":
            eve.logout()
            print("[+] Logged out. Bye!")
            break

        else:
            print("[-] Invalid option, try again.")

if __name__ == "__main__":
    main()
