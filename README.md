# Medical Backend Orchestrator — M4

**M4 — Service d'orchestration backend**

M4 est un service backend développé avec Django et Django REST Framework. Il reçoit de M3 une intention déjà déterminée, sélectionne le service destinataire (M1 ou M2), transmet la requête, contrôle la réponse et retourne un résultat normalisé.

## 1. Présentation

- **Rôle :** orchestration et routage des requêtes.
- **Framework :** Django 5.2 et Django REST Framework.
- **Communication :** HTTP synchrone avec `requests`.
- **Port :** 8004.
- **Services appelés :** M1 et M2.
- **Version de la table de routage :** 1.0.0 par défaut.

M4 ne réalise pas de détection d'intention et ne contient aucune logique métier médicale.

## 2. Architecture et routage

M4 est appelé par M3 au moyen d'un jeton interne `X-Internal-Token`.

| Intention | Service cible | Endpoint |
|---|---|---|
| `appointment` | M1 | `POST /v1/appointments/requests` |
| `symptom_question` | M2 | `POST /v1/diagnosis/steps` |
| `general_question` | M2 | `POST /v1/questions/general` |

Les intentions non configurées ne sont pas routées et produisent l'erreur `422 INTENT_NOT_ROUTABLE`.

Le routage est centralisé dans `orchestrator/routing.py`. Des intentions supplémentaires peuvent être configurées au moyen de `ROUTING_TABLE_JSON`, selon les règles de routage dynamique implémentées.

## 3. Responsabilités de M4

- Valider les requêtes reçues de M3.
- Sélectionner le service et l'endpoint selon la table de routage.
- Transmettre le `X-Request-ID` et le jeton propre à chaque liaison.
- Appliquer un délai d'attente adapté à chaque service.
- Gérer les erreurs réseau et les réponses invalides.
- Normaliser les réponses dans un format commun.
- Transporter `diagnosis_state` sans interpréter ni modifier son contenu.
- Fournir un endpoint de santé et un endpoint de consultation des routes.
- Journaliser les informations techniques sans exposer le contenu des demandes ou des réponses.

## 4. Interfaces HTTP

| Méthode | Endpoint | Accès | Description |
|---|---|---|---|
| GET | `/health` | Public | État de M1 et M2 |
| POST | `/v1/orchestrate` | Jeton interne | Orchestration d'une requête |
| GET | `/v1/routes` | Jeton interne | Consultation de la table de routage |

### Authentification

Les appels de M3 vers M4 utilisent l'en-tête :

`X-Internal-Token: <INTERNAL_TOKEN>`

Les appels sortants utilisent un jeton distinct pour chaque service :

- `M1_INTERNAL_TOKEN` pour M1.
- `M2_INTERNAL_TOKEN` pour M2.

### Identifiant de requête

L'en-tête `X-Request-ID` est prioritaire sur le `request_id` présent dans le corps de la requête. Il est propagé au service appelé et retourné dans la réponse.

### Exemple de requête

```json
{
  "request_id": "req-001",
  "intent": "general_question",
  "message": "Comment fonctionne le suivi médical ?"
}
```

### Exemple de réponse normalisée

```json
{
  "status": "success",
  "request_id": "req-001",
  "intent": "general_question",
  "service": "medical-knowledge-service",
  "type": "answer",
  "data": {
    "answer": "Réponse du service M2"
  },
  "duration_ms": 125
}
```

Les valeurs de `data` dépendent du contrat et de la réponse du service cible.

## 5. Gestion du diagnostic multi-étapes

Pour l'intention `symptom_question` :

- Au premier appel, le champ `message` est transmis à M2 sous le nom `symptom`.
- Lors d'une étape suivante, `diagnosis_state` et `answer` sont transmis à M2.
- L'état de diagnostic est traité comme une donnée opaque : M4 ne l'interprète pas et ne le conserve pas.

Le champ `type` de la réponse normalisée dépend de l'état renvoyé par M2 :

| État | Type retourné |
|---|---|
| `in_progress` | `question` |
| `final` | `diagnosis` |
| `emergency` | `diagnosis` |

## 6. Gestion des erreurs et résilience

M4 traduit les erreurs des services et les problèmes de communication en réponses normalisées.

| Code HTTP | Code d'erreur | Signification |
|---|---|---|
| 400 | `INVALID_REQUEST` | Requête invalide |
| 401 | `UNAUTHORIZED` | Authentification refusée |
| 409 | `BUSINESS_ERROR` | Erreur métier |
| 422 | `INTENT_NOT_ROUTABLE` | Intention non routable |
| 502 | `INVALID_SERVICE_RESPONSE` | Réponse du service non conforme |
| 503 | `SERVICE_UNAVAILABLE` | Service indisponible |
| 504 | `SERVICE_TIMEOUT` | Délai d'attente dépassé |
| 500 | `INTERNAL_ERROR` | Erreur interne |

Les délais par défaut sont :

| Liaison | Délai |
|---|---:|
| M4 → M1 | 5 secondes |
| M4 → M2 (question générale) | 20 secondes |
| M4 → M2 (diagnostic) | 10 secondes |

La politique de nouvelle tentative dépend de la route : aucune nouvelle tentative pour les rendez-vous et une politique de nouvelle tentative pour les routes M2 conformément à leur configuration.

### Endpoint `/health`

L'endpoint retourne l'état des services :

- `ok` lorsque les services sont disponibles.
- `degraded` lorsqu'au moins un service est indisponible.

Une panne d'un service ne transforme pas cet endpoint en erreur HTTP 503 : l'état est communiqué dans la réponse HTTP 200.

## 7. Structure du projet

```text
medical_backend_orchestrator_M4/
├── .github/
│   └── workflows/
│       └── ci.yml
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── docs/
│   └── openapi.yaml
├── orchestrator/
│   ├── clients.py
│   ├── errors.py
│   ├── exception_handler.py
│   ├── middleware.py
│   ├── normalizer.py
│   ├── permissions.py
│   ├── routing.py
│   ├── serializers.py
│   ├── urls.py
│   └── views.py
├── simulators/
│   ├── m1_sim.py
│   ├── m2_sim.py
│   └── run_simulators.py