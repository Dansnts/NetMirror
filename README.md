## From Production Physical to Lab Virtual in one click

Student: **[Dani Faria Dos Santos](mailto:dani.fariadossantos@heig-vd.ch)**

[Project documentation](./docs)

Build an automation with Ansible, and maybe some Python scripts, to import topology and configuration of running physical Switch Fabric, adjust it and deploy the exact same topology and configuration into a virtualized environment. Virtual environment is based on a EVE-NG Cluster (4 nodes).

This automation should work with both Arista and Aruba Switches virtual appliance on EVE-NG.

Extra: load multiple version of

- Aruba AOS-CX 10.15.latest + 10.16.latest
- Arista EOS 4.29.10M + etc... (to be updated by HEIG IT)

Extra: Include Cisco CSR 1000V 17.x Gibraltar (or latest) in the list of node templates (virtual appliance).



## 1 Activities

- Ansible Input YAML file (can be create by an interactive Python script) contains a list of production devices (management IP, hostname and credentials) to fetch configuration and LLDP neighboring from.
  - One YAML file per P2V is used - pass as as parameter to Ansible playbook execution
- Gather running configuration and topology with LLDP from the above list of device.
  Store the output in a folder containing source configuration and all LLDP neighbors convert to YAML
- Translate configuration to match virtual appliance requirements. It is mainly interface name rewriting.
- Deploy topology on EVE-NG with API when the below are completed:
  - Generate ansible inventory to managed the topology. Devices are linked based on neighbor YAML file with interface names adjusted. Interfaces with neighbor device not listed in inventory are ignored (not connected).
  - Start topology and load initial config with ansible
  - Run sone base connectivity check (ex: valid LLDP neighbor list is identical)
- Work on extra if times allows it




## 2 Inspiration and references

- EVE-NG API - https://www.eve-ng.net/index.php/how-to-eve-ng-api/ 
- https://community.arubanetworks.com/discussion/downloading-aos-cx-eve-ng-compatible-image
- Aruba AOS-CX [download page](https://networkingsupport.hpe.com/globalsearch#q=6300m&tab=Software&f-aruba_series=CX 6300 Switch Series&f-aruba_asp_major_versions=10.15) 
- EVE-NG instructions to load Aruba Switch images ([here](https://www.eve-ng.net/index.php/documentation/howtos/howto-add-aruba-cx-switch/ ))
- EVE-NG APIs [here](https://www.eve-ng.net/index.php/how-to-eve-ng-api/)
- EVE-NG topology sample UNL file [here](references/eveng%20samples)



## 3 Main technologies

EVE-NG, REST API, Aruba and Arista CLI, Ansible, Python, YAML



## Change Log
Version | Date | User | Change
------- | ---- | ---- | ------
1.0 | 22.09.2025 | @fabien.bruchez | Initial version

