# Questions P2V - Défense de projet

## 1. Comment garantir la cohérence entre la topologie générée et les configs injectées, sachant que le remapping de ports s'applique aux deux indépendamment ?

**Réponse:** Le même dictionnaire `PORT_MAP` est utilisé dans les deux scripts (ArubaConfigCleaner et LLDPToUNL). Quand un port physique comme `1/1/47` est remappé vers `1/1/8`, cette transformation est appliquée à la fois dans les fichiers de configuration (références aux interfaces) et dans la topologie LLDP (connexions entre switches). Ainsi, les deux restent synchronisés.

---

## 2. Que se passe-t-il si un switch physique utilise plus de 9 ports dans la topologie réelle ? Comment adapter l'infrastructure pour contourner cette limite hardware ?

**Réponse:** Le script `validate_ports()` détecte ce dépassement et affiche une erreur. Pour contourner cette limite EVE-NG, on peut :
- Utiliser plusieurs switches virtuels pour représenter un switch physique
- Prioriser les liens critiques (uplinks, inter-switch) et ignorer les ports d'accès
- Modifier le template EVE-NG pour augmenter le nombre de ports (si supporté par l'image)

---

## 3. Le script suppose que les noms de switches dans LLDP correspondent exactement aux noms de fichiers configs. Comment gérer les cas où le hostname diffère de la convention de nommage ?

**Réponse:** Le script utilise `switch_map` pour normaliser la casse (lowercase). Si les noms diffèrent vraiment, il faut soit :
- Renommer les fichiers de config pour matcher les hostnames LLDP
- Ajouter un fichier de mapping manuel (YAML) associant noms LLDP aux fichiers configs
- Modifier le hostname dans les configs avant traitement

---

## 4. Pourquoi encoder les configs en base64 plutôt que de les laisser en texte brut dans le fichier UNL ?

**Réponse:** Le format UNL est du XML. Les configs contiennent des caractères spéciaux (`<`, `>`, `&`, guillemets) qui casseraient la structure XML. Le base64 encode tout en caractères alphanumériques sûrs, évitant les problèmes d'échappement et garantissant l'intégrité des configs lors de l'import EVE-NG.

---

## 5. Comment valider que la topologie virtuelle générée est fonctionnellement équivalente à l'infrastructure physique d'origine, au-delà de la simple vérification LLDP ?

**Réponse:** Plusieurs méthodes de validation :
- Comparer les tables de routage (show ip route) entre physique et virtuel
- Vérifier la connectivité VXLAN/EVPN (show bgp evpn)
- Tester le ping entre VLANs pour valider le routage inter-VLAN
- Comparer les tables MAC et ARP pour confirmer le forwarding L2
- Exécuter des tests de bande passante pour détecter les goulots d'étranglement
