"""Tests de la base : trigger, procédure, vues, contraintes et droits."""
import mysql.connector
import pytest


def lire(connexion, sql, valeurs=()):
    cur = connexion.cursor()
    cur.execute(sql, valeurs)
    lignes = cur.fetchall()
    cur.close()
    return lignes


@pytest.mark.parametrize("numero", [-1, 0, 6])
def test_trigger_refuse_insert(connexion, course, numero):
    with pytest.raises(mysql.connector.Error) as erreur:
        connexion.cursor().execute(
            "INSERT INTO tour (participation_id, numero, fiable) VALUES (%s, %s, FALSE)",
            (course["participation2"], numero))
    assert erreur.value.sqlstate == "45000"


@pytest.mark.parametrize("numero", [-1, 0, 6])
def test_trigger_refuse_update(connexion, course, numero):
    with pytest.raises(mysql.connector.Error) as erreur:
        connexion.cursor().execute(
            "UPDATE tour SET numero = %s WHERE participation_id = %s AND numero = 3",
            (numero, course["participation2"]))
    assert erreur.value.sqlstate == "45000"


def test_trigger_accepte_dernier_tour(connexion, course):
    cur = connexion.cursor()
    cur.execute("INSERT INTO tour (participation_id, numero, fiable) VALUES (%s, 5, FALSE)",
                (course["participation2"],))
    assert cur.rowcount == 1


def test_procedure_comparer_pilotes(connexion, course):
    cur = connexion.cursor()
    cur.callproc("comparer_pilotes", (course["course"], course["pilote1"], course["pilote2"]))
    lignes = [tuple(l) for resultat in cur.stored_results() for l in resultat.fetchall()]
    assert lignes == [
        (1, 95000, 96000, -1000),
        (2, 90000, 90500, -500),
        (3, 91000, 90800, 200),
        (4, 88000, None, None),   # le pilote 2 a abandonné
        (5, None, None, None),    # temps inconnu : NULL, jamais 0
    ]


def test_procedure_refuse_pilote_absent(connexion, course):
    with pytest.raises(mysql.connector.Error) as erreur:
        connexion.cursor().callproc("comparer_pilotes", (course["course"], course["pilote1"], -1))
    assert erreur.value.sqlstate == "45000"


def test_vue_arrets_exclut_plus_de_60_secondes(connexion, course):
    lignes = lire(connexion, "SELECT nb_arrets, duree_moyenne_ms FROM vue_arrets_ecurie "
                             "WHERE course_id = %s", (course["course"],))
    assert [(n, float(m)) for n, m in lignes] == [(2, 42000.0)]  # 60000 et 24000


def test_vue_temps_pneu_tours_fiables(connexion, course):
    lignes = lire(connexion, "SELECT pneu, age_pneu, nb_tours, temps_moyen_ms FROM vue_temps_pneu "
                             "WHERE course_id = %s ORDER BY pneu, age_pneu", (course["course"],))
    assert [(p, a, n, float(m)) for p, a, n, m in lignes] == [
        ("HARD", 1, 1, 88000.0), ("SOFT", 2, 2, 90250.0), ("SOFT", 3, 2, 90900.0)]


def test_vue_places(connexion, course):
    lignes = lire(connexion, "SELECT code, places_gagnees FROM vue_places "
                             "WHERE course_id = %s ORDER BY code", (course["course"],))
    assert lignes == [("ZZ1", 2), ("ZZ2", None)]


def test_check_relais(connexion, course):
    with pytest.raises(mysql.connector.Error) as erreur:
        connexion.cursor().execute(
            "INSERT INTO relais (participation_id, numero, pneu, tour_debut, tour_fin) "
            "VALUES (%s, 9, 'HARD', 4, 3)", (course["participation1"],))
    assert "ck_relais_tours" in erreur.value.msg


def test_suppression_en_cascade(connexion, course):
    connexion.cursor().execute("DELETE FROM course WHERE id = %s", (course["course"],))
    for table in ("tour", "relais", "arret_stand"):
        assert lire(connexion, f"SELECT COUNT(*) FROM {table} WHERE participation_id IN (%s, %s)",
                    (course["participation1"], course["participation2"])) == [(0,)]


@pytest.mark.parametrize("requete", [
    "DROP TABLE tour",
    "CREATE TABLE essai (id INT)",
    "DELETE FROM utilisateur",
    "UPDATE utilisateur SET role = 'admin'",
])
def test_droits_limites(connexion, requete):
    with pytest.raises(mysql.connector.Error) as erreur:
        connexion.cursor().execute(requete)
    assert erreur.value.errno == 1142  # commande refusée à cet utilisateur
