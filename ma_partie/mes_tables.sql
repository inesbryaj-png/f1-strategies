-- CREATE DATABASE f1_entrainement CHARACTER SET utf8mb4;
USE f1_entrainement;
CREATE TABLE IF NOT EXISTS saison (
    annee SMALLINT NOT NULL,
    PRIMARY KEY (annee)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS circuit (
    id          INT AUTO_INCREMENT,
    nom         VARCHAR(100) NOT NULL,
    ville       varchar(100) NOT NULL,
    pays        varchar(60) NOT NULL,
    longueur_km DECIMAL(5,3) NULL,
    PRIMARY KEY (id)
) ENGINE=InnoDB;
SHOW TABLES;
CREATE TABLE IF NOT EXISTS ecurie (
    id   INT AUTO_INCREMENT,
    nom  varchar(100) NOT NULL,
    pays varchar(60) NULL,
    PRIMARY KEY (id),
    UNIQUE (nom)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS pilote (
    id INT AUTO_INCREMENT,
    code VARCHAR(3) NOT NULL,
    prenom VARCHAR(100) NOT NULL,
    nom VARCHAR(100) NOT NULL,
    numero SMALLINT NOT NULL,
    nationalite varchar(100) NULL,
    PRIMARY KEY (id),
    UNIQUE (code)
    ) ENGINE=InnoDB;
    SHOW TABLES;
CREATE TABLE IF NOT EXISTS course (
    id          INT AUTO_INCREMENT,
    annee       SMALLINT     NOT NULL,
    circuit_id  INT          NOT NULL,
    manche      SMALLINT     NOT NULL,
    nom         VARCHAR(100) NOT NULL,
    date_course DATE         NOT NULL,
    nb_tours    SMALLINT     NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (annee, manche),
    FOREIGN KEY (annee)      REFERENCES saison (annee),
    FOREIGN KEY (circuit_id) REFERENCES circuit (id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS participation (
    id               INT AUTO_INCREMENT,
    course_id        INT         NOT NULL,
    pilote_id        INT         NOT NULL,
    ecurie_id        INT         NOT NULL,
    position_depart  SMALLINT    NULL,
    position_arrivee SMALLINT    NULL,
    statut           VARCHAR(50) NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (course_id, pilote_id),
    FOREIGN KEY (course_id) REFERENCES course (id) ON DELETE CASCADE,
    FOREIGN KEY (pilote_id) REFERENCES pilote (id),
    FOREIGN KEY (ecurie_id) REFERENCES ecurie (id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS tour (
    participation_id INT      NOT NULL,
    numero           SMALLINT NOT NULL,
    temps_ms         INT      NULL,
    position         SMALLINT NULL,
    fiable           BOOLEAN  NOT NULL,
    PRIMARY KEY (participation_id, numero),
    FOREIGN KEY (participation_id) REFERENCES participation (id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS relais (
    participation_id INT         NOT NULL,
    numero           SMALLINT    NOT NULL,
    pneu             VARCHAR(20) NOT NULL,
    tour_debut       SMALLINT    NOT NULL,
    tour_fin         SMALLINT    NOT NULL,
    PRIMARY KEY (participation_id, numero),
    FOREIGN KEY (participation_id) REFERENCES participation (id) ON DELETE CASCADE,
    CHECK (tour_fin >= tour_debut)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS arret_stand (
    participation_id INT      NOT NULL,
    numero_tour      SMALLINT NOT NULL,
    duree_ms         INT      NULL,
    PRIMARY KEY (participation_id, numero_tour),
    FOREIGN KEY (participation_id) REFERENCES participation (id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS utilisateur (
    id                INT AUTO_INCREMENT,
    email             VARCHAR(255) NOT NULL,
    mot_de_passe_hash VARCHAR(255) NOT NULL,
    role              ENUM('admin', 'visiteur') NOT NULL DEFAULT 'visiteur',
    PRIMARY KEY (id),
    UNIQUE (email)
) ENGINE=InnoDB;

SHOW TABLES;