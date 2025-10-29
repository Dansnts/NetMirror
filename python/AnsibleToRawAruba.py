import os
import re

def extraire_version(contenu: str) -> str:
    """
    @brief Extrait la version AOS-CX à partir du contenu d'un fichier Aruba.

    Recherche une ligne correspondant à :
    ```
    !Version AOS-CX <version>
    ```
    et renvoie la chaîne de version trouvée.

    @param contenu Contenu complet du fichier texte.
    @return La version extraite (ex. "FL.10.15.1010"), ou "UNKNOWN" si non trouvée.
    """
    match = re.search(r"!Version AOS-CX\s+([^\s]+)", contenu)
    return match.group(1) if match else "UNKNOWN"


def extraire_config(contenu: str) -> str:
    """
    @brief Extrait la section principale du running-config Aruba.

    Cette fonction :
    - Localise le bloc entre `response: Current configuration:` et la ligne de séparation suivante (`-----`).
    - Supprime les lignes inutiles comme `!Version AOS-CX ...` et `!export-password: ...`.
    - Nettoie les lignes vides au début du bloc.

    @param contenu Contenu complet du fichier texte.
    @return Chaîne contenant uniquement la configuration utile (ex. à partir de "hostname ...").
    """
    match = re.search(
        r"response:\s*Current configuration:\n!.*?\n(.*?)\n-+",
        contenu,
        re.DOTALL
    )
    if not match:
        return contenu  # Si aucun bloc identifiable, on renvoie tout.

    bloc_config = match.group(1)

    # Supprime les lignes inutiles
    lignes = bloc_config.splitlines()
    lignes_filtrees = []
    for ligne in lignes:
        if ligne.strip().startswith("!Version AOS-CX"):
            continue
        if ligne.strip().startswith("!export-password"):
            continue
        lignes_filtrees.append(ligne)

    # Supprime les lignes vides initiales
    while lignes_filtrees and not lignes_filtrees[0].strip():
        lignes_filtrees.pop(0)

    return "\n".join(lignes_filtrees).strip()


def modifier_contenu(texte: str) -> str:
    """
    @brief Transforme le contenu d'un fichier Aruba en configuration propre.

    - Extrait la version logicielle via @ref extraire_version.
    - Extrait la configuration via @ref extraire_config.
    - Reconstruit le fichier final avec le préfixe :
      ```
      !Version AOS-CX <version>
      auto-confirm
      configure terminal
      ```

    @param texte Contenu d'origine du fichier.
    @return Nouveau contenu formaté prêt à être sauvegardé.
    """
    version = extraire_version(texte)
    config = extraire_config(texte)
    
    nouveau_contenu = f"""!Version AOS-CX {version}
auto-confirm
configure terminal

{config}
"""
    return nouveau_contenu


def modifier_fichier(chemin_fichier: str, dossier_sortie: str, racine_base: str):
    """
    @brief Lit, modifie et sauvegarde un fichier Aruba.

    Cette fonction :
    - Lit le contenu du fichier.
    - Applique @ref modifier_contenu.
    - Crée les sous-dossiers nécessaires dans le dossier de sortie.
    - Écrit le nouveau contenu dans `output/`.

    @param chemin_fichier Chemin absolu ou relatif du fichier à traiter.
    @param dossier_sortie Dossier où sauvegarder les fichiers modifiés.
    @param racine_base Chemin de base pour calculer les chemins relatifs.
    """
    print(f"Modification du fichier : {chemin_fichier}")

    with open(chemin_fichier, "r", encoding="utf-8") as f:
        contenu = f.read()

    contenu_modifie = modifier_contenu(contenu)

    chemin_relatif = os.path.relpath(chemin_fichier, racine_base)
    chemin_sortie = os.path.join(dossier_sortie, chemin_relatif)
    os.makedirs(os.path.dirname(chemin_sortie), exist_ok=True)

    with open(chemin_sortie, "w", encoding="utf-8") as f:
        f.write(contenu_modifie)

    print(f"Fichier sauvegardé dans : {chemin_sortie}\n")


def lister_fichiers(chemin: str):
    """
    @brief Liste tous les fichiers `.txt` ou `.conf` à traiter.

    Accepte un fichier unique ou un dossier récursif.
    Si le chemin n'existe pas, affiche un message d'erreur.

    @param chemin Chemin du fichier ou dossier à analyser.
    @return Liste des chemins complets des fichiers à traiter.
    """
    fichiers_a_traiter = []
    if os.path.isfile(chemin):
        fichiers_a_traiter.append(chemin)
    elif os.path.isdir(chemin):
        for racine, _, fichiers in os.walk(chemin):
            for nom in fichiers:
                if nom.endswith(".txt") or nom.endswith(".conf"):
                    fichiers_a_traiter.append(os.path.join(racine, nom))
    else:
        print("Le chemin fourni n’existe pas.")
        return []
    return fichiers_a_traiter


def traiter_chemin(chemin: str):
    """
    @brief Gère le processus complet de traitement des fichiers Aruba.

    Cette fonction :
    - Liste les fichiers à traiter via @ref lister_fichiers.
    - Demande confirmation à l'utilisateur.
    - Lance la modification et la sauvegarde de chaque fichier via @ref modifier_fichier.

    @param chemin Chemin du fichier ou dossier fourni par l'utilisateur.
    """
    fichiers = lister_fichiers(chemin)
    if not fichiers:
        print("Aucun fichier à traiter trouvé.")
        return

    print("\nFichiers trouvés :")
    for f in fichiers:
        print(f"  - {f}")
    print("\n=====================================================")

    confirmation = input("\nVoulez-vous vraiment modifier ces fichiers ? (o/n) : ").strip().lower()
    if confirmation != "o":
        print("Opération annulée.")
        return

    dossier_sortie = os.path.join(os.path.dirname(os.path.abspath(chemin)), "output")
    racine_base = chemin if os.path.isdir(chemin) else os.path.dirname(chemin)

    print("\nDémarrage du traitement...\n")
    for fichier in fichiers:
        modifier_fichier(fichier, dossier_sortie, racine_base)

    print("Tous les fichiers ont été traités et sauvegardés dans le dossier 'output/'.")


if __name__ == "__main__":
    """
    @brief Point d'entrée principal du script.

    Demande à l'utilisateur de fournir un chemin (fichier ou dossier)
    puis appelle @ref traiter_chemin pour lancer le processus.
    """
    chemin = input("Entrez le chemin du fichier ou dossier à traiter : ").strip()
    traiter_chemin(chemin)
