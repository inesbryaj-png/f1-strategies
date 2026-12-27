# F1Hub

Application web d'analyse des stratégies de course en Formule 1 : temps au tour, pneus et arrêts aux stands.
Projet du module « Fondamentaux des Bases de Données ».

La base contient **441 courses**, de 2005 à 2026. Toutes ont leurs résultats ; 3 courses de 2024 (Bahreïn, Japon et
Chine) ont aussi leurs tours, pneus et arrêts, et ce sont elles que l'on peut analyser.

- **Visiteur** : consulte les courses, compare deux pilotes et lit les statistiques, sans compte.
- **Admin** : ajoute, modifie, importe et supprime des courses, gère les circuits, corrige un tour et contrôle les données.

Techniques : Python 3.10+, Flask, MySQL 8, mysql-connector-python, Jinja, Chart.js. Le SQL est écrit à la main, sans ORM.

## Installation

Il faut Python 3.10 ou plus et MySQL 8 démarré. Les commandes sont pour PowerShell, dans le dossier du projet.
Sous Windows, place le projet dans un dossier au chemin court (par exemple `C:\projets\f1`) : un chemin trop long
peut faire échouer l'installation des paquets.

1. Installer les paquets :

   ```powershell
   py -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

2. Créer le fichier `.env` :

   ```powershell
   Copy-Item .env.example .env
   ```

   Dans `.env`, remplace `DB_PASSWORD` par un mot de passe de ton choix (celui du compte MySQL de l'application,
   pas celui de `root`), et `SECRET_KEY` par le résultat de cette commande :

   ```powershell
   .venv\Scripts\python -c "import secrets; print(secrets.token_hex(32))"
   ```

3. Créer les bases (le script demande le mot de passe `root` de MySQL et ne l'enregistre pas) :

   ```powershell
   .venv\Scripts\python scripts\installer_base.py
   ```

4. Importer les trois courses complètes, puis les résultats des 438 autres, sans internet :

   ```powershell
   .venv\Scripts\python scripts\importer_csv.py
   ```

   ```powershell
   .venv\Scripts\python scripts\importer_resultats.py
   ```

5. Créer le premier admin :

   ```powershell
   .venv\Scripts\python scripts\creer_admin.py
   ```

## Lancement

```powershell
.venv\Scripts\python -m flask --app app run
```

Puis ouvrir http://127.0.0.1:5000.

## Mise en ligne (Railway)

Railway lance `main.py` avec gunicorn. Les valeurs du fichier `.env` sont saisies dans l'onglet *Variables* du service
(`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `SECRET_KEY`), jamais dans git.

Pour remplir la base en ligne depuis son ordinateur, on crée un fichier `.env.railway`, lui aussi ignoré par git, avec
`DB_USER_HOST=%` et sans `DB_NAME_TEST`. On le choisit pour **ce terminal seulement**, puis on lance les scripts des
étapes 3 à 5 :

```powershell
$env:FICHIER_ENV = ".env.railway"
```

## Tests

```powershell
.venv\Scripts\python -m pytest
```

Les tests utilisent seulement la base `f1_strategie_test`, avec de petites courses fictives.

## Structure

```
main.py         point d'entrée du site en ligne
sql/            01 tables, 02 vues, 03 procédure, 04 triggers, 05 index, 06 droits
  controles/      requêtes de contrôle des données importées
scripts/        installer_base, creer_admin,
                exporter_fastf1 et importer_csv (courses avec tours),
                exporter_resultats et importer_resultats (courses sans tours)
data/           données nettoyées en CSV : un dossier par course avec tours (année_manche),
                et resultats_*.csv pour toutes les autres courses
app/
  bd.py           connexion à MySQL et requêtes paramétrées
  importation.py  import d'une course dans une transaction
  controles.py    exécute les requêtes de contrôle
  public.py       accueil, course, comparaison, statistiques
  connexion.py    connexion et déconnexion
  admin.py        administration
  formats.py      affichage des temps, des écarts et des noms de pneus
  templates/, static/
tests/          test_base (SQL), test_import (transaction), test_controles, test_resultats,
                test_web (pages et sécurité)
```

## Import et contrôle des données

Une course est importée dans **une seule transaction** (`importer_course` dans `app/importation.py`) :

1. les CSV sont lus et leurs colonnes vérifiées ;
2. les lignes sont insérées, sans être validées ;
3. les 8 contrôles bloquants cherchent des anomalies que les contraintes ne peuvent pas voir, car elles portent sur
   plusieurs lignes : tours manquants, place en double, relais qui se chevauchent, etc. ;
4. si tout est correct, `COMMIT`. Sinon, `ROLLBACK` : la base reste comme avant l'import.

Le contrôle se fait avant le `COMMIT` : la connexion de l'import voit déjà ses propres lignes, alors que les autres
connexions voient encore les anciennes données.

5 autres contrôles donnent un simple avertissement, affiché après l'import et dans Administration > Contrôler.
Pour en ajouter un, il suffit d'écrire la requête dans `sql/controles/controles.sql`, avec son titre au-dessus.

## MCD

`PARTICIPATION` est une association entre course, pilote et écurie. L'écurie y est placée car un pilote peut
changer d'équipe. `TOUR`, `RELAIS` et `ARRET_STAND` sont des entités faibles, identifiées par leur participation.

```mermaid
erDiagram
    SAISON ||--o{ COURSE : comprend
    CIRCUIT ||--o{ COURSE : accueille
    COURSE ||--o{ PARTICIPATION : concerne
    PILOTE ||--o{ PARTICIPATION : effectue
    ECURIE ||--o{ PARTICIPATION : engage
    PARTICIPATION ||--o{ TOUR : contient
    PARTICIPATION ||--o{ RELAIS : "se découpe en"
    PARTICIPATION ||--o{ ARRET_STAND : comporte
    UTILISATEUR {
        string email UK
        enum role
    }
```

## Notions du cours

| Notion | Où |
|---|---|
| Clés primaires, dont clés composées | `sql/01_tables.sql` (`tour`, `relais`, `arret_stand`) |
| Clés étrangères et `ON DELETE CASCADE` | `sql/01_tables.sql` ; utilisé par `supprimer_course` dans `app/admin.py` |
| `UNIQUE`, `CHECK`, `NOT NULL`, `ENUM` | `sql/01_tables.sql` |
| Vues, jointures, `GROUP BY`, agrégats | `sql/02_vues.sql` ; lues par `statistiques` dans `app/public.py` |
| Procédure stockée, sous-requête, `LEFT JOIN` | `sql/03_procedures.sql` ; appelée par `comparaison` dans `app/public.py` |
| Triggers `BEFORE INSERT` et `BEFORE UPDATE`, `SIGNAL` | `sql/04_triggers.sql` |
| Index et `EXPLAIN` | `sql/05_index.sql` |
| `CREATE USER`, `GRANT`, moindre privilège | `sql/06_droits.sql` |
| Transaction, `COMMIT`, `ROLLBACK` | `importer_course` dans `app/importation.py` |
| `INSERT ... ON DUPLICATE KEY UPDATE`, `COALESCE` | `enregistrer_participation` dans `app/importation.py` |
| Requêtes de contrôle : `HAVING`, `NOT EXISTS`, `UNION ALL`, fonctions de fenêtre `LAG` et `AVG ... OVER` | `sql/controles/controles.sql` ; exécutées par `app/controles.py` |
| Requêtes paramétrées (contre l'injection SQL) | `app/bd.py`, utilisé partout |
| `NULL` pour une valeur inconnue | `scripts/exporter_fastf1.py`, `app/importation.py` |

## Données et limites

**Sources.** Depuis octobre 2026, la Formule 1 exige un compte pour ses données de chronométrage, donc FastF1 ne
peut plus télécharger les tours sans compte. Les tours viennent d'un export public fait avec FastF1 :
[ttasalti/f1-2024-race-visualisation](https://github.com/ttasalti/f1-2024-race-visualisation), commit `be683c0`.
La grille, le classement et le statut viennent de FastF1, via l'API Jolpica.

**Licence.** Ce dépôt n'indique aucune licence. Il faut l'accord de son auteur avant de publier ces données.

**Refaire les CSV** (facultatif, avec internet) : placer `2024_01_all.csv`, `2024_04_all.csv` et `2024_05_all.csv`
dans `sources_fastf1/`, puis lancer `.venv\Scripts\python scripts\exporter_fastf1.py 1 4 5`.

**Courses sans tours.** Les résultats des 438 autres courses viennent aussi de FastF1, via l'API Jolpica. Pour les
refaire : `.venv\Scripts\python scripts\exporter_resultats.py 2005 2026` (quelques minutes, car l'API limite le
nombre de demandes). Le nettoyage corrige huit courses où la source se contredit :

- États-Unis 2023 et Belgique 2024 : trois pilotes disqualifiés avaient une place à l'arrivée ;
- Australie 2005 : Button (11e) et Sato (14e) manquaient dans le classement ;
- Italie et Russie 2015 : deux pilotes avaient la même place sur la grille ;
- manches 6, 9 et 21 de 2026 : un pilote partait 23e alors qu'il y a 22 voitures. Sa place devient `NULL`.

Cinq anciens pilotes ont un code choisi par nous, car la source leur donne le code d'un pilote plus récent :
Albers (`ALS`), Doornbos (`DOS`), Haryanto (`HRY`), Michael Schumacher (`SCM`) et Vergne (`JEV`).

Les saisons d'avant 2005 ne sont pas dans la base : beaucoup de pilotes n'y ont pas de code à trois lettres, alors
que `pilote.code` est obligatoire et unique.

**Vérifications.** Les temps de 3 pilotes par course (445 tours) sont identiques à ceux de Jolpica, et la grille et
le classement sont conformes pour les 60 participations.

**À savoir pour lire les chiffres :**

- La durée d'un arrêt est le temps passé dans la voie des stands, pas le temps immobile. Un passage sans changement
  de pneus, par exemple pour une pénalité, compte aussi.
- Les durées de plus de 60 secondes sont exclues des moyennes. Cela vise le drapeau rouge (Japon), mais écarte aussi
  un vrai arrêt très long : 75 s pour Bottas à Bahreïn.
- L'âge du pneu est compté depuis le début du relais. Un pneu déjà utilisé avant la course paraît plus neuf.
- La voiture s'allège en carburant, ce qui cache une partie de l'usure des pneus.
- La longueur des circuits et le pays des écuries sont `NULL`, car les sources ne les donnent pas. Un admin peut
  saisir la longueur d'un circuit ; un nouvel import ne l'efface pas.
- Au Japon, FastF1 marque comme fiables 6 tours de la relance après le drapeau rouge (tour 3, de 129 à 149 s). Ils
  augmentent la moyenne des pneus jeunes. Le contrôle « Tour fiable au temps suspect » les signale.
- Réimporter une course remplace ses données, y compris les tours corrigés à la main.
