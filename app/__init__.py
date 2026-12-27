"""Création de l'application Flask. Lancement : flask --app app run"""
import os

import mysql.connector
from flask import Flask, g, render_template, session
from flask_wtf.csrf import CSRFError, CSRFProtect

from app import formats
from app.bd import charger_env, lire_une, ouvrir_connexion

csrf = CSRFProtect()


def get_bd():
    """Une seule connexion MySQL par requête web, fermée à la fin."""
    if "cnx" not in g:
        from flask import current_app
        g.cnx = ouvrir_connexion(current_app.config["BASE"])
    return g.cnx


def create_app(base=None):
    charger_env()
    cle = os.getenv("SECRET_KEY")
    if not cle or cle == "a_remplacer":
        raise RuntimeError("Mets une vraie valeur pour SECRET_KEY dans le fichier .env.")

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=cle,
        BASE=base or os.environ["DB_NAME"],
        SESSION_COOKIE_SAMESITE="Lax",
        # En ligne (Railway), le cookie de connexion ne passe que par HTTPS.
        SESSION_COOKIE_SECURE="RAILWAY_ENVIRONMENT_NAME" in os.environ,
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,  # 5 Mo pour un import
    )
    csrf.init_app(app)  # refuse tout POST sans jeton CSRF valide
    formats.enregistrer(app)

    from app import admin, connexion, public
    app.register_blueprint(public.bp)
    app.register_blueprint(connexion.bp)
    app.register_blueprint(admin.bp)

    @app.before_request
    def charger_utilisateur():
        """Relit l'utilisateur à chaque requête : son rôle vient de la base, pas du cookie."""
        g.utilisateur = None
        if "utilisateur_id" in session:
            g.utilisateur = lire_une(get_bd(), "SELECT id, email, role FROM utilisateur WHERE id = %s",
                                     (session["utilisateur_id"],))

    @app.teardown_appcontext
    def fermer_bd(_erreur):
        cnx = g.pop("cnx", None)
        if cnx is not None:
            cnx.close()  # annule aussi ce qui n'a pas été validé par commit()

    def page_erreur(titre, message, code):
        g.setdefault("utilisateur", None)
        return render_template("erreur.html", titre=titre, message=message), code

    @app.errorhandler(403)
    def interdit(_e):
        return page_erreur("Accès refusé", "Cette page est réservée aux administrateurs.", 403)

    @app.errorhandler(404)
    def introuvable(_e):
        return page_erreur("Page introuvable", "Cette page ou cette donnée n'existe pas.", 404)

    @app.errorhandler(413)
    def trop_gros(_e):
        return page_erreur("Fichier trop gros", "L'import est limité à 5 Mo.", 413)

    @app.errorhandler(CSRFError)
    def csrf_invalide(_e):
        return page_erreur("Formulaire expiré", "Recharge la page du formulaire, puis réessaie.", 400)

    @app.errorhandler(mysql.connector.Error)
    def erreur_bd(erreur):
        # Le détail va dans le journal du serveur, pas à l'écran.
        app.logger.error("Erreur MySQL : %s", erreur)
        return page_erreur("Base de données indisponible",
                           "La base ne répond pas correctement. Vérifie que MySQL est démarré.", 503)

    return app
