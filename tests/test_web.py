"""Tests des pages : droits d'accès, CSRF, connexion et formulaires d'administration."""
import io
import re

import pytest

from app.bd import lire_une

PAGES_ADMIN = ["/admin/", "/admin/importer", "/admin/course/ajouter", "/admin/course/1/modifier",
               "/admin/course/1/supprimer", "/admin/course/1/tours", "/admin/participation/1/tour/1",
               "/admin/course/1/controles", "/admin/circuits", "/admin/circuit/ajouter",
               "/admin/circuit/1/modifier"]


def envoyer(client, adresse, donnees=None, **options):
    """Envoie un formulaire comme un navigateur : lit la page, puis renvoie son jeton CSRF."""
    page = client.get("/connexion" if adresse == "/connexion" else "/admin/importer").text
    jeton = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
    return client.post(adresse, data={**(donnees or {}), "csrf_token": jeton},
                       follow_redirects=True, **options)


def se_connecter(client, email):
    return envoyer(client, "/connexion", {"email": email, "mot_de_passe": "motdepasse-test"})


@pytest.fixture
def admin(client):
    assert se_connecter(client, "admin@test.local").status_code == 200
    return client


def importer(client, fichiers):
    return envoyer(client, "/admin/importer",
                   {nom: (io.BytesIO(contenu), f"{nom}.csv") for nom, contenu in fichiers.items()},
                   content_type="multipart/form-data")


def trouver_course(connexion):
    connexion.commit()  # termine la lecture précédente pour voir les nouvelles données
    return lire_une(connexion, "SELECT * FROM course WHERE annee = 1950 AND manche = 1")


# --- Accès -----------------------------------------------------------------

@pytest.mark.parametrize("adresse", PAGES_ADMIN)
def test_admin_refuse_sans_connexion(client, adresse):
    reponse = client.get(adresse)
    assert reponse.status_code == 302 and reponse.location == "/connexion"


@pytest.mark.parametrize("adresse", PAGES_ADMIN)
def test_admin_refuse_a_un_visiteur(client, adresse):
    se_connecter(client, "visiteur@test.local")
    assert client.get(adresse).status_code == 403


def test_visiteur_ne_peut_pas_supprimer(client, connexion, fichiers_csv):
    from app.importation import importer_course
    course_id = importer_course(connexion, fichiers_csv)
    se_connecter(client, "visiteur@test.local")
    jeton = re.search(r'name="csrf_token" value="([^"]+)"', client.get("/").text).group(1)
    reponse = client.post(f"/admin/course/{course_id}/supprimer", data={"csrf_token": jeton})
    assert reponse.status_code == 403 and trouver_course(connexion)


def test_mauvais_mot_de_passe(client):
    reponse = envoyer(client, "/connexion", {"email": "admin@test.local", "mot_de_passe": "faux"})
    assert reponse.status_code == 401 and "incorrect" in reponse.text


def test_mot_de_passe_hache(connexion, client):
    ligne = lire_une(connexion, "SELECT mot_de_passe_hash AS h FROM utilisateur WHERE email = 'admin@test.local'")
    assert "motdepasse-test" not in ligne["h"] and ligne["h"].startswith("scrypt:")


def test_csrf_obligatoire(admin):
    for adresse in ("/connexion", "/deconnexion", "/admin/course/ajouter", "/admin/importer"):
        assert admin.post(adresse, data={}).status_code == 400


# --- Administration --------------------------------------------------------

def test_import_puis_pages_publiques(admin, connexion, fichiers_csv):
    reponse = importer(admin, fichiers_csv)
    assert "Course importée" in reponse.text and "Course CSV 1950" in reponse.text
    course_id = trouver_course(connexion)["id"]
    for adresse in ("/", f"/course/{course_id}", f"/comparaison?course={course_id}",
                    f"/statistiques?course={course_id}"):
        assert admin.get(adresse).status_code == 200


def test_course_avec_resultats_seulement(admin, connexion, fichiers_csv):
    from app.importation import enregistrer_import, lire_csv
    donnees = {nom: lire_csv(nom, fichiers_csv[nom]) for nom in ("course", "participations")}
    course_id = enregistrer_import(connexion, {**donnees, "tours": [], "relais": [], "arrets": []})

    accueil = admin.get("/?annee=1950").text
    assert "Course CSV 1950" in accueil and "analyse des stratégies" not in accueil
    page = admin.get(f"/course/{course_id}").text
    assert "seulement les résultats" in page and "Abandon" in page
    assert "Relais de pneus" not in page and "Arrêts aux stands" not in page
    # Absente des menus, sauf si on la demande dans l'adresse.
    assert "Course CSV" not in admin.get("/comparaison").text
    for adresse in ("/comparaison", "/statistiques"):
        assert "Course CSV" in admin.get(f"{adresse}?course={course_id}").text
    tableau = admin.get("/admin/?annee=1950").text
    assert "Course CSV 1950" in tableau and "Corriger un tour" not in tableau


def test_saison_inconnue(admin, connexion, fichiers_csv):
    importer(admin, fichiers_csv)
    for adresse in ("/?annee=1800", "/?annee=abc", "/admin/?annee=1800"):
        assert "Course CSV 1950" in admin.get(adresse).text   # on affiche la dernière saison


def test_import_refuse_avec_message(admin, connexion, fichiers_csv):
    fichiers_csv["tours"] += b"YY1,99,90000,1,1\n"
    reponse = importer(admin, fichiers_csv)
    assert "rien n&#39;a été enregistré" in reponse.text and trouver_course(connexion) is None


def test_page_des_controles(admin, connexion, fichiers_csv):
    page = importer(admin, fichiers_csv).text   # après l'import, on arrive sur les contrôles
    assert "Contrôle des données" in page and "2 tours enregistrés sur 3" in page
    assert page.count("Rien à signaler") == 12
    assert admin.get("/admin/course/999999/controles").status_code == 404


def test_import_annule_par_un_controle(admin, connexion, fichiers_csv):
    fichiers_csv["relais"] = fichiers_csv["relais"].replace(b"YY1,1,SOFT,1,2", b"YY1,1,SOFT,2,2")
    reponse = importer(admin, fichiers_csv)
    assert "Relais qui ne se suivent pas" in reponse.text and trouver_course(connexion) is None


def test_ajouter_puis_modifier_un_circuit(admin, connexion, circuit_a_renommer):
    lecture = "SELECT id, nom, longueur_km FROM circuit WHERE ville = 'Ville web'"
    if not lire_une(connexion, lecture):
        assert "Circuit enregistré" in envoyer(admin, "/admin/circuit/ajouter", circuit_a_renommer).text
    assert "existe déjà" in envoyer(admin, "/admin/circuit/ajouter", circuit_a_renommer).text

    connexion.commit()
    circuit = lire_une(connexion, lecture)
    modifier = f"/admin/circuit/{circuit['id']}/modifier"
    for longueur in ("abc", "0", "-5", "123,4", "5,4321"):
        page = envoyer(admin, modifier, {**circuit_a_renommer, "longueur_km": longueur}).text
        assert "Longueur :" in page and "Circuit enregistré" not in page
    assert "Nom : entre" in envoyer(admin, modifier, {**circuit_a_renommer, "nom": "  "}).text

    champs = {**circuit_a_renommer, "nom": "Circuit web modifié", "longueur_km": "5,412"}
    page = envoyer(admin, modifier, champs).text
    assert "Circuit enregistré" in page and "5,412 km" in page
    connexion.commit()
    circuit = lire_une(connexion, lecture)
    assert (circuit["nom"], str(circuit["longueur_km"])) == ("Circuit web modifié", "5.412")


def test_ajouter_modifier_supprimer(admin, connexion, fichiers_csv):
    importer(admin, fichiers_csv)
    course = trouver_course(connexion)
    champs = {"nom": "Course ajoutée", "circuit_id": course["circuit_id"], "annee": 1950, "manche": 2,
              "date_course": "1950-06-01", "nb_tours": 10}
    assert "Course enregistrée" in envoyer(admin, "/admin/course/ajouter", champs).text
    assert "existe déjà" in envoyer(admin, "/admin/course/ajouter", champs).text

    modifier = f"/admin/course/{course['id']}/modifier"
    champs.update(manche=1, nom="Course renommée")
    # Impossible de passer sous le dernier tour enregistré
    assert "déjà enregistré" in envoyer(admin, modifier, {**champs, "nb_tours": 1}).text
    assert "Course enregistrée" in envoyer(admin, modifier, champs).text
    assert trouver_course(connexion)["nom"] == "Course renommée"

    supprimer = f"/admin/course/{course['id']}/supprimer"
    assert "2 participations" in admin.get(supprimer).text   # la confirmation ne supprime rien
    assert trouver_course(connexion)
    assert "est supprimée" in envoyer(admin, supprimer).text
    assert trouver_course(connexion) is None


def test_corriger_un_tour(admin, connexion, fichiers_csv):
    importer(admin, fichiers_csv)
    lecture = ("SELECT t.participation_id AS id, t.temps_ms, t.position, t.fiable FROM tour t "
               "JOIN participation p ON p.id = t.participation_id JOIN pilote pi ON pi.id = p.pilote_id "
               "WHERE pi.code = 'YY1' AND t.numero = 1")
    connexion.commit()
    adresse = f"/admin/participation/{lire_une(connexion, lecture)['id']}/tour/1"
    assert "format 1:37.284" in envoyer(admin, adresse, {"temps": "97 secondes"}).text
    assert "Tour 1 corrigé" in envoyer(admin, adresse, {"temps": "1:37.284", "position": 4, "fiable": "on"}).text
    connexion.commit()
    ligne = lire_une(connexion, lecture)
    assert (ligne["temps_ms"], ligne["position"], ligne["fiable"]) == (97284, 4, 1)
