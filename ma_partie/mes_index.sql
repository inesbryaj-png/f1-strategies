USE f1_entrainement;

CREATE INDEX idx_participation_arrivee ON participation (course_id, position_arrivee);