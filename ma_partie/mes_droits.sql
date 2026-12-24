CREATE USER IF NOT EXISTS 'f1_test'@'localhost' IDENTIFIED BY 'CHOISIS_UN_MOT_DE_PASSE';

GRANT SELECT ON f1_entrainement.* TO 'f1_test'@'localhost';
GRANT EXECUTE ON PROCEDURE f1_entrainement.comparer_pilotes TO 'f1_test'@'localhost';

GRANT INSERT         ON f1_entrainement.saison      TO 'f1_test'@'localhost';
GRANT INSERT, UPDATE ON f1_entrainement.circuit     TO 'f1_test'@'localhost';
GRANT INSERT, UPDATE ON f1_entrainement.ecurie      TO 'f1_test'@'localhost';
GRANT INSERT, UPDATE ON f1_entrainement.pilote      TO 'f1_test'@'localhost';
GRANT INSERT, UPDATE ON f1_entrainement.tour        TO 'f1_test'@'localhost';
GRANT INSERT         ON f1_entrainement.relais      TO 'f1_test'@'localhost';
GRANT INSERT         ON f1_entrainement.arret_stand TO 'f1_test'@'localhost';
GRANT INSERT, UPDATE, DELETE ON f1_entrainement.course        TO 'f1_test'@'localhost';
GRANT INSERT, DELETE         ON f1_entrainement.participation TO 'f1_test'@'localhost';
GRANT INSERT         ON f1_entrainement.utilisateur TO 'f1_test'@'localhost';