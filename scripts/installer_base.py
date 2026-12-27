"""Crée la base et la base de test à partir des fichiers du dossier sql/.

Lancement : python scripts/installer_base.py
Le script demande un compte MySQL administrateur (root). Ce mot de passe n'est
pas enregistré. On peut relancer le script : il ne supprime aucune donnée.
"""
import getpass
import os
import re
import sys
from pathlib import Path

import mysql.connector

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from app.bd import charger_env  # noqa: E402

INDEX_DEJA_CREE = 1061  # code d'erreur MySQL


def decouper(texte):
    """Découpe un fichier SQL en instructions, en gérant DELIMITER.

    DELIMITER est une commande du client mysql, pas du serveur :
    le connecteur Python ne la comprend pas.
    """
    fin, instruction = ";", []
    for ligne in texte.splitlines():
        # On retire les commentaires. Aucun texte entre quotes ne contient "--".
        ligne = ligne.split("--")[0].rstrip()
        if ligne.startswith("DELIMITER"):
            fin = ligne.split()[1]
            continue
        if ligne.endswith(fin):
            instruction.append(ligne[: -len(fin)])
            yield "\n".join(instruction).strip()
            instruction = []
        elif ligne:
            instruction.append(ligne)
    if instruction:
        raise ValueError("Instruction SQL non terminée : " + instruction[0])


def installer(connexion, base, utilisateur, mot_de_passe, hote="localhost"):
    """hote : d'où l'utilisateur a le droit de se connecter (« % » pour une base en ligne)."""
    # Un nom de base ne peut pas être un paramètre %s : on contrôle son format.
    if not re.fullmatch(r"[A-Za-z0-9_]+", base):
        raise ValueError(f"Nom de base invalide : {base}")
    curseur = connexion.cursor()
    curseur.execute(f"CREATE DATABASE IF NOT EXISTS {base} CHARACTER SET utf8mb4")
    curseur.execute(f"USE {base}")

    for fichier in sorted((RACINE / "sql").glob("*.sql")):
        for instruction in decouper(fichier.read_text(encoding="utf-8")):
            valeurs = None
            if fichier.name == "06_droits.sql":
                instruction = instruction.replace("{{BASE}}", base)
                valeurs = {"utilisateur": utilisateur, "mot_de_passe": mot_de_passe, "hote": hote}
            try:
                curseur.execute(instruction, valeurs)
            except mysql.connector.Error as erreur:
                # CREATE INDEX IF NOT EXISTS n'existe pas dans MySQL.
                if erreur.errno != INDEX_DEJA_CREE:
                    raise
        print(f"  {base} : {fichier.name} OK")
    curseur.close()


def main():
    charger_env()
    noms = ["DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD"]
    manquants = [nom for nom in noms if not os.getenv(nom)]
    if manquants:
        sys.exit("Valeurs absentes du fichier .env : " + ", ".join(manquants))
    if os.environ["DB_PASSWORD"] == "a_remplacer":
        sys.exit("Choisis d'abord un vrai DB_PASSWORD dans le fichier .env.")

    print(f"Serveur MySQL : {os.environ['DB_HOST']}")
    admin = input("Administrateur MySQL [root] : ").strip() or "root"
    try:
        connexion = mysql.connector.connect(
            host=os.environ["DB_HOST"],
            port=int(os.environ["DB_PORT"]),
            user=admin,
            password=getpass.getpass("Mot de passe : "),
            charset="utf8mb4",
        )
    except mysql.connector.Error as erreur:
        sys.exit(f"Connexion à MySQL impossible : {erreur}")

    try:
        for base in (os.environ["DB_NAME"], os.getenv("DB_NAME_TEST")):
            if base:  # pas de base de test en ligne
                installer(connexion, base, os.environ["DB_USER"], os.environ["DB_PASSWORD"],
                          os.getenv("DB_USER_HOST", "localhost"))
    except (mysql.connector.Error, ValueError) as erreur:
        sys.exit(f"Installation interrompue : {erreur}")
    finally:
        connexion.close()
    print("Installation terminée.")


if __name__ == "__main__":
    main()
