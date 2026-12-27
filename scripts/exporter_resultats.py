"""Exporte les résultats de toutes les courses de plusieurs saisons, sans les tours.

Lancement : python scripts/exporter_resultats.py 2005 2026     (première et dernière saison)
Il faut internet ici, mais plus ensuite : l'application lit seulement data/.

Source : FastF1, via l'API Jolpica. Les données commencent en 2005 : avant, beaucoup de
pilotes n'ont pas de code à trois lettres, alors que pilote.code est obligatoire.
Les courses qui ont déjà leur dossier dans data/ (avec les tours) ne sont pas reprises.
"""
import sys
import time

import fastf1
import pandas as pd
from exporter_fastf1 import RACINE, table_participations
from fastf1.ergast import Ergast
from fastf1.exceptions import ErgastInvalidRequestError

# La source donne parfois le même code à deux pilotes, mais pilote.code est UNIQUE.
# Le plus ancien des deux reçoit un autre code, choisi par nous.
CODES = {"albers": "ALS", "doornbos": "DOS", "haryanto": "HRY",
         "michael_schumacher": "SCM", "vergne": "JEV"}

# Deux places de départ sont fausses dans la source (deux pilotes à la 17e place).
# Ces pilotes, 12e et 17e des qualifications, ont gagné une place grâce à une pénalité
# devant eux. C'est justement la place qui manque sur la grille.
GRILLE = {(2015, 12, "nasr"): 11, (2015, 15, "ericsson"): 16}


def demander(fonction, **options):
    """Appelle l'API. Si elle refuse car on va trop vite, attend une minute puis réessaie."""
    for _ in range(5):
        time.sleep(1)
        try:
            return fonction(**options)
        except ErgastInvalidRequestError as erreur:
            if "Too Many Requests" not in str(erreur):
                raise
            print("L'API demande de ralentir : pause d'une minute.", flush=True)
            time.sleep(60)
    sys.exit("L'API refuse toujours. Relance plus tard : les pages déjà lues sont en cache.")


def lire_saison(annee):
    """Renvoie {manche: (course, résultats)}. L'API donne 100 lignes par page."""
    page = demander(Ergast().get_race_results, season=annee, limit=100)
    courses = {}
    while True:
        for (_, course), resultats in zip(page.description.iterrows(), page.content):
            # Une course peut être coupée entre deux pages.
            debut = courses.get(course["round"], (None, None))[1]
            courses[course["round"]] = (course, pd.concat([debut, resultats], ignore_index=True)
                                        if debut is not None else resultats)
        if page.is_complete or sum(len(r) for _, r in courses.values()) >= page.total_results:
            return courses
        page = demander(page.get_next_result_page)


def nettoyer(annee, manche, resultats):
    """Corrige les anomalies de la source, puis renvoie la table des participations."""
    resultats = resultats.copy()
    for (a, m, pilote), place in GRILLE.items():
        if (a, m) == (annee, manche):
            resultats.loc[resultats["driverId"] == pilote, "grid"] = place

    table = table_participations(resultats)
    table["code"] = resultats["driverId"].map(CODES).fillna(resultats["driverCode"])
    # Une place plus grande que le nombre de pilotes est impossible : on la considère inconnue.
    table["position_depart"] = table["position_depart"].mask(table["position_depart"] > len(table))
    # Un pilote disqualifié n'est pas classé, même si la source lui donne une place.
    table.loc[table["statut"] == "Disqualified", "position_arrivee"] = pd.NA
    # « position » est le rang sur la feuille de résultats. Un pilote sans place, mais placé
    # avant le dernier classé, est classé lui aussi (Button et Sato en Australie en 2005).
    oublie = (table["position_arrivee"].isna() & (table["statut"] != "Disqualified")
              & (resultats["position"] < table["position_arrivee"].max()))
    table.loc[oublie, "position_arrivee"] = resultats["position"]
    # Avant 2022, la source écrit « +1 Lap », « +2 Laps »... Ensuite, seulement « Lapped ».
    table["statut"] = table["statut"].str.replace(r"^\+\d+ Laps?$", "Lapped", regex=True)
    return table


def main():
    if len(sys.argv) != 3 or not all(a.isdigit() for a in sys.argv[1:]):
        sys.exit("Usage : python scripts/exporter_resultats.py 2005 2026")
    cache = RACINE / "cache_fastf1"
    cache.mkdir(exist_ok=True)
    fastf1.Cache.enable_cache(str(cache))

    data = RACINE / "data"
    lignes_courses, tables = [], []
    for annee in range(int(sys.argv[1]), int(sys.argv[2]) + 1):
        saison = lire_saison(annee)
        for manche, (course, resultats) in sorted(saison.items()):
            if (data / f"{annee}_{manche:02}").exists():
                continue
            lignes_courses.append({
                "annee": annee,
                "manche": manche,
                "nom": course["raceName"],
                "date_course": course["raceDate"].date(),
                "nb_tours": resultats["laps"].max(),  # tours faits par le vainqueur
                "circuit": course["circuitName"],
                "ville": course["locality"],
                "pays": course["country"],
                "longueur_km": pd.NA,  # non fournie par la source
            })
            table = nettoyer(annee, manche, resultats)
            table.insert(0, "annee", annee)
            table.insert(1, "manche", manche)
            tables.append(table)
        print(f"{annee} : {len(saison)} courses", flush=True)

    participations = pd.concat(tables, ignore_index=True)
    # Un code ne doit désigner qu'un seul pilote, sinon l'import mélangerait leurs résultats.
    noms = participations.groupby("code")[["prenom", "nom"]].nunique().max(axis=1)
    if participations["code"].isna().any() or (noms > 1).any():
        sys.exit(f"Codes absents ou partagés, à ajouter dans CODES : {list(noms[noms > 1].index)}")

    for nom, table in (("courses", pd.DataFrame(lignes_courses)), ("participations", participations)):
        table.to_csv(data / f"resultats_{nom}.csv", index=False, encoding="utf-8", lineterminator="\n")
    print(f"{len(lignes_courses)} courses et {len(participations)} participations exportées.")


if __name__ == "__main__":
    main()
