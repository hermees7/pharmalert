# PharmAlerte

Plateforme web pour les pharmacies d'officine : surveiller automatiquement la disponibilité des
médicaments en rupture chez les grossistes-répartiteurs et recevoir un email dès qu'ils redeviennent
commandables.

> **État actuel (MVP) :** tout fonctionne de bout en bout avec un **grossiste de démonstration** dont
> les statuts sont **fictifs** et signalés « DÉMO » partout (interface, historique, emails, base de
> données). Le connecteur **OCP Pharmalia** est prêt à être branché mais **désactivé** tant que
> Phoenix OCP n'a pas autorisé par écrit un canal d'accès (API, PharmaML ou automatisation autorisée).
> Voir l'analyse de faisabilité du projet.

## Fonctionnalités du MVP

| Exigence | Où |
| --- | --- |
| Création de compte, connexion, mot de passe oublié, profil, email de notification | `backend/app/routers/auth.py`, pages `(auth)` et `/profil` |
| Ajout d'un médicament par nom, CIP7, CIP13, EAN-13 ou scan (EAN-13 / DataMatrix) | `backend/app/routers/medications.py`, `/medicaments/ajouter`, `components/BarcodeScanner.tsx` |
| Fiche : nom, DCI, laboratoire, dosage, forme, conditionnement, CIP, EAN-13 | Import BDPM : `backend/app/services/bdpm.py` |
| Surveillance de plusieurs médicaments, chez plusieurs grossistes | `backend/app/routers/watches.py` |
| Vérification automatique toutes les 2 h (30 min à 6 h, ou manuelle), plafonnée par grossiste | `backend/app/worker.py`, `backend/app/services/monitoring.py` |
| Historique : date, grossiste, statut, quantité, libellé brut, retour en stock | table `availability_checks`, page `/medicaments/[id]` |
| Email au retour en stock, sans répétition, nouvelle alerte après une nouvelle rupture | `backend/app/statuses.py` (`should_notify`), `services/notifications.py` |
| Tableau de bord : compteurs, filtres, recherche, tri, comparaison des grossistes | `/tableau-de-bord` |
| Gestion des comptes grossistes, identifiants chiffrés | `backend/app/routers/wholesalers.py`, `/grossistes` |

## Architecture

```
Navigateur (Next.js) ──/api──▶ API FastAPI ──▶ PostgreSQL
                                   ▲
Celery Beat (toutes les 5 min) ──▶ Redis ──▶ Workers Celery ──▶ Connecteurs grossistes
                                                   └──▶ Emails (SMTP : Brevo, Mailjet, SendGrid…)
```

- **Frontend** : Next.js 16 (App Router, TypeScript, Tailwind). Les appels `/api/*` sont relayés vers
  FastAPI sur la même origine : cookie de session `httpOnly`, `SameSite=Lax`, sans CORS.
- **Backend** : FastAPI, SQLAlchemy 2, PostgreSQL.
- **Tâches** : Celery + Redis. `dispatch_due_checks` regroupe les vérifications dues par
  pharmacie × grossiste × compte, `check_batch` les exécute avec 3 nouvelles tentatives (délai croissant)
  en cas d'indisponibilité passagère. Le catalogue BDPM est rafraîchi chaque mois.
- **Connecteurs** : `backend/app/connectors/`. Un connecteur par grossiste, interface commune
  `WholesalerConnector.check_availability(credentials, cip13_list)`.

### Source ANSM (signal national, sans identifiants)

Le connecteur `ansm` (`backend/app/connectors/ansm.py`) lit la liste publique
[Disponibilité des produits de santé — Médicaments](https://ansm.sante.fr/disponibilites-des-produits-de-sante/medicaments)
de l'ANSM. Ce n'est pas un grossiste : il indique le statut **national** déclaré pour les médicaments
d'intérêt thérapeutique majeur, pas le stock d'une agence.

| Libellé ANSM | Statut PharmAlerte |
| --- | --- |
| Rupture de stock | `rupture` |
| Tension d'approvisionnement | `stock_limite` |
| Remise à disposition | `disponible` (au niveau du laboratoire : délai possible jusqu'à l'officine) |
| Arrêt de commercialisation | `ne_se_fait_plus` |
| Absent de la liste | `a_confirmer` (l'absence ne prouve pas la disponibilité) |

Accès vérifié le 03/12/2026 : robots.txt de l'ANSM ouvert (`Allow: /`), réutilisation selon le CRPA
(L. 321-1 et suivants) en citant la source et la date de mise à jour, ce que fait chaque libellé
(« ANSM, mis à jour le … »). Sobriété : liste en cache 1 h, fiches détaillées (codes CIP/CIS) en cache
7 jours, 1 requête toutes les 2 s, 20 fiches au plus par vérification, vérification toutes les 4 h au plus.

### Statuts

`disponible`, `stock_limite`, `rupture`, `manque_magasin`, `ne_se_fait_plus`, `a_confirmer`,
`non_reference`. Une erreur (identifiants refusés, MFA demandée, grossiste injoignable) donne toujours
`a_confirmer`, jamais `disponible`, et ne déclenche jamais d'alerte.

### Ajouter un grossiste

1. Créer `backend/app/connectors/<grossiste>.py` avec une classe héritant de `WholesalerConnector`.
2. Traduire les libellés du grossiste vers `Availability` et renseigner `raw_label`.
3. Fixer `min_interval_minutes` selon l'accord avec le grossiste, puis passer `enabled = True`.
4. L'ajouter à `_CONNECTORS` dans `backend/app/connectors/__init__.py`.

Règles impératives : uniquement des canaux autorisés par le grossiste ; ne jamais contourner un CAPTCHA,
une authentification multifacteur ou une limite de débit (lever `MfaRequiredError`) ; ne jamais
journaliser d'identifiants.

## Sécurité et RGPD

- Mots de passe utilisateurs hachés en **Argon2id** ; réinitialisation par jeton à usage unique
  (1 h, seule l'empreinte SHA-256 est stockée).
- Identifiants grossistes chiffrés en **AES-256-GCM** (`CREDENTIALS_ENCRYPTION_KEY`), déchiffrés
  uniquement en mémoire dans le worker, **jamais renvoyés** par l'API.
- Filtre de journaux qui masque mots de passe, jetons, cookies et en-têtes `Authorization`.
- **Isolation stricte** : chaque requête filtre sur la pharmacie de l'utilisateur ; les tests vérifient
  qu'une pharmacie ne peut ni lire ni modifier les données d'une autre.
- Protection CSRF (en-tête `X-Requested-With` obligatoire + cookie `SameSite`), limitation des tentatives
  de connexion, en-têtes de sécurité.
- Aucune donnée patient n'est collectée. Hébergement recommandé en France / UE.

## Lancer le projet

### Le plus simple (Mac)

Installer Docker Desktop, l'ouvrir, puis dans le Terminal, depuis le dossier du projet : `./demarrer.sh`.
Le script crée la configuration, démarre tout, importe la BDPM et ouvre http://localhost:3000.

### Avec Docker (manuellement)

```bash
cp .env.example .env        # puis renseigner SECRET_KEY et CREDENTIALS_ENCRYPTION_KEY
docker compose up --build -d
docker compose run --rm api python -m app.services.bdpm   # import initial de la BDPM (~1 min)
```

- Application : http://localhost:3000
- Emails envoyés (Mailpit) : http://localhost:8025
- Documentation de l'API : http://localhost:8000/api/docs

### Sans Docker

```bash
# Backend (PostgreSQL et Redis lancés localement)
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
export SECRET_KEY=... CREDENTIALS_ENCRYPTION_KEY=... DATABASE_URL=postgresql+psycopg://...
python -m app.services.bdpm
uvicorn app.main:app --reload
celery -A app.worker worker --loglevel=info
celery -A app.worker beat --loglevel=info

# Frontend
cd frontend
npm install
BACKEND_URL=http://localhost:8000 npm run dev
```

### Tests

```bash
cd backend && python -m pytest       # nécessite une base PostgreSQL de test (TEST_DATABASE_URL)
cd frontend && npm run lint && npx tsc --noEmit && npm run build
```

Les tests utilisent des médicaments **synthétiques** au format BDPM (« TESTAMOX »…), pas de vraies
spécialités.

## Avant la mise en production

- Obtenir l'accord écrit de Phoenix OCP et implémenter le connecteur dans le canal autorisé.
- Remplacer `create_all` par des migrations **Alembic**.
- Déplacer la limitation des tentatives de connexion dans Redis (plusieurs instances).
- `ENVIRONMENT=production`, `COOKIE_SECURE=true`, HTTPS, clé de chiffrement dans un coffre de secrets,
  sauvegardes PostgreSQL chiffrées quotidiennes, supervision (Sentry…).
- Mentions légales, politique de confidentialité, registre des traitements (RGPD).

## Source des données

Base de données publique des médicaments — ANSM, HAS, Assurance maladie —
https://base-donnees-publique.medicaments.gouv.fr — Licence ouverte. Mise à jour mensuelle.
