"""Tests de l'import CSV : pas de doublon, et rollback complet en cas d'erreur."""
import pytest

from app.bd import lire, lire_une
from app.importation import ErreurImport, importer_course

COMPTES = """
    SELECT (SELECT COUNT(*) FROM participation p WHERE p.course_id = c.id) AS participations,
           (SELECT COUNT(*) FROM tour t JOIN participation p ON p.id = t.participation_id
            WHERE p.course_id = c.id) AS tours,
           c.nom
    FROM course c WHERE c.annee = 1950 AND c.manche = 1"""


def test_reimport_sans_doublon(connexion, fichiers_csv):
    premier = importer_course(connexion, fichiers_csv)
    second = importer_course(connexion, fichiers_csv)
    assert premier == second
    assert lire(connexion, COMPTES) == [{"participations": 2, "tours": 4, "nom": "Course CSV"}]


def test_cases_vides_deviennent_null(connexion, fichiers_csv):
    course_id = importer_course(connexion, fichiers_csv)
    ligne = lire_une(connexion, "SELECT p.position_arrivee, t.temps_ms, a.duree_ms FROM participation p "
                                "JOIN pilote pi ON pi.id = p.pilote_id "
                                "JOIN tour t ON t.participation_id = p.id AND t.numero = 2 "
                                "JOIN arret_stand a ON a.participation_id = p.id "
                                "WHERE p.course_id = %s AND pi.code = 'YY2'", (course_id,))
    assert ligne == {"position_arrivee": None, "temps_ms": None, "duree_ms": None}


def test_rollback_garde_les_anciennes_donnees(connexion, fichiers_csv):
    """Le dernier tour est refusé par le trigger : tout l'import doit être annulé."""
    importer_course(connexion, fichiers_csv)
    fichiers_csv["course"] = fichiers_csv["course"].replace(b"Course CSV", b"Nom modifie")
    fichiers_csv["tours"] += b"YY2,4,90000,2,1\n"  # la course n'a que 3 tours
    with pytest.raises(ErreurImport, match="Numéro de tour invalide"):
        importer_course(connexion, fichiers_csv)
    assert lire(connexion, COMPTES) == [{"participations": 2, "tours": 4, "nom": "Course CSV"}]


def test_rollback_premiere_importation(connexion, fichiers_csv):
    """Si le premier import échoue, la course ne doit pas exister du tout."""
    fichiers_csv["arrets"] += b"XXX,1,20000\n"  # pilote inconnu, dans le dernier fichier
    with pytest.raises(ErreurImport, match="pilote XXX absent"):
        importer_course(connexion, fichiers_csv)
    assert lire(connexion, COMPTES) == []


def test_colonne_absente(connexion, fichiers_csv):
    fichiers_csv["tours"] = b"code,numero\nYY1,1\n"
    with pytest.raises(ErreurImport, match="colonnes absentes"):
        importer_course(connexion, fichiers_csv)
