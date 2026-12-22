"""Pages d'administration. Toutes sont protégées côté serveur par verifier_admin."""
import re
from datetime import date

import mysql.connector
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from app import get_bd
from app.bd import executer, lire, lire_une
from app.formats import temps
from app.importation import COLONNES, ErreurImport, creer_saison_si_absente, importer_course
from app.public import lire_course, liste_courses

bp = Blueprint("admin", __name__, url_prefix="/admin")

DOUBLON = 1062  # code d'erreur MySQL : une contrainte UNIQUE est violée


@bp.before_request
def verifier_admin():
    """S'exécute avant chaque page /admin : aucune ne peut être oubliée."""
    if g.utilisateur is None:
        flash("Connecte-toi pour accéder à l'administration.", "erreur")
        return redirect(url_for("connexion.connecter"))
    if g.utilisateur["role"] != "admin":
        abort(403)


def lire_entier(champ, nom, mini, maxi, obligatoire=True):
    """Lit un entier du formulaire. Lève ValueError avec un message clair."""
    texte = request.form.get(champ, "").strip()
    if not texte and not obligatoire:
        return None
    if not re.fullmatch(r"[0-9]{1,6}", texte) or not mini <= int(texte) <= maxi:
        raise ValueError(f"{nom} : entre un nombre entier de {mini} à {maxi}.")
    return int(texte)


@bp.get("/")
def tableau():
    return render_template("admin/tableau.html", courses=liste_courses())


# --- Courses ---------------------------------------------------------------

def lire_formulaire_course():
    nom = request.form.get("nom", "").strip()
    if not nom or len(nom) > 100:
        raise ValueError("Nom : entre 1 et 100 caractères.")
    try:
        jour = date.fromisoformat(request.form.get("date_course", ""))
    except ValueError:
        raise ValueError("Date : choisis une date valide.") from None
    annee = lire_entier("annee", "Année", 1950, 2100)
    if jour.year != annee:
        raise ValueError("La date doit être dans l'année de la saison.")
    circuit_id = lire_entier("circuit_id", "Circuit", 1, 999999)
    if not lire_une(get_bd(), "SELECT id FROM circuit WHERE id = %s", (circuit_id,)):
        raise ValueError("Ce circuit n'existe pas.")
    return {"annee": annee, "circuit_id": circuit_id, "nom": nom, "date_course": jour,
            "manche": lire_entier("manche", "Manche", 1, 30),
            "nb_tours": lire_entier("nb_tours", "Nombre de tours", 1, 200)}


@bp.route("/course/ajouter", methods=["GET", "POST"], defaults={"course_id": None})
@bp.route("/course/<int:course_id>/modifier", methods=["GET", "POST"])
def formulaire_course(course_id):
    cnx = get_bd()
    course = lire_course(course_id) if course_id else None
    if request.method == "POST":
        try:
            valeurs = lire_formulaire_course()
            if course_id:
                # Le trigger protège la table tour, pas une baisse de course.nb_tours.
                dernier = lire_une(cnx, "SELECT MAX(t.numero) AS n FROM tour t JOIN participation p "
                                        "ON p.id = t.participation_id WHERE p.course_id = %s", (course_id,))
                if dernier["n"] and valeurs["nb_tours"] < dernier["n"]:
                    raise ValueError(f"Nombre de tours : le tour {dernier['n']} est déjà enregistré.")
            creer_saison_si_absente(cnx, valeurs["annee"])
            champs = tuple(valeurs[c] for c in
                           ("annee", "circuit_id", "manche", "nom", "date_course", "nb_tours"))
            if course_id:
                executer(cnx, "UPDATE course SET annee = %s, circuit_id = %s, manche = %s, nom = %s, "
                              "date_course = %s, nb_tours = %s WHERE id = %s", champs + (course_id,))
            else:
                executer(cnx, "INSERT INTO course (annee, circuit_id, manche, nom, date_course, nb_tours) "
                              "VALUES (%s, %s, %s, %s, %s, %s)", champs)
            cnx.commit()
            flash("Course enregistrée.", "succes")
            return redirect(url_for("admin.tableau"))
        except ValueError as erreur:
            cnx.rollback()
            flash(str(erreur), "erreur")
        except mysql.connector.IntegrityError as erreur:
            cnx.rollback()
            if erreur.errno != DOUBLON:
                raise
            flash("Il existe déjà une course avec cette année et cette manche.", "erreur")
        course = request.form  # on réaffiche ce qui a été saisi
    circuits = lire(cnx, "SELECT id, nom, pays FROM circuit ORDER BY nom")
    return render_template("admin/course.html", course=course, course_id=course_id, circuits=circuits)


@bp.route("/course/<int:course_id>/supprimer", methods=["GET", "POST"])
def supprimer_course(course_id):
    """GET affiche la confirmation, seul POST supprime."""
    course = lire_course(course_id)
    if request.method == "POST":
        executer(get_bd(), "DELETE FROM course WHERE id = %s", (course_id,))
        get_bd().commit()
        flash(f"« {course['nom']} {course['annee']} » est supprimée.", "succes")
        return redirect(url_for("admin.tableau"))
    total = lire_une(get_bd(), """
        SELECT COUNT(DISTINCT p.id) AS participations, COUNT(t.numero) AS tours
        FROM participation p
        LEFT JOIN tour t ON t.participation_id = p.id
        WHERE p.course_id = %s""", (course_id,))
    return render_template("admin/supprimer.html", course=course, total=total)


# --- Import CSV ------------------------------------------------------------

@bp.route("/importer", methods=["GET", "POST"])
def importer():
    if request.method == "POST":
        fichiers = {nom: request.files.get(nom) for nom in COLONNES}
        absents = [f"{nom}.csv" for nom, f in fichiers.items() if not f or not f.filename]
        if absents:
            flash("Fichiers à ajouter : " + ", ".join(absents) + ".", "erreur")
        else:
            try:
                course_id = importer_course(get_bd(), {nom: f.read() for nom, f in fichiers.items()})
                flash("Course importée.", "succes")
                return redirect(url_for("public.detail_course", course_id=course_id))
            except ErreurImport as erreur:
                flash(f"Import annulé, rien n'a été enregistré. {erreur}", "erreur")
    return render_template("admin/importer.html", colonnes=COLONNES)


# --- Correction d'un tour --------------------------------------------------

@bp.get("/course/<int:course_id>/tours")
def tours(course_id):
    course = lire_course(course_id)
    pilotes = lire(get_bd(), """
        SELECT p.id, pi.code, pi.prenom, pi.nom
        FROM participation p
        JOIN pilote pi ON pi.id = p.pilote_id
        WHERE p.course_id = %s ORDER BY pi.nom""", (course_id,))
    choix = request.args.get("participation", type=int)
    if choix not in [p["id"] for p in pilotes]:
        choix = pilotes[0]["id"] if pilotes else None
    lignes = lire(get_bd(), "SELECT numero, temps_ms, position, fiable FROM tour "
                            "WHERE participation_id = %s ORDER BY numero", (choix,))
    return render_template("admin/tours.html", course=course, pilotes=pilotes, choix=choix, tours=lignes)


def lire_temps():
    """Convertit 1:37.284 en millisecondes. Un champ vide devient NULL."""
    texte = request.form.get("temps", "").strip()
    if not texte:
        return None
    trouve = re.fullmatch(r"([0-9]{1,2}):([0-5][0-9])[.,]([0-9]{3})", texte)
    if not trouve:
        raise ValueError("Temps : utilise le format 1:37.284, ou laisse vide s'il est inconnu.")
    minutes, secondes, milliemes = map(int, trouve.groups())
    if minutes + secondes + milliemes == 0:
        raise ValueError("Temps : il doit être supérieur à zéro.")
    return minutes * 60000 + secondes * 1000 + milliemes


@bp.route("/participation/<int:participation_id>/tour/<int:numero>", methods=["GET", "POST"])
def corriger_tour(participation_id, numero):
    cnx = get_bd()
    tour = lire_une(cnx, """
        SELECT t.numero, t.temps_ms, t.position, t.fiable, p.course_id,
               pi.prenom, pi.nom, c.nom AS course, c.annee
        FROM tour t
        JOIN participation p ON p.id = t.participation_id
        JOIN pilote pi       ON pi.id = p.pilote_id
        JOIN course c        ON c.id = p.course_id
        WHERE t.participation_id = %s AND t.numero = %s""", (participation_id, numero)) or abort(404)
    saisie = {"temps": temps(tour["temps_ms"]) if tour["temps_ms"] is not None else "",
              "position": tour["position"], "fiable": tour["fiable"]}
    if request.method == "POST":
        try:
            executer(cnx, "UPDATE tour SET temps_ms = %s, position = %s, fiable = %s "
                          "WHERE participation_id = %s AND numero = %s",
                     (lire_temps(), lire_entier("position", "Position", 1, 30, obligatoire=False),
                      "fiable" in request.form, participation_id, numero))
            cnx.commit()
            flash(f"Tour {numero} corrigé.", "succes")
            return redirect(url_for("admin.tours", course_id=tour["course_id"],
                                    participation=participation_id))
        except ValueError as erreur:
            flash(str(erreur), "erreur")
            saisie = request.form
    return render_template("admin/tour.html", tour=tour, saisie=saisie, participation_id=participation_id)
