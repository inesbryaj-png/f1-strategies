-- 02_vues.sql : vues utilisées par la page Statistiques.
-- Chaque vue garde course_id : les circuits n'ont ni la même longueur de tour
-- ni la même voie des stands, donc mélanger les courses fausserait les moyennes.
-- SQL SECURITY INVOKER : la vue s'exécute avec les droits de celui qui la lit.

-- Durée moyenne des arrêts par écurie.
-- Les durées de plus de 60 s (drapeau rouge) et les durées inconnues sont exclues.
CREATE OR REPLACE SQL SECURITY INVOKER VIEW vue_arrets_ecurie AS
SELECT p.course_id,
       e.id  AS ecurie_id,
       e.nom AS ecurie,
       COUNT(*)        AS nb_arrets,
       AVG(a.duree_ms) AS duree_moyenne_ms
FROM arret_stand a
JOIN participation p ON p.id = a.participation_id
JOIN ecurie e        ON e.id = p.ecurie_id
WHERE a.duree_ms <= 60000          -- écarte aussi les NULL
GROUP BY p.course_id, e.id, e.nom;

-- Temps moyen par type de pneu et par âge du pneu, tours fiables seulement.
-- L'âge est compté depuis le début du relais (1 = premier tour du relais).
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

-- Places gagnées (positif) ou perdues (négatif) par pilote.
-- Le résultat est NULL si le départ ou l'arrivée est inconnu.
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
