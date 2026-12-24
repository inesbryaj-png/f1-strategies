USE f1_entrainement;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW vue_places AS
SELECT p.course_id,
       pi.id AS pilote_id,
       pi.code,
       pi.prenom,
       pi.nom,
       e.nom AS ecurie,
       p.position_depart,
       p.position_arrivee,
       p.position_depart - p.position_arrivee AS places_gagnees
FROM participation p
JOIN pilote pi ON pi.id = p.pilote_id
JOIN ecurie e  ON e.id = p.ecurie_id;

SELECT * FROM vue_places;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW vue_arrets_ecurie AS
SELECT p.course_id,
       e.id  AS ecurie_id,
       e.nom AS ecurie,
       COUNT(*)        AS nb_arrets,
       AVG(a.duree_ms) AS duree_moyenne_ms
FROM arret_stand a
JOIN participation p ON p.id = a.participation_id
JOIN ecurie e        ON e.id = p.ecurie_id
WHERE a.duree_ms <= 60000
GROUP BY p.course_id, e.id, e.nom;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW vue_temps_pneu AS
SELECT p.course_id,
       r.pneu,
       t.numero - r.tour_debut + 1 AS age_pneu,
       COUNT(*)        AS nb_tours,
       AVG(t.temps_ms) AS temps_moyen_ms
FROM participation p
JOIN relais r ON r.participation_id = p.id
JOIN tour t   ON t.participation_id = p.id
             AND t.numero BETWEEN r.tour_debut AND r.tour_fin
WHERE t.fiable = TRUE
  AND t.temps_ms IS NOT NULL
GROUP BY p.course_id, r.pneu, age_pneu;