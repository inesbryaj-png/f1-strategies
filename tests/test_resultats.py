"""Tests des courses importées sans tours : fichiers data/resultats_*.csv et leur import."""
from collections import defaultdict

import pytest

from app.bd import lire, lire_une
from app.formats import CAUSES, STATUTS
from app.importation import ErreurImport, importer_course, lire_csv
from scripts.importer_resultats import RACINE, importer_resultats, lire_resultats

COURSES_1950 = """
    SELECT c.manche, c.nom, COUNT(DISTINCT p.id) AS participations, COUNT(t.numero) AS tours
    FROM course c
    LEFT JOIN participation p ON p.course_id = c.id
    LEFT JOIN tour t          ON t.participation_id = p.id
    WHERE c.annee = 1950
    GROUP BY c.id, c.manche, c.nom ORDER BY c.manche"""


@pytest.fixture(scope="module")
def vrais_resultats():
    return lire_resultats(RACINE / "data")


@pytest.fixture
def resultats(fichiers_csv):
    """Deux courses FICTIVES de 1950, sans tours."""
    course = lire_csv("course", fichiers_csv["course"])[0]
    participations = lire_csv("participations", fichiers_csv["participations"])
    return [(course, participations), ({**course, "manche": "2", "nom": "Course 2"}, participations)]


# --- Fichiers du dossier data/ ---------------------------------------------

def test_fichiers_complets(vrais_resultats):
    assert len(vrais_resultats) == 438
    assert {int(c["annee"]) for c, _ in vrais_resultats} == set(range(2005, 2027))
    assert all(len(participations) >= 18 for _, participations in vrais_resultats)
    # Les courses qui ont des tours viennent de leur propre dossier.
    assert not any((RACINE / "data" / f"{c['annee']}_{int(c['manche']):02}").exists() for c, _ in vrais_resultats)


def test_un_code_par_pilote(vrais_resultats):
    noms = defaultdict(set)
    for _, participations in vrais_resultats:
        for p in participations:
            noms[p["code"]].add((p["prenom"], p["nom"]))
    assert all(len(code) == 3 and len(n) == 1 for code, n in noms.items())
    assert len({n for groupe in noms.values() for n in groupe}) == len(noms)


def test_statuts_traduits(vrais_resultats):
    statuts = {p["statut"] for _, participations in vrais_resultats for p in participations}
    assert statuts <= set(STATUTS) | set(CAUSES)


# --- Import ----------------------------------------------------------------

def test_import_puis_relance(connexion, resultats):
    assert importer_resultats(connexion, resultats) == (2, 0, [])
    attendu = [{"manche": 1, "nom": "Course CSV", "participations": 2, "tours": 0},
               {"manche": 2, "nom": "Course 2", "participations": 2, "tours": 0}]
    assert lire(connexion, COURSES_1950) == attendu
    assert importer_resultats(connexion, resultats) == (0, 2, [])
    assert lire(connexion, COURSES_1950) == attendu


def test_garde_une_course_qui_a_ses_tours(connexion, fichiers_csv, resultats):
    importer_course(connexion, fichiers_csv)
    assert importer_resultats(connexion, resultats) == (1, 1, [])
    assert lire_une(connexion, COURSES_1950)["tours"] == 4


def test_une_erreur_n_annule_que_sa_course(connexion, resultats):
    course, participations = resultats[0]
    resultats[0] = (course, [{**p, "position_depart": "1"} for p in participations])
    importees, deja_la, erreurs = importer_resultats(connexion, resultats)
    assert (importees, deja_la, len(erreurs)) == (1, 0, 1) and "même place sur la grille" in erreurs[0]
    assert [c["manche"] for c in lire(connexion, COURSES_1950)] == [2]


def test_cinq_csv_exigent_des_tours(connexion, fichiers_csv):
    """Un fichier de tours vide est un oubli, pas une course sans tours."""
    fichiers_csv["tours"] = b"code,numero,temps_ms,position,fiable\n"
    with pytest.raises(ErreurImport, match="tours.csv est vide"):
        importer_course(connexion, fichiers_csv)
