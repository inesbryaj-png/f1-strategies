import os

import mysql.connector
from dotenv import load_dotenv

load_dotenv()

cnx = mysql.connector.connect(
    host=os.environ["DB_HOST"],
    port=int(os.environ["DB_PORT"]),
    user=os.environ["DB_USER"],
    password=os.environ["DB_PASSWORD"],
    database=os.environ["DB_NAME"],
)

curseur = cnx.cursor()
curseur.execute("SELECT code, prenom, nom FROM pilote")

for ligne in curseur.fetchall():
    print(ligne)

cnx.close()