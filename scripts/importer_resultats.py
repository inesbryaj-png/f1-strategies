"""Importe dans MySQL les résultats de data/resultats_*.csv (saisons 2005 à 2026).

Lancement : python scripts/importer_resultats.py
Chaque course a sa propre transaction, comme dans importer_csv.py. Une course qui a déjà
des participations n'est pas touchée : on peut relancer le script sans rien perdre.
"""
import sys
from collections import defaultdict
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from app.bd import lire, ouvrir_connexion  # noqa: E402
from app.importation import COLONNES, ErreurImport, enregistrer_import, lire_csv  # noqa: E402


def lire_resultats(dossier):
    """Renvoie une liste de (course, participations) dans l'ordre des dates."""
    courses = lire_csv("course", (dossier / "resultats_courses.csv").read_bytes())
    lignes = lire_csv("participations", (dossier / "resultats_participations.csv").read_bytes(),
                      ["annee", "manche"] + COLONNES["participations"])
    par_course = defaultdict(list)
    for ligne in lignes:
        par_course[ligne["annee"], ligne["manche"]].append(ligne)
    return [(course, par_course[course["annee"], course["manche"]]) for course in courses]


def importer_resultats(cnx, resultats):
    """Importe les courses absentes de la base. Renvoie (importées, déjà là, messages d'erreur)."""
    deja_la = {(str(c["annee"]), str(c["manche"])) for c in lire(
        cnx, "SELECT DISTINCT c.annee, c.manche FROM course c JOIN participation p ON p.course_id = c.id")}
    importees, erreurs = 0, []
    for course, participations in resultats:
        if (course["annee"], course["manche"]) in deja_la:
            continue
        try:
            enregistrer_import(cnx, {"course": [course], "participations": participations,
                                     "tours": [], "relais": [], "arrets": []})
            importees += 1
        except ErreurImport as erreur:
            erreurs.append(f"{course['nom']} {course['annee']} : annulée (rollback). {erreur}")
    return importees, len(resultats) - importees - len(erreurs), erreurs


def main():
    load_dotenv(RACINE / ".env")
    try:
        cnx = ouvrir_connexion()
        importees, deja_la, erreurs = importer_resultats(cnx, lire_resultats(RACINE / "data"))
        cnx.close()
    except (KeyError, mysql.connector.Error) as erreur:
        sys.exit(f"Connexion impossible, vérifie le fichier .env : {erreur}")
    except (ErreurImport, OSError) as erreur:
        sys.exit(f"Lecture impossible : {erreur}")
    print(f"{importees} courses importées, {deja_la} déjà en base, {len(erreurs)} annulées.")
    for erreur in erreurs:
        print("  " + erreur)
    sys.exit(1 if erreurs else 0)


if __name__ == "__main__":
    main()
