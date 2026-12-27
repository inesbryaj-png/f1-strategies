-- 06_droits.sql : utilisateur MySQL de l'application, avec le minimum de droits.
-- {{BASE}}, %(utilisateur)s, %(hote)s et %(mot_de_passe)s sont remplacés par
-- scripts/installer_base.py à partir du fichier .env : aucun mot de passe dans git.

CREATE USER IF NOT EXISTS %(utilisateur)s@%(hote)s IDENTIFIED BY %(mot_de_passe)s;
ALTER USER %(utilisateur)s@%(hote)s IDENTIFIED BY %(mot_de_passe)s;

-- Lecture des tables et des vues, exécution de la procédure
GRANT SELECT ON {{BASE}}.* TO %(utilisateur)s@%(hote)s;
GRANT EXECUTE ON PROCEDURE {{BASE}}.comparer_pilotes TO %(utilisateur)s@%(hote)s;

-- Import et formulaires d'administration
GRANT INSERT         ON {{BASE}}.saison        TO %(utilisateur)s@%(hote)s;
GRANT INSERT, UPDATE ON {{BASE}}.circuit       TO %(utilisateur)s@%(hote)s;
GRANT INSERT, UPDATE ON {{BASE}}.ecurie        TO %(utilisateur)s@%(hote)s;
GRANT INSERT, UPDATE ON {{BASE}}.pilote        TO %(utilisateur)s@%(hote)s;
GRANT INSERT, UPDATE ON {{BASE}}.tour          TO %(utilisateur)s@%(hote)s;
GRANT INSERT         ON {{BASE}}.relais        TO %(utilisateur)s@%(hote)s;
GRANT INSERT         ON {{BASE}}.arret_stand   TO %(utilisateur)s@%(hote)s;

-- DELETE seulement ici : tours, relais et arrêts sont supprimés par CASCADE
GRANT INSERT, UPDATE, DELETE ON {{BASE}}.course TO %(utilisateur)s@%(hote)s;
GRANT INSERT, DELETE ON {{BASE}}.participation  TO %(utilisateur)s@%(hote)s;

-- Création du premier admin
GRANT INSERT ON {{BASE}}.utilisateur TO %(utilisateur)s@%(hote)s;
