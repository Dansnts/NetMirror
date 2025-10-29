import requests
import yaml
import os

class EveNgAPIError(Exception):
    """Exception raised for EVE-NG API errors."""
    pass

class EveNgAPI:
    def __init__(self, base_url, username, password, verify_ssl=False):
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.verify_ssl = verify_ssl
        self.session = requests.Session()
        self.logged_in = False

    def _check_response(self, resp):
        """Check JSend-style response and raise EveNgAPIError if not success."""
        try:
            j = resp.json()
        except ValueError:
            raise EveNgAPIError(f"Invalid JSON response: {resp.text}")

        status = j.get("status")
        if status != "success":
            raise EveNgAPIError(
                f"API error (status={status}, code={j.get('code')}): {j.get('message')}"
            )
        return j

    def login(self):
        """Authenticate user and store session cookies."""
        url = f"{self.base_url}/api/auth/login"
        payload = {
            "username": self.username,
            "password": self.password,
            "html5": "0"
        }
        resp = self.session.post(url, json=payload, verify=self.verify_ssl)
        resp.raise_for_status()
        self._check_response(resp)
        self.logged_in = True

    def logout(self):
        """Logout from session."""
        url = f"{self.base_url}/api/auth/logout"
        resp = self.session.get(url, verify=self.verify_ssl)
        resp.raise_for_status()
        self._check_response(resp)
        self.logged_in = False

    def get_lab(self, lab_path):
        """Get metadata of a lab."""
        url = f"{self.base_url}/api/labs/{lab_path}"
        resp = self.session.get(url, verify=self.verify_ssl)
        resp.raise_for_status()
        return self._check_response(resp).get("data")

    def get_lab_nodes(self, lab_path):
        """List all nodes in a lab."""
        url = f"{self.base_url}/api/labs/{lab_path}/nodes"
        resp = self.session.get(url, verify=self.verify_ssl)
        resp.raise_for_status()
        return self._check_response(resp).get("data")

    def get_node(self, lab_path, node_id):
        """Get details of a specific node."""
        url = f"{self.base_url}/api/labs/{lab_path}/nodes/{node_id}"
        resp = self.session.get(url, verify=self.verify_ssl)
        resp.raise_for_status()
        return self._check_response(resp).get("data")

    def start_node(self, lab_path, node_id):
        """Start a node."""
        url = f"{self.base_url}/api/labs/{lab_path}/nodes/{node_id}/start"
        resp = self.session.get(url, verify=self.verify_ssl)
        resp.raise_for_status()
        return self._check_response(resp)

    def stop_node(self, lab_path, node_id):
        """Stop a node."""
        url = f"{self.base_url}/api/labs/{lab_path}/nodes/{node_id}/stop"
        resp = self.session.get(url, verify=self.verify_ssl)
        resp.raise_for_status()
        return self._check_response(resp)

    def export_config(self, lab_path, output_file="config.yaml"):
        """Export lab configuration (nodes + links) to a YAML file."""
        lab_data = self.get_lab(lab_path)
        nodes = self.get_lab_nodes(lab_path)

        config = {
            "lab": lab_data,
            "nodes": nodes
        }

        with open(output_file, "w", encoding="utf-8") as f:
            yaml.dump(config, f, sort_keys=False, allow_unicode=True)
        return f"[+] Configuration exported to {output_file}"

    def list_labs(self):
        """List all top-level labs (from /api/folders/)."""
        url = f"{self.base_url}/api/folders/"
        resp = self.session.get(url, verify=self.verify_ssl)
        resp.raise_for_status()
        data = self._check_response(resp).get("data", {})

        labs = {}
        for lab in data.get("labs", []):
            # Extract lab file name and path
            labs[lab["path"].lstrip("/")] = {"name": lab["file"].replace(".unl", "")}
        return labs

