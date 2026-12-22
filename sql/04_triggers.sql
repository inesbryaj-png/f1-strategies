-- 04_triggers.sql : refuse un tour dont le numéro est inférieur à 1
-- ou supérieur au nombre de tours de la course (course.nb_tours).
-- MySQL demande un trigger par événement : un pour INSERT, un pour UPDATE.

DROP TRIGGER IF EXISTS tour_avant_insert;
DROP TRIGGER IF EXISTS tour_avant_update;

DELIMITER //

CREATE TRIGGER tour_avant_insert BEFORE INSERT ON tour
FOR EACH ROW
BEGIN
    DECLARE v_nb_tours INT;

    SET v_nb_tours = (SELECT c.nb_tours
                      FROM participation p
                      JOIN course c ON c.id = p.course_id
                      WHERE p.id = NEW.participation_id);

    IF NEW.numero < 1 OR NEW.numero > v_nb_tours THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Numéro de tour invalide : il doit être entre 1 et le nombre de tours de la course.';
    END IF;
END //

CREATE TRIGGER tour_avant_update BEFORE UPDATE ON tour
FOR EACH ROW
BEGIN
    DECLARE v_nb_tours INT;

    SET v_nb_tours = (SELECT c.nb_tours
                      FROM participation p
                      JOIN course c ON c.id = p.course_id
                      WHERE p.id = NEW.participation_id);

    IF NEW.numero < 1 OR NEW.numero > v_nb_tours THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Numéro de tour invalide : il doit être entre 1 et le nombre de tours de la course.';
    END IF;
END //

DELIMITER ;
