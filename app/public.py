"""Pages publiques : accueil, détail d'une course, comparaison, statistiques."""
from flask import Blueprint, abort, render_template, request

from app import get_bd
from app.bd import lire, lire_une
from app.formats import PNEUS

bp = Blueprint("public", __name__)


def liste_courses(annee=None, avec_tours=False):
    """Courses d'une saison (ou toutes). a_des_tours vaut 0 si on a seulement les résultats."""
    return lire(get_bd(), """
        SELECT * FROM (
            SELECT c.id, c.annee, c.manche, c.nom, c.date_course, c.nb_tours,
                   ci.nom AS circuit, ci.ville, ci.pays,
                   EXISTS (SELECT 1 FROM participation p JOIN tour t ON t.participation_id = p.id
                           WHERE p.course_id = c.id) AS a_des_tours
            FROM course c
            JOIN circuit ci ON ci.id = c.circuit_id
        ) AS liste
        WHERE (%s IS NULL OR annee = %s) AND (a_des_tours OR NOT %s)
        ORDER BY date_course DESC""", (annee, annee, avec_tours))


def choisir_saison():
    """Renvoie les saisons qui ont des courses, et celle de l'adresse (?annee=...) ou la dernière."""
    annees = [s["annee"] for s in lire(get_bd(), "SELECT DISTINCT annee FROM course ORDER BY annee DESC")]
    annee = request.args.get("annee", type=int)
    return annees, annee if annee in annees else (annees[0] if annees else None)


def lire_course(course_id):
    """Renvoie la course, ou une erreur 404."""
    course = lire_une(get_bd(), """
        SELECT c.*, ci.nom AS circuit, ci.ville, ci.pays, ci.longueur_km
        FROM course c
        JOIN circuit ci ON ci.id = c.circuit_id
        WHERE c.id = %s""", (course_id,))
    return course or abort(404)


def course_choisie(courses):
    """Course demandée dans l'adresse (?course=...), sinon la plus récente."""
    if "course" in request.args:
        course = lire_course(request.args.get("course", type=int))
        if course["id"] not in [c["id"] for c in courses]:
            courses.append(course)  # course sans tours : on l'ajoute au menu
        return course
    return courses[0] if courses else None


def lire_resultats(course_id):
    """Résultats d'une course dans l'ordre d'arrivée, avec les relais de chaque pilote."""
    # Cette requête utilise l'index idx_participation_arrivee.
    resultats = lire(get_bd(), """
        SELECT p.id, p.position_depart, p.position_arrivee, p.statut,
               pi.code, pi.prenom, pi.nom, e.nom AS ecurie
        FROM participation p
        JOIN pilote pi ON pi.id = p.pilote_id
        JOIN ecurie e  ON e.id = p.ecurie_id
        WHERE p.course_id = %s
        ORDER BY p.position_arrivee""", (course_id,))
    # MySQL place les NULL en premier : on met les non classés à la fin.
    resultats.sort(key=lambda r: r["position_arrivee"] is None)

    relais = lire(get_bd(), """
        SELECT r.participation_id, r.numero, r.pneu, r.tour_debut, r.tour_fin
        FROM relais r
        JOIN participation p ON p.id = r.participation_id
        WHERE p.course_id = %s
        ORDER BY r.participation_id, r.numero""", (course_id,))
    for resultat in resultats:
        resultat["relais"] = [r for r in relais if r["participation_id"] == resultat["id"]]
    return resultats


def pneus_utilises(resultats):
    """Types de pneus présents dans ces résultats, du plus tendre au plus dur."""
    return [p for p in PNEUS if any(r["pneu"] == p for pilote in resultats for r in pilote["relais"])]


@bp.get("/")
def accueil():
    annees, annee = choisir_saison()
    analysees = liste_courses(avec_tours=True)
    # En haut de la page : les pneus des cinq premiers de la dernière course analysée.
    premiers = lire_resultats(analysees[0]["id"])[:5] if analysees else []
    total = lire_une(get_bd(), "SELECT COUNT(*) AS n FROM course")["n"]
    return render_template("accueil.html", analysees=analysees, premiers=premiers, total=total,
                           pneus=pneus_utilises(premiers),
                           courses=liste_courses(annee), annees=annees, annee=annee)


@bp.get("/course/<int:course_id>")
def detail_course(course_id):
    course = lire_course(course_id)
    resultats = lire_resultats(course_id)

    arrets = lire(get_bd(), """
        SELECT pi.code, pi.prenom, pi.nom, e.nom AS ecurie, a.numero_tour, a.duree_ms
        FROM arret_stand a
        JOIN participation p ON p.id = a.participation_id
        JOIN pilote pi       ON pi.id = p.pilote_id
        JOIN ecurie e        ON e.id = p.ecurie_id
        WHERE p.course_id = %s
        ORDER BY a.numero_tour, pi.code""", (course_id,))
    pneus = pneus_utilises(resultats)
    return render_template("course.html", course=course, resultats=resultats,
                           arrets=arrets, pneus=pneus)


@bp.get("/comparaison")
def comparaison():
    courses = liste_courses(avec_tours=True)
    course = course_choisie(courses)
    pilotes, choisis, tours, message = [], [], [], None
    if course:
        pilotes = lire(get_bd(), """
            SELECT pi.id, pi.code, pi.prenom, pi.nom
            FROM participation p
            JOIN pilote pi ON pi.id = p.pilote_id
            WHERE p.course_id = %s
            ORDER BY p.position_arrivee IS NULL, p.position_arrivee""", (course["id"],))
        par_id = {p["id"]: p for p in pilotes}
        # Par défaut : les deux premiers. Un pilote absent de cette course est ignoré.
        defaut = [p["id"] for p in pilotes[:2]] + [None, None]
        choisis = [par_id.get(request.args.get("p1", defaut[0], type=int)),
                   par_id.get(request.args.get("p2", defaut[1], type=int))]
        if None in choisis:
            message = "Choisis deux pilotes qui participent à cette course."
        elif choisis[0] == choisis[1]:
            message = "Choisis deux pilotes différents."
        else:
            curseur = get_bd().cursor()
            curseur.callproc("comparer_pilotes", (course["id"], choisis[0]["id"], choisis[1]["id"]))
            for resultat in curseur.stored_results():
                tours = [dict(zip(resultat.column_names, ligne)) for ligne in resultat.fetchall()]
            curseur.close()
    return render_template("comparaison.html", courses=courses, course=course, pilotes=pilotes,
                           choisis=choisis, tours=tours, message=message)


@bp.get("/statistiques")
def statistiques():
    courses = liste_courses(avec_tours=True)
    course = course_choisie(courses)
    arrets, exclus, pneus, places = [], None, [], []
    if course:
        cle = (course["id"],)
        arrets = lire(get_bd(), """
            SELECT ecurie, nb_arrets, duree_moyenne_ms FROM vue_arrets_ecurie
            WHERE course_id = %s ORDER BY duree_moyenne_ms""", cle)
        exclus = lire_une(get_bd(), """
            SELECT COALESCE(SUM(a.duree_ms > 60000), 0) AS trop_longs,
                   COALESCE(SUM(a.duree_ms IS NULL), 0) AS inconnus
            FROM arret_stand a
            JOIN participation p ON p.id = a.participation_id
            WHERE p.course_id = %s""", cle)
        pneus = lire(get_bd(), """
            SELECT pneu, age_pneu, nb_tours, temps_moyen_ms FROM vue_temps_pneu
            WHERE course_id = %s ORDER BY pneu, age_pneu""", cle)
        places = lire(get_bd(), """
            SELECT code, prenom, nom, ecurie, position_depart, position_arrivee, places_gagnees
            FROM vue_places WHERE course_id = %s
            ORDER BY places_gagnees IS NULL, places_gagnees DESC, position_arrivee""", cle)
        # AVG renvoie un DECIMAL : on le convertit pour le graphique.
        for ligne in arrets:
            ligne["duree_moyenne_ms"] = float(ligne["duree_moyenne_ms"])
        for ligne in pneus:
            ligne["temps_moyen_ms"] = float(ligne["temps_moyen_ms"])
    return render_template("statistiques.html", courses=courses, course=course, arrets=arrets,
                           exclus=exclus, pneus=pneus, places=places)
