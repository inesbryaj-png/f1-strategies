-- Requêtes de contrôle des données importées.
-- Chaque requête cherche UNE anomalie : si elle ne renvoie aucune ligne, tout va bien.
-- Elles renvoient toutes les mêmes colonnes : course_id, code (pilote) et detail.
--
-- L'application lit ce fichier (app/controles.py). On peut aussi l'ouvrir dans
-- MySQL Workbench et tout exécuter : il ne contient que des SELECT.
--
-- Le titre de chaque requête commence par sa gravité, entre crochets :
--   erreur        : l'import est annulé (ROLLBACK) ;
--   avertissement : l'import est gardé, mais l'anomalie est affichée.


-- [erreur] Tours manquants
-- Les tours vont de 1 à n : il doit y en avoir autant que le numéro du dernier.
SELECT p.course_id, pi.code,
       CONCAT(COUNT(*), ' tours enregistrés, mais le dernier est le tour ', MAX(t.numero)) AS detail
FROM tour t
JOIN participation p ON p.id = t.participation_id
JOIN pilote pi       ON pi.id = p.pilote_id
GROUP BY p.id, p.course_id, pi.code
HAVING COUNT(*) <> MAX(t.numero);


-- [erreur] Pilote classé sans aucun tour
-- LEFT JOIN garde les pilotes sans tour : leurs colonnes de tour valent NULL.
-- EXISTS écarte les courses importées sans aucun tour (résultats seulement).
SELECT p.course_id, pi.code,
       CONCAT('classé ', p.position_arrivee, 'e, mais aucun tour enregistré') AS detail
FROM participation p
JOIN pilote pi   ON pi.id = p.pilote_id
LEFT JOIN tour t ON t.participation_id = p.id
WHERE p.position_arrivee IS NOT NULL AND t.numero IS NULL
  AND EXISTS (SELECT 1 FROM participation autre
              JOIN tour ta ON ta.participation_id = autre.id
              WHERE autre.course_id = p.course_id);


-- [erreur] Classement incohérent
-- S'il y a n pilotes classés, les places vont de 1 à n, chacune une seule fois.
SELECT p.course_id, NULL AS code,
       CONCAT(COUNT(p.position_arrivee), ' pilotes classés, ',
              COUNT(DISTINCT p.position_arrivee), ' places différentes, dernière place : ',
              MAX(p.position_arrivee)) AS detail
FROM participation p
GROUP BY p.course_id
HAVING COUNT(p.position_arrivee) <> COUNT(DISTINCT p.position_arrivee)
    OR COUNT(p.position_arrivee) <> MAX(p.position_arrivee);


-- [erreur] Deux pilotes à la même place sur la grille
-- NULL (départ des stands) n'est pas une place : on ne le compte pas.
SELECT p.course_id, GROUP_CONCAT(pi.code ORDER BY pi.code SEPARATOR ', ') AS code,
       CONCAT('place ', p.position_depart, ' sur la grille') AS detail
FROM participation p
JOIN pilote pi ON pi.id = p.pilote_id
WHERE p.position_depart IS NOT NULL
GROUP BY p.course_id, p.position_depart
HAVING COUNT(*) > 1;


-- [erreur] Relais qui ne se suivent pas
-- LAG lit la fin du relais précédent. Pour le premier relais, on prend 0.
SELECT course_id, code,
       CONCAT('le relais ', numero, ' commence au tour ', tour_debut,
              ' au lieu du tour ', fin_precedente + 1) AS detail
FROM (
    SELECT p.course_id, pi.code, r.numero, r.tour_debut,
           LAG(r.tour_fin, 1, 0) OVER (PARTITION BY r.participation_id ORDER BY r.numero) AS fin_precedente
    FROM relais r
    JOIN participation p ON p.id = r.participation_id
    JOIN pilote pi       ON pi.id = p.pilote_id
) AS suite
WHERE tour_debut <> fin_precedente + 1;


-- [erreur] Relais et tours qui ne finissent pas ensemble
-- Deux sous-requêtes, pour ne pas multiplier les tours par les relais.
SELECT p.course_id, pi.code,
       CONCAT('dernier relais : tour ', r.fin, ', dernier tour : ', t.fin) AS detail
FROM participation p
JOIN pilote pi ON pi.id = p.pilote_id
JOIN (SELECT participation_id, MAX(tour_fin) AS fin FROM relais GROUP BY participation_id) AS r
     ON r.participation_id = p.id
JOIN (SELECT participation_id, MAX(numero) AS fin FROM tour GROUP BY participation_id) AS t
     ON t.participation_id = p.id
WHERE r.fin <> t.fin;


-- [erreur] Arrêt pendant un tour qui n'existe pas
SELECT p.course_id, pi.code, CONCAT('arrêt au tour ', a.numero_tour) AS detail
FROM arret_stand a
JOIN participation p ON p.id = a.participation_id
JOIN pilote pi       ON pi.id = p.pilote_id
WHERE NOT EXISTS (SELECT 1 FROM tour t
                  WHERE t.participation_id = a.participation_id AND t.numero = a.numero_tour);


-- [erreur] Durée négative ou nulle
-- Une durée inconnue doit être NULL, jamais 0.
SELECT p.course_id, pi.code, CONCAT('tour ', t.numero, ' : ', t.temps_ms, ' ms') AS detail
FROM tour t
JOIN participation p ON p.id = t.participation_id
JOIN pilote pi       ON pi.id = p.pilote_id
WHERE t.temps_ms <= 0
UNION ALL
SELECT p.course_id, pi.code, CONCAT('arrêt au tour ', a.numero_tour, ' : ', a.duree_ms, ' ms')
FROM arret_stand a
JOIN participation p ON p.id = a.participation_id
JOIN pilote pi       ON pi.id = p.pilote_id
WHERE a.duree_ms <= 0;


-- [avertissement] Course sans données
-- Normal pour une course ajoutée à la main, avant l'import de ses CSV.
SELECT c.id AS course_id, NULL AS code, 'aucun pilote enregistré' AS detail
FROM course c
WHERE NOT EXISTS (SELECT 1 FROM participation p WHERE p.course_id = c.id);


-- [avertissement] Résultats sans aucun tour
-- Normal pour une course de resultats_courses.csv : on ne peut ni comparer deux
-- pilotes, ni analyser les pneus et les arrêts.
SELECT p.course_id, NULL AS code, CONCAT(COUNT(DISTINCT p.id), ' pilotes, aucun tour') AS detail
FROM participation p
LEFT JOIN tour t ON t.participation_id = p.id
GROUP BY p.course_id
HAVING COUNT(t.numero) = 0;


-- [avertissement] Vainqueur sans tous ses tours
-- Le vainqueur fait toute la course : sinon, il manque la fin des tours.
SELECT c.id AS course_id, pi.code,
       CONCAT(COUNT(t.numero), ' tours enregistrés sur ', c.nb_tours) AS detail
FROM course c
JOIN participation p ON p.course_id = c.id AND p.position_arrivee = 1
JOIN pilote pi       ON pi.id = p.pilote_id
JOIN tour t          ON t.participation_id = p.id
GROUP BY c.id, c.nb_tours, p.id, pi.code
HAVING COUNT(t.numero) <> c.nb_tours;


-- [avertissement] Deux pilotes à la même position au même tour
SELECT p.course_id, GROUP_CONCAT(pi.code ORDER BY pi.code SEPARATOR ', ') AS code,
       CONCAT('tour ', t.numero, ', position ', t.position) AS detail
FROM tour t
JOIN participation p ON p.id = t.participation_id
JOIN pilote pi       ON pi.id = p.pilote_id
WHERE t.position IS NOT NULL
GROUP BY p.course_id, t.numero, t.position
HAVING COUNT(*) > 1;


-- [avertissement] Tour fiable au temps suspect
-- Un tour fiable s'écarte peu de la moyenne : au-delà de 20 %, c'est sûrement
-- une faute de frappe dans une correction.
SELECT course_id, code,
       CONCAT('tour ', numero, ' : ', ROUND(temps_ms / 1000, 3), ' s, moyenne ',
              ROUND(moyenne / 1000, 3), ' s') AS detail
FROM (
    SELECT p.course_id, pi.code, t.numero, t.temps_ms,
           AVG(t.temps_ms) OVER (PARTITION BY p.course_id) AS moyenne
    FROM tour t
    JOIN participation p ON p.id = t.participation_id
    JOIN pilote pi       ON pi.id = p.pilote_id
    WHERE t.fiable AND t.temps_ms IS NOT NULL
) AS fiables
WHERE ABS(temps_ms - moyenne) > 0.20 * moyenne;
