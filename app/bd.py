"""Connexion à MySQL et petites fonctions de lecture."""
import os
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv


def charger_env():
    """Lit le fichier .env, ou un autre fichier si FICHIER_ENV est défini (base en ligne).

    Une variable déjà définie n'est pas remplacée : en ligne, l'hébergeur fournit tout.
    """
    load_dotenv(Path(__file__).resolve().parent.parent / os.getenv("FICHIER_ENV", ".env"))


def ouvrir_connexion(base=None):
    """Ouvre une connexion avec l'utilisateur limité défini dans le fichier .env."""
    return mysql.connector.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=base or os.environ["DB_NAME"],
        charset="utf8mb4",
        autocommit=False,  # rien n'est enregistré sans commit() explicite
    )


def lire(cnx, sql, valeurs=()):
    """Renvoie toutes les lignes d'une requête, sous forme de dictionnaires."""
    curseur = cnx.cursor(dictionary=True)
    try:
        curseur.execute(sql, valeurs)
        return curseur.fetchall()
    finally:
        curseur.close()


def lire_une(cnx, sql, valeurs=()):
    """Renvoie la première ligne, ou None."""
    lignes = lire(cnx, sql, valeurs)
    return lignes[0] if lignes else None


def executer(cnx, sql, valeurs=()):
    """Exécute un INSERT, UPDATE ou DELETE et renvoie l'id créé. Ne fait pas de commit."""
    curseur = cnx.cursor()
    try:
        curseur.execute(sql, valeurs)
        return curseur.lastrowid
    finally:
        curseur.close()
