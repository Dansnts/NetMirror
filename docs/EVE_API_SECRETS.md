# Secrets de l'API EVE-NG

`python/eveApi/script.py` a besoin d'un `base_url` / `username` / `password` pour
se connecter a l'instance EVE-NG. Ces valeurs sont chiffrees avec
[SOPS](https://github.com/getsops/sops) + [age](https://github.com/FiloSottile/age)
et stockees dans `python/eveApi/secrets.enc.yaml`, qui peut etre commite sans risque.

## Prerequis

```bash
brew install sops age   # macOS
```

## Cle age du projet

Le fichier `.sops.yaml` a la racine du projet reference la cle publique age
autorisee a dechiffrer `secrets.enc.yaml`. La cle privee correspondante
(`.sops/age-key.txt`) n'est **jamais commitee** (voir `.gitignore`) et doit etre
partagee hors-bande (ex: gestionnaire de secrets de l'equipe, message chiffre).

Pour generer une nouvelle cle projet (si l'ancienne doit etre revoquee):

```bash
mkdir -p .sops
age-keygen -o .sops/age-key.txt
```

Puis mettre a jour `age:` dans `.sops.yaml` avec la nouvelle cle publique
affichee, et rechiffrer `secrets.enc.yaml` (voir plus bas).

## Modifier les secrets

```bash
export SOPS_AGE_KEY_FILE=.sops/age-key.txt
sops python/eveApi/secrets.enc.yaml
```

Cela ouvre le fichier dechiffre dans `$EDITOR`; a la sauvegarture, SOPS le
rechiffre automatiquement avec la cle du projet.

## Utilisation

`script.py` dechiffre `secrets.enc.yaml` automatiquement au lancement (il
utilise `.sops/age-key.txt` s'il existe et que `SOPS_AGE_KEY_FILE` n'est pas
deja defini):

```bash
python3 python/eveApi/script.py
```

## Rotation apres fuite

Le mot de passe original de ce projet a ete commite en clair dans un ancien
commit (`python/eveApi/script.py`, avant migration vers SOPS). Si ce depot est
rendu public, ce mot de passe doit etre considere comme compromis et change
cote serveur EVE-NG, independamment de la mise en place de SOPS.
