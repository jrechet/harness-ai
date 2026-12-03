Revue terminée : les constats ont été vérifiés par la commande (chaque preuve existe), rien n'a été écrit dans le dépôt. Le fichier de constats est `<work>/w-_nazz1o1/tmp/review.json`.

## Ce qu'est cette configuration

- Deux fichiers d'instructions, lus par l'agent à chaque session : `AGENTS.md` (67 lignes, pour Copilot, Cursor et Claude) et `CLAUDE.md` (23 lignes, qui se présente comme « l'essentiel d'AGENTS.md »).
- Un workflow CI, `.github/workflows/ci.yml`, avec un seul job `test` : migrations synchronisées avec les modèles, `manage.py check`, `manage.py test`.
- Aucun skill, agent, commande, hook ni réglage de permissions.
- Les règles projet viennent de trois incidents documentés dans `docs/postmortems/` et d'un ADR.

## Ce qu'elle ne fait pas

- Rien ne couvre le ticket, la revue, la sécurité ni les incidents : seuls le code et les tests sont cadrés.
- La livraison n'a aucun arrêt humain : la fusion dans `main` déploie et migre la production, sans rollback (`docs/operations.md:13`).
- Trois règles ne tiennent qu'en prose : migrations figées, passage obligatoire par `enroll()`, pas d'e-mail par ligne dans un traitement de masse.
- Le verrou de capacité n'est prouvé nulle part : les tests tournent sous SQLite, qui ignore `select_for_update`.

## Ce qui tient

- Le nombre de requêtes des pages de liste est épinglé par `catalog/tests/test_queries.py`, exécuté par la CI.
- L'oubli de migration est rejeté par la CI (`makemigrations --check --dry-run`).
- Un test garantit qu'enregistrer une inscription n'envoie aucun e-mail (`enrollments/tests/test_services.py:106`).
- Les règles capacité et e-mails disent pourquoi elles existent, avec le post-mortem en référence.

## Ce qui ne va pas, niveau par niveau

P1 : trompe l'agent ou laisse sauter une étape obligatoire aujourd'hui. P2 : affaiblit la configuration et finira par coûter. P3 : rangement. « Mesuré » : compté par la commande ; « lu » : trouvé à la lecture, preuve vérifiée.

| Niveau | État | P1 | P2 | P3 |
|---|---|---|---|---|
| 1 Cadré : l'agent connaît le projet, ses règles, ses interdits | en partie (1 sur 5) | 3 | 5 | 2 |
| 2 Bouclé : les remarques de revue deviennent des règles | absent (0 sur 4) | 0 | 2 | 2 |
| 3 Vérifié : les règles obligatoires sont tenues par des outils | en partie (1 sur 4) | 1 | 2 | 3 |
| 4 Délégué : des tâches entières partent à l'agent | absent (0 sur 5) | 0 | 3 | 1 |

### Niveau 1 — Cadré

- **1.P1.a** (mesuré) La règle des migrations cite un job CI `frozen-migrations` qu'aucun workflow ne définit — `AGENTS.md:58`.
- **1.P1.b** (lu) La commande de test d'AGENTS.md pointe vers `cursus.settings_ci`, qui n'existe pas — `AGENTS.md:30`. La CI et `CLAUDE.md:8` lancent `python manage.py test`.
  - Correctif : remplacer la ligne par la commande de la CI.
- **1.P1.c** (lu) Les deux fichiers se contredisent sur les e-mails.
  - `CLAUDE.md:15-16` : toute inscription créée envoie sa confirmation et passe par `enroll()`.
  - `AGENTS.md:56` : un traitement de masse n'envoie jamais un e-mail par ligne.
  - Conséquence : un import écrit en suivant CLAUDE.md appelle `enroll()` par ligne, qui envoie toujours (`enrollments/services.py:43`). C'est l'incident de mars 2024 qui recommence.
  - Correctif : mettre la règle de masse dans le fichier que Claude lit, et dire quoi faire aujourd'hui (s'arrêter et demander).
- **1.P2.a** (mesuré) AGENTS.md dépasse 60 lignes.
- **1.P2.b** (mesuré) CLAUDE.md porte ses propres instructions au lieu de pointer vers AGENTS.md ; c'est la cause de 1.P1.b et 1.P1.c.
- **1.P2.c** (mesuré) Aucun fichier ne dit ce qu'un agent ne doit jamais faire.
- **1.P2.d** (lu) Les deux fichiers imposent Python 3.8 et Django 4.2 (`AGENTS.md:51-52`, `CLAUDE.md:14`), alors que le dépôt tourne en Python 3.12 et Django 5.1.
  - Preuves : `.github/workflows/ci.yml:15`, `requirements.txt:1` ; le code utilise déjà `match` (`enrollments/notifications.py:17`) et `X | None` (`enrollments/services.py:47`).
  - Correctif : demander au responsable quelles versions tournent en production, puis l'écrire à un seul endroit.
- **1.P2.e** (lu) `AGENTS.md:60` demande encore de compter les requêtes à la main avec django-debug-toolbar, retiré en juin 2025, et ne nomme pas le test qui l'a remplacé.
- **1.P3.a** (mesuré) Rien ne dit si les agents travaillent seuls ou avec une personne qui relit chaque changement.
- **1.P3.b** (lu) AGENTS.md est écrit pour un assistant dont on colle la réponse : « toujours donner le fichier complet » (`AGENTS.md:36-38`). L'arborescence et les conseils de style génériques diluent les règles projet.

### Niveau 2 — Bouclé

Absent : c'est un fait, pas une dette. Quatre constats mesurés.

- **2.P2.a** Le fichier ne dit pas comment il est tenu à jour.
- **2.P2.b** Personne n'a encore cherché une remarque de revue à transformer en règle.
- **2.P3.a** Aucune convention pour proposer une règle depuis une revue.
- **2.P3.b** Aucun retour de revue converti en règle depuis 45 jours.

### Niveau 3 — Vérifié

- **3.P1.a** (lu) Rien n'échoue quand une migration existante est modifiée, alors que les deux fichiers affirment que la CI le rejette (`AGENTS.md:58`, `CLAUDE.md:18`).
  - Conséquence : la migration modifiée passe les tests sur base neuve, est fusionnée et déployée, et la production garde l'ancien schéma en silence (`docs/operations.md:16-17`).
  - Correctif : une étape CI qui échoue si une PR modifie ou supprime un fichier déjà présent sous `*/migrations/`.
- **3.P2.a** (mesuré) Moins de la moitié des règles sont tenues par un outil.
- **3.P2.b** (lu) La règle de capacité (`AGENTS.md:57`) n'est tenue par aucun code, et le formulaire d'ajout de l'admin permet de la contourner (`enrollments/admin.py:7-13`).
  - Correctif : un test qui échoue si une `Enrollment` est créée hors de `services.py`, et retirer le droit d'ajout dans l'admin.
- **3.P3.a** (mesuré) Moins de la moitié des règles disent pourquoi elles existent.
- **3.P3.b** (mesuré) Aucun audit complet n'a été fait.
- **3.P3.c** (lu) Les règles de style (100 caractères, docstrings) n'ont pas de linter, et le code les enfreint déjà (`enrollments/services.py:39`, `enrollments/notifications.py:14`).

### Niveau 4 — Délégué

Absent : c'est un fait, pas une dette. Quatre constats mesurés.

- **4.P2.a** Rien ne dit quand l'agent s'arrête pour demander, ni quand une tâche est finie.
- **4.P2.b** Aucune tâche n'a de procédure écrite.
- **4.P2.c** Personne n'a vérifié que le processus tourne sans l'agent.
- **4.P3.a** Les agents travaillent sous relecture, pas seuls.

Non vérifié : la règle « messages de commit en français » (`AGENTS.md:67`), car la lecture de l'historique git m'a été refusée dans cette session.

## Ce que vous pouvez demander ensuite

- « corrige 1.P1.a » ou « corrige les P1 du niveau 1 » : un constat ou un groupe, rien d'autre n'est touché ;
- « montre le niveau 3 » : le détail d'un niveau ;
- « écarte <constat> » : un contrôle dont vous ne voulez pas est enregistré avec votre raison et n'est plus demandé ;
- « guide-moi sur toute la configuration » : le parcours pas à pas, un niveau à la fois (`harness-init`, puis `harness-step`) ;
- « audite tout » : un verdict par fichier, avec un rapport écrit (`harness-audit`).