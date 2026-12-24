"""Contrôle des données : exécute les requêtes de sql/controles/controles.sql."""
import re
from pathlib import Path

from app.bd import lire

FICHIER = Path(__file__).resolve().parent.parent / "sql" / "controles" / "controles.sql"
TITRE = re.compile(r"^-- \[(erreur|avertissement)\] (.+)$")


def lire_controles():
    """Découpe le fichier SQL : une ligne « -- [gravité] Titre », puis la requête."""
    controles = []
    for ligne in FICHIER.read_text(encoding="utf-8").splitlines():
        titre = TITRE.match(ligne)
        if titre:
            controles.append({"gravite": titre[1], "titre": titre[2], "sql": ""})
        elif controles and not ligne.startswith("--"):
            controles[-1]["sql"] += ligne + "\n"
    for controle in controles:
        controle["sql"] = controle["sql"].strip().rstrip(";")
    return controles


def controler(cnx, course_id, gravite=None):
    """Exécute les contrôles sur une course et ajoute à chacun ses anomalies.

    La requête devient une sous-requête, dont on garde seulement la course voulue.
    Avec la connexion de l'import, on voit aussi les lignes pas encore validées.
    """
    controles = [c for c in lire_controles() if gravite in (None, c["gravite"])]
    for controle in controles:
        controle["anomalies"] = lire(
            cnx, f"SELECT code, detail FROM ({controle['sql']}) AS controle WHERE course_id = %s",
            (course_id,))
    return controles
