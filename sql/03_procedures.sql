-- 03_procedures.sql : procédure stockée de la page Comparaison.
-- DELIMITER permet d'écrire des ; à l'intérieur de la procédure.

DROP PROCEDURE IF EXISTS comparer_pilotes;

DELIMITER //

-- Renvoie une ligne par tour : temps des deux pilotes et écart.
-- ecart_ms = temps du pilote 1 - temps du pilote 2 (négatif : pilote 1 plus rapide).
-- Si un temps manque (abandon, mesure absente), l'écart vaut NULL.
CREATE PROCEDURE comparer_pilotes(IN p_course INT, IN p_pilote1 INT, IN p_pilote2 INT)
    READS SQL DATA
    SQL SECURITY INVOKER
BEGIN
    DECLARE v_participation1 INT DEFAULT NULL;
    DECLARE v_participation2 INT DEFAULT NULL;

    SET v_participation1 = (SELECT id FROM participation
                            WHERE course_id = p_course AND pilote_id = p_pilote1);
    SET v_participation2 = (SELECT id FROM participation
                            WHERE course_id = p_course AND pilote_id = p_pilote2);

    IF v_participation1 IS NULL OR v_participation2 IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Un des deux pilotes ne participe pas à cette course.';
    END IF;

    -- On part de tous les tours faits par au moins un des deux pilotes,
    -- pour garder les derniers tours si l'un d'eux a abandonné.
    SELECT n.numero,
           t1.temps_ms AS temps1_ms,
           t2.temps_ms AS temps2_ms,
           t1.temps_ms - t2.temps_ms AS ecart_ms
    FROM (SELECT DISTINCT numero FROM tour
          WHERE participation_id IN (v_participation1, v_participation2)) n
    LEFT JOIN tour t1 ON t1.participation_id = v_participation1 AND t1.numero = n.numero
    LEFT JOIN tour t2 ON t2.participation_id = v_participation2 AND t2.numero = n.numero
    ORDER BY n.numero;
END //

DELIMITER ;
