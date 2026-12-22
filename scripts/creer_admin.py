"""Crée un compte administrateur. Lancement : python scripts/creer_admin.py"""
import getpass
import sys
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from app.bd import executer, ouvrir_connexion  # noqa: E402


def main():
    load_dotenv(RACINE / ".env")
    email = input("Adresse e-mail : ").strip().lower()
    if "@" not in email:
        sys.exit("Adresse e-mail invalide.")
    mot_de_passe = getpass.getpass("Mot de passe (8 caractères minimum) : ")
    if len(mot_de_passe) < 8:
        sys.exit("Mot de passe trop court.")
    if getpass.getpass("Confirme le mot de passe : ") != mot_de_passe:
        sys.exit("Les deux mots de passe sont différents.")
    try:
        cnx = ouvrir_connexion()
        executer(cnx, "INSERT INTO utilisateur (email, mot_de_passe_hash, role) VALUES (%s, %s, 'admin')",
                 (email, generate_password_hash(mot_de_passe)))
        cnx.commit()
        cnx.close()
    except mysql.connector.IntegrityError:
        sys.exit("Un compte existe déjà avec cette adresse.")
    except (KeyError, mysql.connector.Error) as erreur:
        sys.exit(f"Connexion impossible, vérifie le fichier .env : {erreur}")
    print("Compte administrateur créé.")


if __name__ == "__main__":
    main()
