"""Importe dans MySQL les courses du dossier data/.

Lancement : python scripts/importer_csv.py            (toutes les courses)
            python scripts/importer_csv.py 2024_01    (une seule)
Chaque course a sa propre transaction : si l'une échoue, les autres restent.
"""
import sys
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from app.bd import lire_une, ouvrir_connexion  # noqa: E402
from app.controles import controler  # noqa: E402
from app.importation import COLONNES, ErreurImport, importer_course  # noqa: E402


def main():
    load_dotenv(RACINE / ".env")
    data = RACINE / "data"
    dossiers = [data / nom for nom in sys.argv[1:]] or sorted(d for d in data.iterdir() if d.is_dir())
    try:
        cnx = ouvrir_connexion()
    except (KeyError, mysql.connector.Error) as erreur:
        sys.exit(f"Connexion impossible, vérifie le fichier .env : {erreur}")

    echecs = 0
    for dossier in dossiers:
        try:
            fichiers = {nom: (dossier / f"{nom}.csv").read_bytes() for nom in COLONNES}
            course_id = importer_course(cnx, fichiers)
            total = lire_une(cnx, "SELECT COUNT(*) AS n FROM tour t JOIN participation p "
                                  "ON p.id = t.participation_id WHERE p.course_id = %s", (course_id,))
            print(f"{dossier.name} : importée, {total['n']} tours")
            for controle in controler(cnx, course_id, "avertissement"):
                for anomalie in controle["anomalies"]:
                    print(f"  avertissement : {controle['titre']} : "
                          f"{anomalie['code'] or 'course'}, {anomalie['detail']}")
        except (ErreurImport, OSError) as erreur:
            echecs += 1
            print(f"{dossier.name} : annulée (rollback). {erreur}")
    cnx.close()
    sys.exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
