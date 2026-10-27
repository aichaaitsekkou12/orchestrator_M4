# medical-backend-orchestrator — M4 — Orchestrateur

> **Squelette d'architecture** : ce dépôt contient l'arborescence, le rôle de chaque fichier et les contrats à respecter. **Aucune logique n'est écrite** : c'est au responsable (Membre 4) de l'implémenter.

## 1. Rôle
Router sans réfléchir à la place des autres : recevoir une intention DÉJÀ décidée par M3, appeler le bon service avec le bon délai, contrôler la conformité de la réponse, la normaliser et protéger la plateforme des pannes.

**Pile technique :** Django 5.2 + DRF, requests/httpx pour appeler M1 et M2, simulateurs en bibliothèque standard

**Port :** 8004

## 2. Responsabilités
- Valider la requête d'orchestration (intent, message, request_id, parameters, intent_confidence, diagnosis_state, answer)
- Router selon une table versionnée : appointment → M1 POST /v1/appointments/requests ; symptom_question → M2 POST /v1/diagnosis/steps ; general_question → M2 POST /v1/questions/general ; unknown → INTENT_NOT_ROUTABLE
- Pour symptom_question : sans diagnosis_state, `message` est transmis comme `symptom` ; avec diagnosis_state, l'état et la réponse sont transmis TELS QUELS (jamais lus ni conservés) ; diagnosis_state autorisé seulement avec symptom_question
- Appeler avec un délai par liaison, X-Request-ID et le jeton propre à la liaison ; aucun réessai sur la prise de rendez-vous, un réessai permis sur M2 (sans effet de bord)
- Contrôler la réponse du service contre son contrat ; non conforme → 502 INVALID_SERVICE_RESPONSE (contenu brut jamais transmis)
- Normaliser : status, request_id, intent, service, type (appointment | answer | question | diagnosis), data inchangé, duration_ms ; type question si data.state=in_progress, diagnosis si final ou emergency
- Traduire les erreurs : connexion refusée → 503, délai → 504, 401/400/5xx du service → codes normalisés
- GET /health : état des services (up|down|unknown) ; la panne d'un service donne `degraded`, jamais 503 ; GET /v1/routes : table de routage en lecture seule
- Fournir des SIMULATEURS de M1 et M2 (et pas de logique métier) pour que chacun développe seul

## 3. Hors périmètre (ne pas faire)
- Détecter ou re-détecter une intention (aucune demande à classer)
- Logique métier des services ; interprétation du contenu des réponses (hors indicateur data.state)
- Mémoire de conversation, persistance, base de données partagée avec les services
- Appels asynchrones (version de base : synchrone requête-réponse)
- Journaliser un contenu de demande, de réponse ou un jeton d'état

## 4. Qui appelle qui
- **Appelé par :** M3 uniquement (réseau interne, X-Internal-Token)
- **Appelle :** M1 (jeton M1_INTERNAL_TOKEN) et M2 (jeton M2_INTERNAL_TOKEN)

## 5. Interfaces
| Méthode | Chemin | Accès | Contenu |
|---|---|---|---|
| GET | `/health` | Sans jeton | status ok|degraded, services{m1,m2}, routing_table_version |
| POST | `/v1/orchestrate` | X-Internal-Token | Corps : request_id, intent (4 valeurs), message (≤ 2000), parameters, intent_confidence, [diagnosis_state, answer]. Réponse : status, request_id, intent, service, type, data, duration_ms |
| GET | `/v1/routes` | X-Internal-Token | Table de routage : routes[{intent, service, path, timeout_s, idempotent}], version |

Règles communes (voir `00_LISEZ-MOI.md` à la racine du ZIP) : JSON UTF-8 ; `X-Request-ID` ; `X-Internal-Token` ; format d'erreur commun ; dates ISO 8601 avec décalage.

## 6. Arborescence commentée
```
medical-backend-orchestrator/
├── .github/
│   └── workflows/
│       └── ci.yml   # CI : checkout, Python 3
├── config/
│   ├── __init__.py   # Paquet de configuration
│   ├── asgi.py   # Point d'entrée ASGI (non utilisé en version de base)
│   ├── settings.py   # Configuration lue **uniquement** dans les variables d'environnement (v
│   ├── urls.py   # Routes racine : /health sans jeton, puis le préfixe versionné du servi
│   └── wsgi.py   # Point d'entrée gunicorn : config
├── docs/
│   └── openapi.yaml   # Contrat OpenAPI 3
├── orchestrator/
│   ├── __init__.py   # Paquet applicatif
│   ├── apps.py   # Déclaration ; charge la table de routage
│   ├── clients.py   # Appels HTTP vers M1 et M2 : en-têtes X-Request-ID et jeton de la liais
│   ├── errors.py   # ApiError et table complète des codes (400, 401, 422, 502, 503, 504, 50
│   ├── exception_handler.py   # Toute exception DRF/Django → format d'erreur commun
│   ├── middleware.py   # X-Request-ID (propagé aux services) et X-Internal-Token (échec fermé)
│   ├── normalizer.py   # Construit la réponse normalisée : service, type (règles ci-dessus), da
│   ├── permissions.py   # Contrôle du jeton interne pour DRF
│   ├── routing.py   # Table de routage versionnée (intention → service, chemin, délai, idemp
│   ├── serializers.py   # Validation de la requête d'orchestration (intent ∈ liste fermée, messa
│   ├── urls.py   # Routes /v1/orchestrate, /v1/routes
│   ├── validators.py   # Contrôle de conformité des réponses M1 et M2 contre leurs contrats (ch
│   └── views.py   # OrchestrateView, RoutesView, HealthView : fines
├── simulators/
│   ├── __init__.py   # Paquet des simulateurs (bibliothèque standard, sans dépendance)
│   ├── m1_sim.py   # Simulateur de M1 : reproduit le contrat (3 résultats déterministes sel
│   ├── m2_sim.py   # Simulateur de M2 : réponse générale avec source ou fallback ; diagnost
│   └── run_simulators.py   # Lance les deux simulateurs sur les ports 9001 et 9002 pour développer 
├── tests/
│   ├── __init__.py
│   ├── test_conformity.py   # Réponses hors contrat → 502
│   ├── test_diagnosis_transport.py   # Transport de l'état sans lecture ni modification, types question/diagn
│   ├── test_errors.py   # Un scénario par code d'erreur
│   ├── test_resilience.py   # Délais, panne d'un service, réessais
│   ├── test_routing.py   # Table et routage par intention
│   └── test_simulators_contract.py   # Les simulateurs respectent les contrats
├── .dockerignore   # Exclut 
├── .env.example   # Liste de toutes les variables avec des valeurs FACTICES (change-me-…)
├── .gitignore   # Ignore 
├── Dockerfile   # Image python:3
├── README.md   # Guide du dépôt
├── manage.py   # Point d'entrée Django (commandes : runserver, migrate, test, commandes
└── requirements.txt   # Django, djangorestframework, requests, gunicorn
```

### Détail du rôle de chaque fichier
- `manage.py` — Point d'entrée Django (commandes : runserver, migrate, test, commandes de gestion du dépôt).
- `config/__init__.py` — Paquet de configuration.
- `config/settings.py` — Configuration lue **uniquement** dans les variables d'environnement (voir .env.example).
    - DJANGO_SECRET_KEY obligatoire hors DJANGO_DEBUG=1 : le démarrage échoue explicitement s'il manque
    - ALLOWED_HOSTS lu dans DJANGO_ALLOWED_HOSTS (en Docker : le nom du service, ex. m1)
    - EXCEPTION_HANDLER DRF = gestionnaire d'erreurs du dépôt ; parseur JSON uniquement
    - journaux JSON corrélés par request_id, jamais de contenu de demande ni de donnée de santé
- `config/urls.py` — Routes racine : /health sans jeton, puis le préfixe versionné du service.
- `config/wsgi.py` — Point d'entrée gunicorn : config.wsgi:application.
- `config/asgi.py` — Point d'entrée ASGI (non utilisé en version de base).
- `.env.example` — Liste de toutes les variables avec des valeurs FACTICES (change-me-…). Le vrai .env n'est jamais committé.
- `.gitignore` — Ignore .env, environnements virtuels, caches Python, bases locales.
- `.dockerignore` — Exclut .git, .env, caches, docs lourds de l'image Docker.
- `Dockerfile` — Image python:3.12-slim, utilisateur non-root, installation des dépendances, ENTRYPOINT/CMD gunicorn sur le port 8004, HEALTHCHECK sur /health.
- `.github/workflows/ci.yml` — CI : checkout, Python 3.12, installation, `manage.py check`, `manage.py test`, puis job `docker build`.
- `requirements.txt` — Django, djangorestframework, requests, gunicorn.
- `docs/openapi.yaml` — Contrat OpenAPI 3.0 de M4.
- `orchestrator/__init__.py` — Paquet applicatif.
- `orchestrator/apps.py` — Déclaration ; charge la table de routage.
- `orchestrator/errors.py` — ApiError et table complète des codes (400, 401, 422, 502, 503, 504, 500, 409).
- `orchestrator/middleware.py` — X-Request-ID (propagé aux services) et X-Internal-Token (échec fermé).
- `orchestrator/exception_handler.py` — Toute exception DRF/Django → format d'erreur commun.
- `orchestrator/permissions.py` — Contrôle du jeton interne pour DRF.
- `orchestrator/serializers.py` — Validation de la requête d'orchestration (intent ∈ liste fermée, message, diagnosis_state/answer cohérents, tailles).
- `orchestrator/routing.py` — Table de routage versionnée (intention → service, chemin, délai, idempotent, réessais) ; seule source des chemins ; lecture seule via /v1/routes.
- `orchestrator/clients.py` — Appels HTTP vers M1 et M2 : en-têtes X-Request-ID et jeton de la liaison, délai par liaison, politique de réessai, traduction des erreurs réseau en SERVICE_UNAVAILABLE / SERVICE_TIMEOUT.
- `orchestrator/validators.py` — Contrôle de conformité des réponses M1 et M2 contre leurs contrats (champs requis, énumérations, bornes) → INVALID_SERVICE_RESPONSE.
- `orchestrator/normalizer.py` — Construit la réponse normalisée : service, type (règles ci-dessus), data inchangé, duration_ms.
- `orchestrator/views.py` — OrchestrateView, RoutesView, HealthView : fines.
- `orchestrator/urls.py` — Routes /v1/orchestrate, /v1/routes.
- `simulators/__init__.py` — Paquet des simulateurs (bibliothèque standard, sans dépendance).
- `simulators/m1_sim.py` — Simulateur de M1 : reproduit le contrat (3 résultats déterministes selon le message), vérifie le jeton, sans base de données.
- `simulators/m2_sim.py` — Simulateur de M2 : réponse générale avec source ou fallback ; diagnostic scripté en quelques étapes jusqu'à final ; urgence sur douleur thoracique ; jeton d'état factice mais stable.
- `simulators/run_simulators.py` — Lance les deux simulateurs sur les ports 9001 et 9002 pour développer M4 et M3 seuls.
- `tests/test_routing.py` — Table et routage par intention.
- `tests/test_diagnosis_transport.py` — Transport de l'état sans lecture ni modification, types question/diagnosis.
- `tests/test_errors.py` — Un scénario par code d'erreur.
- `tests/test_conformity.py` — Réponses hors contrat → 502.
- `tests/test_resilience.py` — Délais, panne d'un service, réessais.
- `tests/test_simulators_contract.py` — Les simulateurs respectent les contrats.
- `README.md` — Guide du dépôt.

## 7. Variables d'environnement
| Variable | Défaut | Rôle |
|---|---|---|
| `DJANGO_SECRET_KEY / DJANGO_DEBUG / DJANGO_ALLOWED_HOSTS` | — | Communs (ajouter `m4`) |
| `INTERNAL_TOKEN` | — | Jeton accepté de M3 |
| `LOG_LEVEL` | INFO | Niveau des journaux |
| `M1_BASE_URL / M1_INTERNAL_TOKEN` | http://m1:8001 / — | Adresse de M1 et jeton de la liaison M4→M1 (= INTERNAL_TOKEN de M1) |
| `M2_BASE_URL / M2_INTERNAL_TOKEN` | http://m2:8002 / — | Adresse de M2 et jeton de la liaison M4→M2 (= INTERNAL_TOKEN de M2) |
| `M1_TIMEOUT_S` | 5 | Délai M4→M1 |
| `M2_GENERAL_TIMEOUT_S` | 20 | Délai M4→M2 question générale |
| `M2_DIAGNOSIS_TIMEOUT_S` | 10 | Délai M4→M2 étape de diagnostic |
| `ROUTING_TABLE_VERSION` | 1.0.0 | Version exposée |
| `MAX_MESSAGE_CHARS` | 2000 | Longueur maximale |
| `MAX_STATE_CHARS` | 4096 | Taille maximale du jeton d'état transporté |

Aucun secret dans le dépôt : seul `.env.example` (valeurs factices) est committé.

## 8. Tests à écrire
- [ ] Chaque intention atteint exclusivement son service cible avec le bon chemin ; unknown n'est jamais routée (422 INTENT_NOT_ROUTABLE)
- [ ] Diagnostic multi-étapes : l'état renvoyé par M2 est restitué à l'identique à M3 puis retransmis à l'identique ; type question tant que in_progress, diagnosis à la fin ou urgence
- [ ] diagnosis_state avec une intention autre que symptom_question → 400
- [ ] Un scénario par code d'erreur (400, 401, 422, 502, 503, 504, 500) avec le bon HTTP et le format commun
- [ ] Réponse de service hors contrat → 502, contenu brut non transmis
- [ ] Service lent ou arrêté → 504/503 sans bloquer les autres intentions
- [ ] Aucun réessai sur appointment ; un réessai sur M2 en cas de délai ou d'indisponibilité
- [ ] X-Request-ID identique de M3 jusqu'au service et dans les journaux
- [ ] Valeurs `service` et `type` conformes à la table
- [ ] Les simulateurs M1/M2 respectent exactement les contrats (vérifiés contre les openapi des deux membres)

## 9. Intégration continue
`.github/workflows/ci.yml` : installation, `python manage.py check`, `python manage.py test`, puis `docker build`.

## 10. Définition de « terminé »
- [ ] Les trois routes respectent docs/openapi.yaml
- [ ] M3 peut travailler contre M4 branché sur les simulateurs
- [ ] Tous les codes d'erreur ont un test
- [ ] Ajouter un service ou une intention = une entrée de routage + un contrat (ENF-13)

## 11. Ordre de travail conseillé
- 1. config + core du gabarit + routing.py
- 2. simulateurs M1 et M2 (priorité : ils débloquent tout le monde)
- 3. clients HTTP + validators + normalizer
- 4. views orchestrate / routes / health
- 5. gestion fine des erreurs et délais
- 6. tests, Dockerfile, CI

## 12. Règles de sécurité et de données
- Aucune donnée patient réelle, jamais (données fictives ou synthétiques uniquement).
- Aucun secret committé ; jetons et clés uniquement par variables d'environnement.
- Les journaux contiennent `request_id`, la route, la durée et le code, jamais le texte d'une demande, d'une réponse ou d'un jeton d'état.
- Chaque service garde ses données privées : pas de base partagée entre services.

