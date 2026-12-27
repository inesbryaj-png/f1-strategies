"""Pages d'administration. Toutes sont protégées côté serveur par verifier_admin."""
import re
from datetime import date
from decimal import Decimal

import mysql.connector
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from app import get_bd
from app.bd import executer, lire, lire_une
from app.controles import controler
from app.formats import temps
from app.importation import COLONNES, ErreurImport, creer_saison_si_absente, importer_course
from app.public import choisir_saison, lire_course, liste_courses

bp = Blueprint("admin", __name__, url_prefix="/admin")

DOUBLON = 1062  # code d'erreur MySQL : une contrainte UNIQUE est violée
TAILLES_CIRCUIT = {"nom": 100, "ville": 100, "pays": 60}  # tailles des colonnes de la table circuit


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
    annees, annee = choisir_saison()
    return render_template("admin/tableau.html", courses=liste_courses(annee), annees=annees, annee=annee)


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
            return redirect(url_for("admin.tableau", annee=valeurs["annee"]))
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
        return redirect(url_for("admin.tableau", annee=course["annee"]))
    total = lire_une(get_bd(), """
        SELECT COUNT(DISTINCT p.id) AS participations, COUNT(t.numero) AS tours
        FROM participation p
        LEFT JOIN tour t ON t.participation_id = p.id
        WHERE p.course_id = %s""", (course_id,))
    return render_template("admin/supprimer.html", course=course, total=total)


# --- Circuits --------------------------------------------------------------

@bp.get("/circuits")
def circuits():
    lignes = lire(get_bd(), """
        SELECT ci.id, ci.nom, ci.ville, ci.pays, ci.longueur_km, COUNT(c.id) AS nb_courses
        FROM circuit ci
        LEFT JOIN course c ON c.circuit_id = ci.id
        GROUP BY ci.id, ci.nom, ci.ville, ci.pays, ci.longueur_km
        ORDER BY ci.nom""")
    return render_template("admin/circuits.html", circuits=lignes)


def lire_formulaire_circuit():
    valeurs = {}
    for champ, nom in (("nom", "Nom"), ("ville", "Ville"), ("pays", "Pays")):
        valeurs[champ] = request.form.get(champ, "").strip()
        if not valeurs[champ] or len(valeurs[champ]) > TAILLES_CIRCUIT[champ]:
            raise ValueError(f"{nom} : entre 1 et {TAILLES_CIRCUIT[champ]} caractères.")
    texte = request.form.get("longueur_km", "").strip().replace(",", ".")
    if texte and not re.fullmatch(r"[0-9]{1,2}([.][0-9]{1,3})?", texte):
        raise ValueError("Longueur : écris par exemple 5,412, ou laisse vide si elle est inconnue.")
    valeurs["longueur_km"] = Decimal(texte) if texte else None
    if valeurs["longueur_km"] == 0:
        raise ValueError("Longueur : elle doit être supérieure à zéro.")
    return valeurs


@bp.route("/circuit/ajouter", methods=["GET", "POST"], defaults={"circuit_id": None})
@bp.route("/circuit/<int:circuit_id>/modifier", methods=["GET", "POST"])
def formulaire_circuit(circuit_id):
    cnx = get_bd()
    circuit = None
    if circuit_id:
        circuit = lire_une(cnx, "SELECT * FROM circuit WHERE id = %s", (circuit_id,)) or abort(404)
    if request.method == "POST":
        try:
            valeurs = lire_formulaire_circuit()
            champs = (valeurs["nom"], valeurs["ville"], valeurs["pays"])
            # La table n'a pas de contrainte UNIQUE sur ces trois colonnes.
            double = lire_une(cnx, "SELECT id FROM circuit WHERE nom = %s AND ville = %s AND pays = %s",
                              champs)
            if double and double["id"] != circuit_id:
                raise ValueError("Ce circuit existe déjà.")
            if circuit_id:
                executer(cnx, "UPDATE circuit SET nom = %s, ville = %s, pays = %s, longueur_km = %s "
                              "WHERE id = %s", champs + (valeurs["longueur_km"], circuit_id))
            else:
                executer(cnx, "INSERT INTO circuit (nom, ville, pays, longueur_km) "
                              "VALUES (%s, %s, %s, %s)", champs + (valeurs["longueur_km"],))
            cnx.commit()
            flash("Circuit enregistré.", "succes")
            return redirect(url_for("admin.circuits"))
        except ValueError as erreur:
            cnx.rollback()
            flash(str(erreur), "erreur")
        circuit = request.form  # on réaffiche ce qui a été saisi
    return render_template("admin/circuit.html", circuit=circuit, circuit_id=circuit_id,
                           tailles=TAILLES_CIRCUIT)


# --- Contrôle des données --------------------------------------------------

@bp.get("/course/<int:course_id>/controles")
def controles(course_id):
    course = lire_course(course_id)
    resultats = controler(get_bd(), course_id)
    resultats.sort(key=lambda c: not c["anomalies"])  # ceux qui ont trouvé quelque chose d'abord
    return render_template("admin/controles.html", course=course, controles=resultats)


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
                return redirect(url_for("admin.controles", course_id=course_id))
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
