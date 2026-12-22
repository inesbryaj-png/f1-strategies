"""Connexion et déconnexion."""
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from app import get_bd
from app.bd import lire_une

bp = Blueprint("connexion", __name__)


@bp.route("/connexion", methods=["GET", "POST"])
def connecter():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        utilisateur = lire_une(
            get_bd(), "SELECT id, mot_de_passe_hash, role FROM utilisateur WHERE email = %s", (email,))
        if utilisateur and check_password_hash(utilisateur["mot_de_passe_hash"],
                                               request.form.get("mot_de_passe", "")):
            session.clear()
            session["utilisateur_id"] = utilisateur["id"]
            flash("Tu es connecté(e).", "succes")
            return redirect(url_for("admin.tableau" if utilisateur["role"] == "admin" else "public.accueil"))
        # Même message dans les deux cas, pour ne pas révéler les comptes existants.
        flash("Adresse e-mail ou mot de passe incorrect.", "erreur")
        return render_template("connexion.html", email=email), 401
    if g.utilisateur:
        return redirect(url_for("public.accueil"))
    return render_template("connexion.html", email="")


@bp.post("/deconnexion")
def deconnecter():
    session.clear()
    flash("Tu es déconnecté(e).", "succes")
    return redirect(url_for("public.accueil"))
