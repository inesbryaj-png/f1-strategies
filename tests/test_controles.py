"""Tests des requêtes de contrôle : chacune doit trouver l'anomalie qu'elle cherche."""
import pytest

from app.bd import executer, lire, lire_une
from app.controles import controler, lire_controles
from app.importation import ErreurImport, importer_course

NB_COURSES_1950 = "SELECT COUNT(*) AS n FROM course WHERE annee = 1950"


def anomalies(cnx, course_id):
    """Renvoie {titre: [détails]} pour les contrôles qui trouvent quelque chose."""
    return {c["titre"]: [a["detail"] for a in c["anomalies"]]
            for c in controler(cnx, course_id) if c["anomalies"]}


def ajouter_pilote(cnx, course, depart=2, arrivee=2, tours=(1, 2, 3), temps=91000, position=3,
                   relais=((1, 1, 3),), arrets=()):
    """Ajoute ZZ3 à la course fictive de conftest.py. Par défaut, ses données sont correctes."""
    pilote = executer(cnx, "INSERT INTO pilote (code, prenom, nom, numero) VALUES ('ZZ3', 'Pilote', 'Test 3', 3)")
    p3 = executer(cnx, "INSERT INTO participation (course_id, pilote_id, ecurie_id, position_depart, "
                       "position_arrivee, statut) VALUES (%s, %s, %s, %s, %s, 'test')",
                  (course["course"], pilote, course["ecurie"], depart, arrivee))
    for numero in tours:
        executer(cnx, "INSERT INTO tour (participation_id, numero, temps_ms, position, fiable) "
                      "VALUES (%s, %s, %s, %s, TRUE)", (p3, numero, temps, position))
    for numero, debut, fin in relais:
        executer(cnx, "INSERT INTO relais (participation_id, numero, pneu, tour_debut, tour_fin) "
                      "VALUES (%s, %s, 'HARD', %s, %s)", (p3, numero, debut, fin))
    for numero, duree in arrets:
        executer(cnx, "INSERT INTO arret_stand (participation_id, numero_tour, duree_ms) "
                      "VALUES (%s, %s, %s)", (p3, numero, duree))


def test_fichier_sql_bien_lu():
    controles = lire_controles()
    gravites = [c["gravite"] for c in controles]
    assert (gravites.count("erreur"), gravites.count("avertissement")) == (8, 5)
    assert all(c["sql"].startswith("SELECT") and ";" not in c["sql"] for c in controles)


def test_course_correcte(connexion, course):
    ajouter_pilote(connexion, course)
    assert anomalies(connexion, course["course"]) == {}


@pytest.mark.parametrize("titre, erreur", [
    ("Tours manquants", {"tours": (1, 3)}),
    ("Pilote classé sans aucun tour", {"tours": (), "relais": ()}),
    ("Classement incohérent", {"arrivee": 1}),   # place en double
    ("Classement incohérent", {"arrivee": 3}),   # place 2 absente
    ("Deux pilotes à la même place sur la grille", {"depart": 3}),
    ("Relais qui ne se suivent pas", {"relais": ((1, 1, 1), (2, 3, 3))}),   # trou
    ("Relais qui ne se suivent pas", {"relais": ((1, 1, 2), (2, 2, 3))}),   # chevauchement
    ("Relais qui ne se suivent pas", {"relais": ((1, 2, 3),)}),             # le premier tour manque
    ("Relais et tours qui ne finissent pas ensemble", {"relais": ((1, 1, 2),)}),
    ("Arrêt pendant un tour qui n'existe pas", {"arrets": ((4, 24000),)}),
    ("Durée négative ou nulle", {"temps": 0}),
    ("Durée négative ou nulle", {"arrets": ((2, -5),)}),
    ("Deux pilotes à la même position au même tour", {"position": 1}),
    ("Tour fiable au temps suspect", {"temps": 61000}),   # 1:01 tapé au lieu de 1:31
])
def test_anomalie_trouvee(connexion, course, titre, erreur):
    ajouter_pilote(connexion, course, **erreur)
    assert titre in anomalies(connexion, course["course"])


def test_vainqueur_sans_tous_ses_tours(connexion, course):
    executer(connexion, "UPDATE course SET nb_tours = 6 WHERE id = %s", (course["course"],))
    assert anomalies(connexion, course["course"]) == {
        "Vainqueur sans tous ses tours": ["5 tours enregistrés sur 6"]}


def test_course_sans_donnees(connexion, course):
    executer(connexion, "DELETE FROM participation WHERE course_id = %s", (course["course"],))
    assert anomalies(connexion, course["course"]) == {"Course sans données": ["aucun pilote enregistré"]}


def test_resultats_sans_tours(connexion, course):
    """Sans aucun tour dans toute la course, un pilote classé sans tour n'est pas une erreur."""
    executer(connexion, "DELETE FROM participation WHERE course_id = %s", (course["course"],))
    executer(connexion, "INSERT INTO participation (course_id, pilote_id, ecurie_id, position_arrivee, statut) "
                        "VALUES (%s, %s, %s, 1, 'test')", (course["course"], course["pilote1"], course["ecurie"]))
    assert anomalies(connexion, course["course"]) == {"Résultats sans aucun tour": ["1 pilotes, aucun tour"]}


# --- Contrôles pendant l'import --------------------------------------------

def test_import_annule_par_un_controle(connexion, fichiers_csv):
    """MySQL accepte ces lignes (aucune contrainte violée), mais le contrôle annule tout."""
    fichiers_csv["participations"] = fichiers_csv["participations"].replace(b",,1,,Retired", b",,1,1,Finished")
    with pytest.raises(ErreurImport, match="Classement incohérent"):
        importer_course(connexion, fichiers_csv)
    assert lire_une(connexion, NB_COURSES_1950)["n"] == 0


def test_reimport_annule_garde_les_anciennes_donnees(connexion, fichiers_csv):
    course_id = importer_course(connexion, fichiers_csv)
    fichiers_csv["tours"] = fichiers_csv["tours"].replace(b"YY1,1,95000,2,0\n", b"")
    with pytest.raises(ErreurImport, match="Tours manquants.*YY1"):
        importer_course(connexion, fichiers_csv)
    tours = lire(connexion, "SELECT t.numero FROM tour t JOIN participation p ON p.id = t.participation_id "
                            "JOIN pilote pi ON pi.id = p.pilote_id "
                            "WHERE p.course_id = %s AND pi.code = 'YY1' ORDER BY t.numero", (course_id,))
    assert [t["numero"] for t in tours] == [1, 2]


def test_avertissement_ne_bloque_pas(connexion, fichiers_csv):
    """YY1 gagne avec 2 tours sur 3 : l'import est gardé, l'anomalie est signalée."""
    course_id = importer_course(connexion, fichiers_csv)
    assert anomalies(connexion, course_id) == {"Vainqueur sans tous ses tours": ["2 tours enregistrés sur 3"]}
