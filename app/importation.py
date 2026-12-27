"""Import d'une course depuis cinq CSV, dans une seule transaction.

Utilisé par scripts/importer_csv.py et par la page d'administration.
scripts/importer_resultats.py utilise la même transaction, pour des courses sans tours.
Réimporter une course remplace ses données : il n'y a jamais de doublon.
"""
import csv
import io
from datetime import date

import mysql.connector

from app.bd import executer, lire_une
from app.controles import controler

COLONNES = {
    "course": ["annee", "manche", "nom", "date_course", "nb_tours",
               "circuit", "ville", "pays", "longueur_km"],
    "participations": ["code", "prenom", "nom", "numero", "nationalite", "ecurie",
                       "ecurie_pays", "position_depart", "position_arrivee", "statut"],
    "tours": ["code", "numero", "temps_ms", "position", "fiable"],
    "relais": ["code", "numero", "pneu", "tour_debut", "tour_fin"],
    "arrets": ["code", "numero_tour", "duree_ms"],
}


class ErreurImport(Exception):
    """Erreur avec un message que l'on peut montrer à l'utilisateur."""


def lire_csv(nom, contenu, colonnes=None):
    """Lit un CSV (octets) et vérifie ses colonnes. Une case vide devient None."""
    colonnes = colonnes or COLONNES[nom]
    try:
        texte = contenu.decode("utf-8-sig")
        lecteur = csv.DictReader(io.StringIO(texte), strict=True)
        absentes = [c for c in colonnes if c not in (lecteur.fieldnames or [])]
        if absentes:
            raise ErreurImport(f"{nom}.csv : colonnes absentes : {', '.join(absentes)}.")
        return [{c: (ligne[c] or "").strip() or None for c in colonnes} for ligne in lecteur]
    except (UnicodeDecodeError, csv.Error):
        raise ErreurImport(f"{nom}.csv n'est pas un fichier CSV en UTF-8.") from None


def entier(ligne, colonne, fichier):
    """Convertit une case en entier. Une case vide reste None (NULL dans MySQL)."""
    if ligne[colonne] is None:
        return None
    try:
        return int(ligne[colonne])
    except ValueError:
        raise ErreurImport(
            f"{fichier}.csv : « {ligne[colonne]} » n'est pas un entier ({colonne}).") from None


def trouver_circuit(cnx, course):
    """Renvoie l'id du circuit, en le créant s'il n'existe pas."""
    cle = (course["circuit"], course["ville"], course["pays"])
    circuit = lire_une(cnx, "SELECT id FROM circuit WHERE nom = %s AND ville = %s AND pays = %s", cle)
    if circuit:
        return circuit["id"]
    return executer(cnx, "INSERT INTO circuit (nom, ville, pays, longueur_km) VALUES (%s, %s, %s, %s)",
                    cle + (course["longueur_km"],))


def creer_saison_si_absente(cnx, annee):
    if not lire_une(cnx, "SELECT annee FROM saison WHERE annee = %s", (annee,)):
        executer(cnx, "INSERT INTO saison (annee) VALUES (%s)", (annee,))


def enregistrer_course(cnx, course):
    """Crée la course, ou la met à jour et efface ses anciennes données."""
    annee, manche = entier(course, "annee", "course"), entier(course, "manche", "course")
    nb_tours = entier(course, "nb_tours", "course")
    if nb_tours is None or nb_tours < 1:
        raise ErreurImport("course.csv : nb_tours doit être au moins 1.")
    try:
        date_course = date.fromisoformat(course["date_course"] or "")
    except ValueError:
        raise ErreurImport("course.csv : date_course doit être au format AAAA-MM-JJ.") from None

    creer_saison_si_absente(cnx, annee)
    circuit_id = trouver_circuit(cnx, course)
    existante = lire_une(cnx, "SELECT id FROM course WHERE annee = %s AND manche = %s", (annee, manche))
    if existante:
        # Les tours, relais et arrêts partent avec les participations (CASCADE).
        executer(cnx, "DELETE FROM participation WHERE course_id = %s", (existante["id"],))
        executer(cnx, "UPDATE course SET circuit_id = %s, nom = %s, date_course = %s, nb_tours = %s "
                      "WHERE id = %s",
                 (circuit_id, course["nom"], date_course, nb_tours, existante["id"]))
        return existante["id"]
    return executer(cnx, "INSERT INTO course (annee, circuit_id, manche, nom, date_course, nb_tours) "
                         "VALUES (%s, %s, %s, %s, %s, %s)",
                    (annee, circuit_id, manche, course["nom"], date_course, nb_tours))


def enregistrer_participation(cnx, course_id, ligne):
    # Si l'écurie ou le pilote existe déjà (clé UNIQUE), on le met à jour.
    # COALESCE garde l'ancienne valeur quand le CSV n'en donne pas.
    executer(cnx, "INSERT INTO ecurie (nom, pays) VALUES (%s, %s) AS nouveau "
                  "ON DUPLICATE KEY UPDATE pays = COALESCE(nouveau.pays, ecurie.pays)",
             (ligne["ecurie"], ligne["ecurie_pays"]))
    executer(cnx, "INSERT INTO pilote (code, prenom, nom, numero, nationalite) "
                  "VALUES (%s, %s, %s, %s, %s) AS nouveau "
                  "ON DUPLICATE KEY UPDATE prenom = nouveau.prenom, nom = nouveau.nom, "
                  "numero = nouveau.numero, "
                  "nationalite = COALESCE(nouveau.nationalite, pilote.nationalite)",
             (ligne["code"], ligne["prenom"], ligne["nom"],
              entier(ligne, "numero", "participations"), ligne["nationalite"]))
    ecurie = lire_une(cnx, "SELECT id FROM ecurie WHERE nom = %s", (ligne["ecurie"],))
    pilote = lire_une(cnx, "SELECT id FROM pilote WHERE code = %s", (ligne["code"],))
    return executer(cnx, "INSERT INTO participation (course_id, pilote_id, ecurie_id, "
                         "position_depart, position_arrivee, statut) VALUES (%s, %s, %s, %s, %s, %s)",
                    (course_id, pilote["id"], ecurie["id"],
                     entier(ligne, "position_depart", "participations"),
                     entier(ligne, "position_arrivee", "participations"), ligne["statut"]))


def inserer_lignes(cnx, sql, lignes):
    if lignes:
        curseur = cnx.cursor()
        curseur.executemany(sql, lignes)
        curseur.close()


def verifier_import(cnx, course_id):
    """Lance les contrôles de gravité « erreur ». Une seule anomalie annule l'import."""
    for controle in controler(cnx, course_id, "erreur"):
        if controle["anomalies"]:
            exemple = controle["anomalies"][0]
            pilote = f"{exemple['code']}, " if exemple["code"] else ""
            raise ErreurImport(f"Contrôle « {controle['titre']} » : {pilote}{exemple['detail']} "
                               f"(anomalies trouvées : {len(controle['anomalies'])}).")


def importer_course(cnx, fichiers):
    """Importe une course depuis ses cinq CSV : {"course": octets, "tours": octets, ...}"""
    donnees = {nom: lire_csv(nom, fichiers[nom]) for nom in COLONNES}
    if len(donnees["course"]) != 1:
        raise ErreurImport("course.csv doit contenir exactement une course.")
    for nom in ("participations", "tours"):
        if not donnees[nom]:
            raise ErreurImport(f"{nom}.csv est vide.")
    return enregistrer_import(cnx, donnees)


def enregistrer_import(cnx, donnees):
    """Enregistre une course déjà lue : tout réussit (COMMIT) ou rien n'est enregistré (ROLLBACK)."""
    try:
        course_id = enregistrer_course(cnx, donnees["course"][0])
        ids = {ligne["code"]: enregistrer_participation(cnx, course_id, ligne)
               for ligne in donnees["participations"]}

        def participation(ligne, fichier):
            if ligne["code"] not in ids:
                raise ErreurImport(f"{fichier}.csv : pilote {ligne['code']} absent de participations.csv.")
            return ids[ligne["code"]]

        def valeurs(fichier, colonnes):
            return [tuple(entier(ligne, c, fichier) for c in colonnes) for ligne in donnees[fichier]]

        inserer_lignes(
            cnx, "INSERT INTO tour (participation_id, numero, temps_ms, position, fiable) "
                 "VALUES (%s, %s, %s, %s, %s)",
            [(participation(l, "tours"),) + v for l, v in
             zip(donnees["tours"], valeurs("tours", ["numero", "temps_ms", "position", "fiable"]))])
        inserer_lignes(
            cnx, "INSERT INTO relais (participation_id, pneu, numero, tour_debut, tour_fin) "
                 "VALUES (%s, %s, %s, %s, %s)",
            [(participation(l, "relais"), l["pneu"]) + v for l, v in
             zip(donnees["relais"], valeurs("relais", ["numero", "tour_debut", "tour_fin"]))])
        inserer_lignes(
            cnx, "INSERT INTO arret_stand (participation_id, numero_tour, duree_ms) VALUES (%s, %s, %s)",
            [(participation(l, "arrets"),) + v for l, v in
             zip(donnees["arrets"], valeurs("arrets", ["numero_tour", "duree_ms"]))])
        # Avant le COMMIT : notre connexion voit déjà les nouvelles lignes, les autres non.
        verifier_import(cnx, course_id)
        cnx.commit()
        return course_id
    except mysql.connector.Error as erreur:
        cnx.rollback()
        raise ErreurImport(f"MySQL a refusé les données : {erreur.msg}") from erreur
    except Exception:
        cnx.rollback()
        raise
