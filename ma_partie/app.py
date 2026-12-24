import os

import mysql.connector
from dotenv import load_dotenv
from flask import Flask, abort, redirect, render_template_string, request, session
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash

load_dotenv()
app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]
csrf = CSRFProtect(app)

FORMULAIRE = """
<h1>Connexion</h1>
<form method="post">
<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
    <p>E-mail : <input name="email"></p>
    <p>Mot de passe : <input name="mot_de_passe" type="password"></p>
    <button>Se connecter</button>
</form>
"""


def lire_une_ligne(sql, valeurs):
    cnx = mysql.connector.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
    )
    curseur = cnx.cursor(dictionary=True)
    curseur.execute(sql, valeurs)
    ligne = curseur.fetchone()
    cnx.close()
    return ligne


@app.route("/")
def accueil():
    if "utilisateur_id" in session:
        return "<h1>Tu es connecté(e) !</h1>"
    return "<h1>Bonjour, visiteur !</h1>"


@app.route("/connexion", methods=["GET", "POST"])
def connexion():
    if request.method == "POST":
        utilisateur = lire_une_ligne(
            "SELECT * FROM utilisateur WHERE email = %s", (request.form["email"],)
        )
        if utilisateur and check_password_hash(
            utilisateur["mot_de_passe_hash"], request.form["mot_de_passe"]
        ):
            session["utilisateur_id"] = utilisateur["id"]
            return redirect("/")
        return "<p>E-mail ou mot de passe incorrect.</p>" + render_template_string(FORMULAIRE)
    return render_template_string(FORMULAIRE)


@app.route("/admin")
def admin():
    if "utilisateur_id" not in session:
        return redirect("/connexion")
    utilisateur = lire_une_ligne(
        "SELECT role FROM utilisateur WHERE id = %s", (session["utilisateur_id"],)
    )
    if utilisateur is None or utilisateur["role"] != "admin":
        abort(403)
    return "<h1>Page admin</h1>"