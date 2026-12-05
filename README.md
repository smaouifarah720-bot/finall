# baweba — بوابة

Prototype d’inclusion financière avec une API Django REST et une interface React/Vite.

## Arborescence

```text
.
├── compose.yaml       # Services PostgreSQL, Django et Vite
├── .env.example       # Variables à renseigner dans .env
├── backend/
│   ├── config/        # Configuration Django et routes
│   ├── manage.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── …             # Applications Django détaillées ci-dessous
└── frontend/
    ├── src/          # Interface React et tableaux de bord
    ├── package.json
    ├── package-lock.json
    └── Dockerfile
```

## Démarrage avec Docker Compose

Avec Docker et le plugin Compose, copier le fichier d’exemple depuis la racine.

```powershell
Copy-Item .env.example .env
```

Renseigner deux valeurs aléatoires distinctes dans `.env` pour `DJANGO_SECRET_KEY` et `POSTGRES_PASSWORD`, puis lancer les services.

```powershell
docker compose config --quiet
docker compose up --build
```

Interface sur `http://127.0.0.1:5173`, API sur `http://127.0.0.1:8001/api/` et administration Django sur `http://127.0.0.1:8001/admin/`. Django applique les migrations au démarrage. PostgreSQL et les fichiers téléversés sont conservés dans des volumes Docker. Le premier démarrage initialise une base PostgreSQL vide, indépendante du fichier SQLite local.

Pour créer un compte administrateur dans la base Docker, exécuter `docker compose exec backend python manage.py createsuperuser`. Pour arrêter les services et conserver les volumes, utiliser `docker compose down`.

## Démarrage local avec SQLite

API, depuis `backend/` :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:DJANGO_SECRET_KEY = (python -c "import secrets; print(secrets.token_urlsafe(48))")
$env:DJANGO_DEBUG = "1"
python manage.py migrate
python manage.py runserver 127.0.0.1:8001
```

Interface, depuis `frontend/`, avec Node.js 22 :

```powershell
npm ci
npm run dev
```

L’API est sur `http://127.0.0.1:8001/api/`. L’interface utilise le port API 8001 par défaut. Il est modifiable via `VITE_API_URL`.

## Démonstration

Le seed crée un agent bancaire, trois sociétés avec leur contact, dix candidats et un administrateur. Il génère des CV PDF et des avatars fictifs, initialise plusieurs étapes du parcours et crée les notifications in-app associées. Il peut être relancé sans dupliquer les comptes ou les dossiers existants.

Avec Compose, renseigner `NORIA_DEMO_PASSWORD` dans le fichier `.env` avant le démarrage. Utiliser un mot de passe dédié à la démonstration d’au moins 12 caractères, puis charger les exemples.

```powershell
docker compose exec backend python manage.py seed_demo
```

En local, dans le terminal du backend, les commandes suivantes préparent une base et un dossier média distincts. Exécuter cette séquence avant de démarrer Django. Conserver le même terminal pour lancer le serveur.

```powershell
$env:DJANGO_SECRET_KEY = (python -c "import secrets; print(secrets.token_urlsafe(48))")
$env:DJANGO_DEBUG = "1"
$env:DJANGO_SQLITE_PATH = Join-Path $PWD "demo.sqlite3"
$env:DJANGO_MEDIA_ROOT = Join-Path $PWD "demo-media"
$env:NORIA_DEMO_PASSWORD = Read-Host "Mot de passe dédié à la démonstration"
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8001
```

Tous les comptes du seed utilisent la valeur fournie dans `NORIA_DEMO_PASSWORD` lors de leur création.

| Compte | Parcours à présenter |
| --- | --- |
| `banque@noria.test` | Filtrer le domaine Finance. Valider **Amal Exemple** pour déclencher l’affectation automatique. Dans le classement startup, ouvrir **Solstice Budget** pour rendre une décision de crédit. |
| `atlas@noria.test` | Étudier le dossier d’Amal après validation bancaire. |
| `tilia@noria.test` | Retenir **Yanis Exemple** et lui proposer un créneau d’entretien. |
| `tandem@noria.test` | Saisir le résultat de l’entretien fictif de **Nour Exemple**, dont le créneau est déjà passé. Un résultat favorable ouvre le compte. |
| `candidat01@noria.test` à `candidat10@noria.test` | Consulter le score, l’historique et les notifications. **Nour Exemple** utilise `candidat03@noria.test`. **Aya Exemple**, via `candidat10@noria.test`, peut encore déposer son projet startup. |
| `admin@noria.test` | Consulter les KPI et les graphiques, puis actualiser les statistiques après ouverture d’un compte. |

## Documentation API et vérifications

- [Swagger UI local](http://127.0.0.1:8001/api/docs/) est disponible lorsque Django tourne avec `DJANGO_DEBUG=1`. Ses ressources sont fournies avec le backend.
- [Schéma OpenAPI local](http://127.0.0.1:8001/api/schema/) décrit les routes, les données attendues et le schéma d’authentification JWT. Dans Swagger, se connecter via `/api/auth/login/`, puis utiliser le jeton `access` dans **Authorize**.

Depuis `backend/`, avec l’environnement Python actif et `DJANGO_SECRET_KEY` défini.

```powershell
python manage.py test
python manage.py makemigrations --check --dry-run
python manage.py spectacular --validate --fail-on-warn --file (Join-Path $env:TEMP "noria-openapi.yaml")
```

Depuis `frontend/`, après `npm ci`, exécuter `npm run build` pour vérifier le typage et compiler l’interface.

## Rôles

- Candidat (`user`) crée son compte via l’API d’inscription ou à la soumission et consulte uniquement son dossier.
- Agent bancaire (`bank_agent`) consulte les dossiers et les pièces dans le back-office, valide les dossiers, affecte les partenaires et saisit les décisions de crédit. Pour provisionner un agent, ajouter son compte au groupe Django `bank_agent`.
- Partenaire (`partner`) consulte et traite uniquement les dossiers affectés à son compte pour une société active dont il est le contact.
- Administrateur (`admin`, compte `is_staff`) accède à la console React et à Django Admin (`/admin/`), selon ses permissions Django.

L’API accepte les jetons d’accès avec l’en-tête `Authorization: Bearer <access>`. Les anciens jetons DRF exigent une nouvelle connexion. Les rôles sont déterminés côté serveur à chaque requête.

| Méthode et route | Contrat |
| --- | --- |
| `POST /api/auth/register/` | `email`, `password`, `first_name`, `last_name` → `access`, `refresh`, `role`. |
| `POST /api/auth/login/` | `email`, `password` → `access`, `refresh`, `role`. |
| `POST /api/auth/refresh/` | `refresh` → nouveaux jetons `access` et `refresh`. |
| `POST /api/auth/logout/` | `refresh` → révocation du jeton de renouvellement. |
| `GET /api/auth/me/` | Jeton d’accès requis. Retourne l’identité et le rôle. |

Le jeton d’accès expire après 15 minutes. Le jeton de renouvellement expire après un jour et sa rotation invalide l’ancien jeton. Les installations locales existantes doivent exécuter `python manage.py migrate` pour créer les tables de révocation.

## Apps backend

- `accounts` : connexion par e-mail, jetons et résolution du rôle (`user`, `bank_agent`, `partner`, `admin`).
- `applications` : identité, pièces, consentement, classification indicative du CV et dossier candidat.
- `credit` : évaluation et décision de crédit des owners.
- `partners` : organismes, affectations, décisions et espace partenaire.
- `interviews` : rendez-vous et résultat d’entretien.
- `banking` : état d’ouverture et référence du compte.
- `workflow` : transitions et journal d’audit.
- `notifications` : boîte in-app, lecture et livraison des e-mails.
- `backoffice` : agrégation des dossiers et API staff pour piloter les modules.

Les champs des modules métier sont liés en `OneToOne` au dossier ; la migration les copie depuis l’ancien modèle central. L’API de soumission et de consultation candidat reste sous `/api/applications/`, l’API staff sous `/api/admin/`, et l’API partenaire sous `/api/partners/`.

Pour activer un partenaire : créer un utilisateur, l’ajouter au groupe `partner`, puis créer un organisme dans Django Admin et renseigner son `contact_user`. Le staff peut alors affecter des dossiers à cet organisme depuis le back-office.

## Candidatures et analyse du CV

| Méthode et route | Usage |
| --- | --- |
| `POST /api/applications/` | Dépôt multipart. Un candidat connecté utilise son compte existant. Le dépôt public inclut `email` et `password`. |
| `GET /api/applications/` | Liste paginée des dossiers du candidat connecté. |
| `GET /api/applications/mine/` | Dernier dossier du candidat, avec le résultat de l’analyse lorsqu’il est disponible. |
| `GET /api/applications/{id}/timeline/` | Historique paginé des statuts visibles par le candidat. |
| `GET /api/applications/{id}/documents/{cv ou photo}/` | Téléchargement privé pour le candidat propriétaire. Les opérateurs autorisés utilisent la route équivalente sous `/api/admin/`. |

Le dépôt répond avec le statut `submitted`. Après validation de la transaction, un thread extrait le texte du CV et enregistre le domaine, les mots-clés repérés et un score indicatif sur 100. Le dossier passe ensuite à `analyzed` ou à `review` si le texte manque ou si le classement est incertain. Les PDF scannés nécessitent une vérification manuelle en l’absence de texte extractible. Les formats DOCX et TXT restent acceptés pour les dossiers du prototype.

Le classificateur reçoit le texte extrait via `classify_text`. Cette interface peut servir de point d’intégration pour un autre moteur. Le texte brut est conservé en base et reste hors des réponses de l’API.

La file d’analyse du MVP est en mémoire. Après un arrêt du serveur, la commande `python manage.py analyze_pending_cvs` reprend les dossiers encore soumis. Avec Docker, utiliser `docker compose exec backend python manage.py analyze_pending_cvs`.

## Banque, crédit et affectation

| Méthode et route | Usage |
| --- | --- |
| `POST /api/startup-project/` | Dépôt d’un projet pour son propre dossier `owner` analysé. Fournir `application`, `name`, `sector`, `description` et `requested_amount`. |
| `GET /api/bank/applications/` | Liste paginée. Filtres `status`, `domain`, `score`, `min_score` et `max_score`. Les filtres de score s’appliquent à l’analyse du CV. |
| `GET /api/bank/applications/{id}/` | Détail, analyse du CV, projet éventuel et historique. |
| `POST /api/bank/applications/{id}/validate/` | Valide l’analyse. Fournir `domain` si le dossier est à vérifier. Pour une candidature emploi, la validation cherche une société éligible. |
| `GET /api/bank/partners/` | Liste des sociétés éligibles à une affectation. |
| `POST /api/bank/applications/{id}/assign/` | Affecte un dossier emploi validé. Fournir `partner_id` pour sélectionner une société ou envoyer un objet vide pour utiliser le domaine. |
| `POST /api/bank/applications/{id}/credit-decision/` | Enregistre la décision de l’opérateur pour un projet évalué. Fournir `decision` (`approved` ou `declined`) et une `note` facultative. |
| `GET /api/bank/owners/ranking/` | Classement paginé par score de projet décroissant. À score égal, le plus petit identifiant de dossier passe en premier. |

Le score startup de démonstration mesure la complétude du dossier sur 100. Les champs obligatoires donnent 40 points et la description apporte un point par mot, jusqu’à 60. La décision de crédit reste manuelle.

La validation d’une candidature emploi choisit la première société active dont un domaine correspond et dont le contact a le rôle partenaire. Sans correspondance, le dossier reste en attente de la banque. L’opérateur peut le réaffecter tant que le partenaire n’a rendu aucune décision. Les domaines supplémentaires se configurent dans Django Admin en renseignant une liste JSON, par exemple `["Finance", "Informatique"]`.

## Partenaires, entretiens et comptes simulés

| Méthode et route | Usage |
| --- | --- |
| `GET /api/partner/applications/` | Liste paginée des dossiers de la société, avec les informations d’entretien disponibles. Le champ `application` identifie le dossier. |
| `GET /api/partner/applications/{id}/` | Fiche d’un dossier actuellement affecté à la société, avec le profil et l’analyse du CV. |
| `GET /api/partner/applications/{id}/documents/cv/` | Téléchargement du CV pour le contact de la société affectée. |
| `POST /api/partner/applications/{id}/decision/` | Indique la décision de la société (`pending`, `accepted` ou `declined`). Une décision définitive peut être répétée à l’identique. |
| `POST /api/interviews/` | Planifie ou replanifie l’entretien pour un dossier accepté par la société. Fournir `application`, `scheduled_at` en ISO 8601 avec fuseau, et `location` (lieu ou lien). |
| `POST /api/interviews/{id}/outcome/` | Enregistre le résultat à partir de l’heure planifiée. Fournir `outcome` (`favorable` ou `unfavorable`) et une `note` facultative. L’identifiant est celui de l’entretien. |

Un entretien favorable ou un crédit accordé crée immédiatement un compte de démonstration dont la référence commence par `NORIA-DEMO-`. Le dossier conserve dans son historique l’acceptation ou l’accord, puis la création du compte. La répétition d’un résultat favorable ne recrée aucun compte. Le candidat retrouve le rendez-vous et, après ouverture, la référence et la date d’ouverture via `GET /api/applications/mine/`.

Les routes historiques sous `/api/partners/assignments/` restent disponibles, avec les mêmes règles de décision.

## Notifications

| Méthode et route | Usage |
| --- | --- |
| `GET /api/notifications/` | Liste paginée des notifications du candidat et compteur global `unread_count`. Ajouter `?unread=true` pour n’afficher que les notifications non lues. |
| `PATCH /api/notifications/{id}/read/` | Marque une notification comme lue. La répétition conserve sa date de lecture initiale. |

La soumission et chaque transition enregistrent une notification in-app dans la même transaction que le dossier. Si le candidat a une adresse e-mail, un message générique est placé en file et traité en arrière-plan après validation de la transaction. En développement, Django affiche les e-mails dans la console de l’API.

La commande `python manage.py send_pending_notifications` reprend les e-mails en attente ou en échec. Avec Compose, utiliser `docker compose exec backend python manage.py send_pending_notifications`. Si un arrêt survient pendant un envoi, l’état « En cours d’envoi » reste visible dans Django Admin pour vérification avant toute réémission.

## Interface candidat

L’accueil présente les deux parcours. Les routes `/inscription` et `/connexion` ouvrent la session, puis `/candidature` guide le candidat en trois étapes. Le dépôt public conserve la possibilité de créer le compte au moment de l’envoi.

L’espace `/espace-candidat` affiche le statut, l’historique, l’analyse du CV, les documents privés et les notifications. Les porteurs de projet peuvent transmettre leur dossier startup depuis cet espace après analyse du CV. Les candidats du parcours emploi retrouvent le créneau fixé par la société partenaire et peuvent l’ajouter à leur calendrier.

Le frontend utilise React Router, Axios et Tailwind. Il est livré en français. La configuration de langue et de direction est centralisée dans `frontend/src/locale.ts`, et les nouveaux écrans utilisent des propriétés CSS logiques pour préparer le sens droite-à-gauche.

## Espaces professionnels

- `/banque` donne accès à la file des dossiers, avec filtres de statut, de domaine et de score CV. La fiche permet la validation, l’affectation et la décision de crédit. Le classement des projets se trouve sous `/banque/classement`.
- `/partenaire` affiche les candidatures confiées à la société. La fiche permet de consulter le CV, de rendre une décision et de planifier, déplacer ou clôturer un entretien.
- `/administration` affiche les volumes de candidatures et de comptes ouverts, les dépôts sur 14 jours, les domaines et les statuts. Les graphiques Recharts ont des données lisibles sous forme de listes. La vue utilise `GET /api/stats/overview/`, réservé aux administrateurs.

Ce prototype local utilise uniquement des CIN, photos et CV fictifs. Les comptes de démonstration utilisent un mot de passe dédié, et les e-mails de développement restent dans la console.
