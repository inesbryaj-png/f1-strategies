-- 06_droits.sql : utilisateur MySQL de l'application, avec le minimum de droits.
-- {{BASE}}, %(utilisateur)s et %(mot_de_passe)s sont remplacés par
-- scripts/installer_base.py à partir du fichier .env : aucun mot de passe dans git.

CREATE USER IF NOT EXISTS %(utilisateur)s@'localhost' IDENTIFIED BY %(mot_de_passe)s;
ALTER USER %(utilisateur)s@'localhost' IDENTIFIED BY %(mot_de_passe)s;

-- Lecture des tables et des vues, exécution de la procédure
GRANT SELECT ON {{BASE}}.* TO %(utilisateur)s@'localhost';
GRANT EXECUTE ON PROCEDURE {{BASE}}.comparer_pilotes TO %(utilisateur)s@'localhost';

-- Import et formulaires d'administration
GRANT INSERT         ON {{BASE}}.saison        TO %(utilisateur)s@'localhost';
GRANT INSERT, UPDATE ON {{BASE}}.circuit       TO %(utilisateur)s@'localhost';
GRANT INSERT, UPDATE ON {{BASE}}.ecurie        TO %(utilisateur)s@'localhost';
GRANT INSERT, UPDATE ON {{BASE}}.pilote        TO %(utilisateur)s@'localhost';
GRANT INSERT, UPDATE ON {{BASE}}.tour          TO %(utilisateur)s@'localhost';
GRANT INSERT         ON {{BASE}}.relais        TO %(utilisateur)s@'localhost';
GRANT INSERT         ON {{BASE}}.arret_stand   TO %(utilisateur)s@'localhost';

-- DELETE seulement ici : tours, relais et arrêts sont supprimés par CASCADE
GRANT INSERT, UPDATE, DELETE ON {{BASE}}.course TO %(utilisateur)s@'localhost';
GRANT INSERT, DELETE ON {{BASE}}.participation  TO %(utilisateur)s@'localhost';

-- Création du premier admin
GRANT INSERT ON {{BASE}}.utilisateur TO %(utilisateur)s@'localhost';
