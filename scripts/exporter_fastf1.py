"""Nettoie les données d'une course et les écrit en CSV dans data/.

Lancement : python scripts/exporter_fastf1.py 1 4 5     (manches de 2024)
Il faut internet ici, mais plus ensuite : l'application lit seulement data/.

Deux sources :
- les tours : export public des Laps de FastF1, placé dans sources_fastf1/
  (la F1 exige un compte depuis octobre 2026, voir le README) ;
- la grille, le classement et le statut : FastF1, via l'API Jolpica.

Une valeur manquante reste vide dans le CSV, puis devient NULL dans MySQL.
"""
import sys
from pathlib import Path

import fastf1
import pandas as pd
from fastf1.ergast import Ergast

RACINE = Path(__file__).resolve().parent.parent
ANNEE = 2024


def en_ms(durees):
    """Convertit des durées en millisecondes entières. Une durée absente reste absente."""
    return (pd.to_timedelta(durees).dt.total_seconds() * 1000).round().astype("Int64")


def lire_tours(manche):
    fichier = RACINE / "sources_fastf1" / f"{ANNEE}_{manche:02}_all.csv"
    if not fichier.exists():
        sys.exit(f"Fichier source absent : {fichier.name} (voir le README).")
    tours = pd.read_csv(fichier)
    tours["LapNumber"] = tours["LapNumber"].astype(int)
    return tours.sort_values(["Driver", "LapNumber"])


def lire_resultats(manche):
    reponse = Ergast().get_race_results(season=ANNEE, round=manche)
    if not reponse.content:
        sys.exit(f"FastF1 ne renvoie aucun résultat pour la manche {manche}.")
    return reponse.description.iloc[0], reponse.content[0]


def table_participations(resultats):
    # positionText vaut "R", "D"... pour un pilote non classé : la position devient vide.
    arrivee = pd.to_numeric(resultats["positionText"], errors="coerce").astype("Int64")
    # grid vaut 0 pour un départ des stands : pas de place sur la grille.
    depart = resultats["grid"].astype("Int64").mask(resultats["grid"] == 0)
    return pd.DataFrame({
        "code": resultats["driverCode"],
        "prenom": resultats["givenName"],
        "nom": resultats["familyName"],
        "numero": resultats["number"],
        "nationalite": resultats["driverNationality"],
        "ecurie": resultats["constructorName"],
        "ecurie_pays": pd.NA,  # la source donne une nationalité, pas un pays
        "position_depart": depart,
        "position_arrivee": arrivee,
        "statut": resultats["status"],
    })


def table_tours(tours):
    return pd.DataFrame({
        "code": tours["Driver"],
        "numero": tours["LapNumber"],
        "temps_ms": en_ms(tours["LapTime"]),
        "position": tours["Position"].astype("Int64"),
        "fiable": tours["IsAccurate"].astype(int),
    })


def table_relais(tours):
    """Un relais = les tours d'un pilote qui ont le même Stint."""
    relais = tours.groupby(["Driver", "Stint"], as_index=False).agg(
        pneu=("Compound", "first"),
        nb_pneus=("Compound", "nunique"),
        tour_debut=("LapNumber", "min"),
        tour_fin=("LapNumber", "max"),
    )
    if (relais["nb_pneus"] != 1).any():
        sys.exit("Un relais a un pneu inconnu ou plusieurs pneus : à vérifier à la main.")
    relais["numero"] = relais["Stint"].astype(int)
    relais = relais.rename(columns={"Driver": "code"})
    return relais[["code", "numero", "pneu", "tour_debut", "tour_fin"]]


def table_arrets(tours):
    """Durée = PitOutTime du tour suivant - PitInTime (temps dans la voie des stands)."""
    entree = pd.to_timedelta(tours["PitInTime"])
    sortie_suivante = pd.to_timedelta(tours["PitOutTime"]).groupby(tours["Driver"]).shift(-1)
    arrets = pd.DataFrame({
        "code": tours["Driver"],
        "numero_tour": tours["LapNumber"],
        "duree_ms": en_ms(sortie_suivante - entree),  # vide si le pilote ne repart pas
    })
    return arrets[entree.notna()]


def exporter(manche):
    tours = lire_tours(manche)
    course, resultats = lire_resultats(manche)
    if set(tours["Driver"]) - set(resultats["driverCode"]):
        sys.exit("Un pilote a des tours mais n'est pas dans le classement.")

    tables = {
        "course": pd.DataFrame([{
            "annee": ANNEE,
            "manche": manche,
            "nom": course["raceName"],
            "date_course": course["raceDate"].date(),
            "nb_tours": resultats["laps"].max(),  # tours faits par le vainqueur
            "circuit": course["circuitName"],
            "ville": course["locality"],
            "pays": course["country"],
            "longueur_km": pd.NA,  # non fournie par la source
        }]),
        "participations": table_participations(resultats),
        "tours": table_tours(tours),
        "relais": table_relais(tours),
        "arrets": table_arrets(tours),
    }
    dossier = RACINE / "data" / f"{ANNEE}_{manche:02}"
    dossier.mkdir(parents=True, exist_ok=True)
    for nom, table in tables.items():
        table.to_csv(dossier / f"{nom}.csv", index=False, encoding="utf-8", lineterminator="\n")
    print(f"{course['raceName']} : " + ", ".join(f"{len(t)} {n}" for n, t in tables.items()))


def main():
    if len(sys.argv) < 2 or not all(a.isdigit() for a in sys.argv[1:]):
        sys.exit("Usage : python scripts/exporter_fastf1.py 1 4 5")
    cache = RACINE / "cache_fastf1"
    cache.mkdir(exist_ok=True)
    fastf1.Cache.enable_cache(str(cache))
    for manche in sys.argv[1:]:
        exporter(int(manche))


if __name__ == "__main__":
    main()
