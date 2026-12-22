-- 05_index.sql : index en plus de ceux que MySQL crée déjà
-- pour les clés primaires, les contraintes UNIQUE et les clés étrangères.

-- Détail d'une course, résultats dans l'ordre d'arrivée :
-- SELECT ... FROM participation WHERE course_id = ? ORDER BY position_arrivee
-- EXPLAIN montre que MySQL utilise cet index et n'a plus de tri à faire.
CREATE INDEX idx_participation_arrivee ON participation (course_id, position_arrivee);

-- Index essayés puis retirés, car EXPLAIN montre que MySQL ne les utilise pas :
-- - course (date_course) : la table est petite, la lire en entier coûte moins cher ;
-- - tour (participation_id, fiable, numero, temps_ms) : la clé primaire suffit.
