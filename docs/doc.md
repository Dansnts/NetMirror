# Documentation

## Eve-NG
### API
#### Overview

This tool provides a command-line interface (CLI) for interacting with an EVE-NG server via its REST API. It allows you to:

* Authenticate and manage sessions.
* List available labs.
* View lab and node information.
* Start and stop nodes.
* Export lab configurations to YAML.
* (Optional) Import configurations from YAML.

The tool consists of two main files:

* `eve_ng_api.py` → Contains the `EveNgAPI` class.
* `script.py` → CLI menu using the class above.

---

#### Configuration

Edit the top of `script.py` to set your environment:

```python
BASE_URL = "https://your-eveng-server"
USERNAME = "your-username"
PASSWORD = "your-password"
```

You can disable SSL verification if using self-signed certificates:

```python
eve = EveNgAPI(BASE_URL, USERNAME, PASSWORD, verify_ssl=False)
```

---

#### Running the Script

Run the main script from the terminal:

```bash
python script.py
```

After successful login, you'll see an interactive menu:

```
=== EVE-NG MENU ===
1. Show lab info
2. List nodes in lab
3. Show node details
4. Start node
5. Stop node
6. Export lab to YAML
7. Import from YAML
0. Exit
```

---

#### Listing Labs and Exporting Configuration

When choosing option `6`, the script:

1. Calls `/api/folders/` to list available labs.
2. Displays each `.unl` file as a selectable lab.
3. Prompts you for a YAML filename (default: `config.yaml`).
4. Exports the lab's structure and node info into YAML.

Example output:

```
[+] Fetching labs from EVE-NG...

=== AVAILABLE LABS ===
1. Arista DC  (Arista DC.unl)
2. test  (test.unl)

Select lab number: 1
Enter file name (default: config.yaml): arista.yaml
[+] Configuration exported to arista.yaml
```

---

#### Editing / Extending the Tool

You can extend functionality by editing `EveNgAPI`:

* Add new API calls (e.g., link management, capture files).
* Integrate `get_node_ips()` to attempt retrieving node IPs.
* Automate lab startup/shutdown sequences.

For example, to fetch node IPs (if supported):

```python
ips = eve.get_node_ips(lab_path, node_id)
print(ips)
```

---

#### Troubleshooting

* **HTTPS warnings:** Suppress them by adding:

  ```python
  import urllib3
  urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
  ```
* **404 errors:** Usually mean the endpoint isn't supported on your EVE-NG version.
* **Empty lab list:** Ensure your user owns labs in `/opt/unetlab/labs/`.

---

#### Summary

This Python client simplifies daily operations on an EVE-NG server by exposing its REST API through a friendly CLI. You can easily extend it to fit lab automation, reporting, or configuration management workflows.

