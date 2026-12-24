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

# Ce que la personne malveillante tape dans la case
saisie = "' OR '1'='1"

# DANGEREUX : on colle le texte dans la requête
curseur.execute("SELECT code, nom FROM pilote WHERE code = '" + saisie + "'")
print("Dangereux :", curseur.fetchall())

# PROTÉGÉ : on envoie le texte à part, avec %s
curseur.execute("SELECT code, nom FROM pilote WHERE code = %s", (saisie,))
print("Protégé :", curseur.fetchall())

cnx.close()