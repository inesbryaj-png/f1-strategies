"""Préparation des tests. Ils utilisent la base DB_NAME_TEST, jamais la vraie base."""
import os
from pathlib import Path

import mysql.connector
import pytest
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


@pytest.fixture
def connexion():
    """Connexion avec l'utilisateur limité de l'application, annulée après chaque test."""
    cnx = mysql.connector.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME_TEST"],
        charset="utf8mb4",
    )
    yield cnx
    cnx.rollback()
    cnx.close()


@pytest.fixture
def course(connexion):
    """Petite course FICTIVE de 5 tours : deux pilotes, le second abandonne au tour 3."""
    cur = connexion.cursor()

    def inserer(sql, valeurs):
        cur.execute(sql, valeurs)
        return cur.lastrowid

    inserer("INSERT INTO saison (annee) VALUES (%s)", (1900,))
    circuit = inserer("INSERT INTO circuit (nom, ville, pays) VALUES (%s, %s, %s)",
                      ("Circuit test", "Ville test", "Pays test"))
    ids = {"course": inserer(
        "INSERT INTO course (annee, circuit_id, manche, nom, date_course, nb_tours) "
        "VALUES (%s, %s, %s, %s, %s, %s)", (1900, circuit, 1, "Course test", "1900-01-01", 5))}
    ids["ecurie"] = inserer("INSERT INTO ecurie (nom) VALUES (%s)", ("Écurie test",))
    for i, (code, depart, arrivee) in enumerate([("ZZ1", 3, 1), ("ZZ2", 1, None)], start=1):
        ids[f"pilote{i}"] = inserer(
            "INSERT INTO pilote (code, prenom, nom, numero) VALUES (%s, %s, %s, %s)",
            (code, "Pilote", f"Test {i}", i))
        ids[f"participation{i}"] = inserer(
            "INSERT INTO participation (course_id, pilote_id, ecurie_id, position_depart, "
            "position_arrivee, statut) VALUES (%s, %s, %s, %s, %s, %s)",
            (ids["course"], ids[f"pilote{i}"], ids["ecurie"], depart, arrivee, "test"))

    tour = "INSERT INTO tour (participation_id, numero, temps_ms, position, fiable) VALUES (%s, %s, %s, %s, %s)"
    p1, p2 = ids["participation1"], ids["participation2"]
    cur.executemany(tour, [
        (p1, 1, 95000, 1, False), (p1, 2, 90000, 1, True), (p1, 3, 91000, 1, True),
        (p1, 4, 88000, 1, True), (p1, 5, None, 1, False),
        (p2, 1, 96000, 2, False), (p2, 2, 90500, 2, True), (p2, 3, 90800, 2, True),
    ])
    cur.executemany(
        "INSERT INTO relais (participation_id, numero, pneu, tour_debut, tour_fin) VALUES (%s, %s, %s, %s, %s)",
        [(p1, 1, "SOFT", 1, 3), (p1, 2, "HARD", 4, 5), (p2, 1, "SOFT", 1, 3)])
    cur.executemany(
        "INSERT INTO arret_stand (participation_id, numero_tour, duree_ms) VALUES (%s, %s, %s)",
        [(p1, 1, 60001), (p1, 2, 60000), (p1, 3, 24000), (p2, 3, None)])
    cur.close()
    return ids


# --- Tests de l'import et des pages web ------------------------------------
# Ces tests font de vrais COMMIT : on supprime donc les courses de 1950 après chacun.

@pytest.fixture
def fichiers_csv(connexion):
    """Cinq CSV FICTIFS : une course de 3 tours. Le pilote YY2 abandonne au tour 2."""
    supprimer_courses_1950(connexion)
    yield {
        "course": b"annee,manche,nom,date_course,nb_tours,circuit,ville,pays,longueur_km\n"
                  b"1950,1,Course CSV,1950-05-13,3,Circuit CSV,Ville,Pays,\n",
        "participations": b"code,prenom,nom,numero,nationalite,ecurie,ecurie_pays,"
                          b"position_depart,position_arrivee,statut\n"
                          b"YY1,Un,Test,1,,Ecurie CSV,,2,1,Finished\n"
                          b"YY2,Deux,Test,2,,Ecurie CSV,,1,,Retired\n",
        "tours": b"code,numero,temps_ms,position,fiable\n"
                 b"YY1,1,95000,2,0\nYY1,2,90000,1,1\nYY2,1,94000,1,0\nYY2,2,,2,0\n",
        "relais": b"code,numero,pneu,tour_debut,tour_fin\nYY1,1,SOFT,1,2\nYY2,1,HARD,1,2\n",
        "arrets": b"code,numero_tour,duree_ms\nYY2,2,\n",
    }
    supprimer_courses_1950(connexion)


@pytest.fixture
def circuit_a_renommer(connexion):
    """L'application ne peut pas supprimer un circuit : on réutilise toujours le même."""
    def remettre():
        connexion.rollback()
        curseur = connexion.cursor()
        curseur.execute("UPDATE circuit SET nom = 'Circuit web', longueur_km = NULL "
                        "WHERE nom LIKE 'Circuit web%' AND ville = 'Ville web'")
        connexion.commit()
        curseur.close()
    remettre()
    yield {"nom": "Circuit web", "ville": "Ville web", "pays": "Pays web"}
    remettre()


def supprimer_courses_1950(connexion):
    connexion.rollback()
    curseur = connexion.cursor()
    curseur.execute("DELETE FROM course WHERE annee = 1950")
    connexion.commit()
    curseur.close()


@pytest.fixture
def client(connexion):
    """Navigateur de test, avec un compte admin et un compte visiteur dans la base de test."""
    from werkzeug.security import generate_password_hash

    from app import create_app

    curseur = connexion.cursor()
    for role in ("admin", "visiteur"):
        curseur.execute("SELECT id FROM utilisateur WHERE email = %s", (f"{role}@test.local",))
        if not curseur.fetchall():
            curseur.execute("INSERT INTO utilisateur (email, mot_de_passe_hash, role) VALUES (%s, %s, %s)",
                            (f"{role}@test.local", generate_password_hash("motdepasse-test"), role))
    connexion.commit()
    curseur.close()
    return create_app(base=os.environ["DB_NAME_TEST"]).test_client()
