import getpass
import os

import mysql.connector
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv()

email = input("E-mail : ")
role = input("Rôle (admin ou visiteur) : ")
mot_de_passe = getpass.getpass("Mot de passe : ")

cnx = mysql.connector.connect(
    host=os.environ["DB_HOST"],
    port=int(os.environ["DB_PORT"]),
    user=os.environ["DB_USER"],
    password=os.environ["DB_PASSWORD"],
    database=os.environ["DB_NAME"],
)
curseur = cnx.cursor()
curseur.execute(
    "INSERT INTO utilisateur (email, mot_de_passe_hash, role) VALUES (%s, %s, %s)",
    (email, generate_password_hash(mot_de_passe), role),
)
cnx.commit()
cnx.close()
print("Compte créé.")