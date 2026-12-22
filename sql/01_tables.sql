-- 01_tables.sql : tables, clés primaires, clés étrangères et contraintes.
-- InnoDB est nécessaire pour les clés étrangères et les transactions.

CREATE TABLE IF NOT EXISTS saison (
    annee SMALLINT NOT NULL,
    PRIMARY KEY (annee)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS circuit (
    id          INT AUTO_INCREMENT,
    nom         VARCHAR(100) NOT NULL,
    ville       VARCHAR(100) NOT NULL,
    pays        VARCHAR(60)  NOT NULL,
    longueur_km DECIMAL(5,3) NULL,
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS course (
    id          INT AUTO_INCREMENT,
    annee       SMALLINT     NOT NULL,
    circuit_id  INT          NOT NULL,
    manche      SMALLINT     NOT NULL,
    nom         VARCHAR(100) NOT NULL,
    date_course DATE         NOT NULL,
    nb_tours    SMALLINT     NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT uq_course_manche  UNIQUE (annee, manche),
    CONSTRAINT fk_course_saison  FOREIGN KEY (annee)      REFERENCES saison (annee),
    CONSTRAINT fk_course_circuit FOREIGN KEY (circuit_id) REFERENCES circuit (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS ecurie (
    id   INT AUTO_INCREMENT,
    nom  VARCHAR(100) NOT NULL,
    pays VARCHAR(60)  NULL,
    PRIMARY KEY (id),
    CONSTRAINT uq_ecurie_nom UNIQUE (nom)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS pilote (
    id          INT AUTO_INCREMENT,
    code        VARCHAR(3)  NOT NULL,
    prenom      VARCHAR(60) NOT NULL,
    nom         VARCHAR(60) NOT NULL,
    numero      SMALLINT    NOT NULL,
    nationalite VARCHAR(60) NULL,
    PRIMARY KEY (id),
    CONSTRAINT uq_pilote_code UNIQUE (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Association entre course, pilote et écurie.
-- L'écurie est ici, et non dans pilote, car un pilote peut changer d'équipe.
-- ON DELETE CASCADE : supprimer une course supprime ses participations,
-- puis leurs tours, relais et arrêts.
CREATE TABLE IF NOT EXISTS participation (
    id               INT AUTO_INCREMENT,
    course_id        INT         NOT NULL,
    pilote_id        INT         NOT NULL,
    ecurie_id        INT         NOT NULL,
    position_depart  SMALLINT    NULL,  -- NULL : départ des stands ou inconnu
    position_arrivee SMALLINT    NULL,  -- NULL : pilote non classé
    statut           VARCHAR(50) NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT uq_participation        UNIQUE (course_id, pilote_id),
    CONSTRAINT fk_participation_course FOREIGN KEY (course_id) REFERENCES course (id) ON DELETE CASCADE,
    CONSTRAINT fk_participation_pilote FOREIGN KEY (pilote_id) REFERENCES pilote (id),
    CONSTRAINT fk_participation_ecurie FOREIGN KEY (ecurie_id) REFERENCES ecurie (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Le numéro de tour est contrôlé par les triggers de 04_triggers.sql :
-- un CHECK ne peut pas lire course.nb_tours, qui est dans une autre table.
CREATE TABLE IF NOT EXISTS tour (
    participation_id INT      NOT NULL,
    numero           SMALLINT NOT NULL,
    temps_ms         INT      NULL,
    position         SMALLINT NULL,
    fiable           BOOLEAN  NOT NULL,
    PRIMARY KEY (participation_id, numero),
    CONSTRAINT fk_tour_participation FOREIGN KEY (participation_id) REFERENCES participation (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS relais (
    participation_id INT         NOT NULL,
    numero           SMALLINT    NOT NULL,
    pneu             VARCHAR(20) NOT NULL,
    tour_debut       SMALLINT    NOT NULL,
    tour_fin         SMALLINT    NOT NULL,
    PRIMARY KEY (participation_id, numero),
    CONSTRAINT fk_relais_participation FOREIGN KEY (participation_id) REFERENCES participation (id) ON DELETE CASCADE,
    CONSTRAINT ck_relais_tours CHECK (tour_fin >= tour_debut)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- duree_ms : temps passé dans la voie des stands, pas le temps immobile.
CREATE TABLE IF NOT EXISTS arret_stand (
    participation_id INT      NOT NULL,
    numero_tour      SMALLINT NOT NULL,
    duree_ms         INT      NULL,
    PRIMARY KEY (participation_id, numero_tour),
    CONSTRAINT fk_arret_participation FOREIGN KEY (participation_id) REFERENCES participation (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS utilisateur (
    id                INT AUTO_INCREMENT,
    email             VARCHAR(255) NOT NULL,
    mot_de_passe_hash VARCHAR(255) NOT NULL,
    role              ENUM('admin', 'visiteur') NOT NULL DEFAULT 'visiteur',
    PRIMARY KEY (id),
    CONSTRAINT uq_utilisateur_email UNIQUE (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
