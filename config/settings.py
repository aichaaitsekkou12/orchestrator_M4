"""ROLE : Configuration lue **uniquement** dans les variables d'environnement (voir .env.example).
  - DJANGO_SECRET_KEY obligatoire hors DJANGO_DEBUG=1 : le démarrage échoue explicitement s'il manque
  - ALLOWED_HOSTS lu dans DJANGO_ALLOWED_HOSTS (en Docker : le nom du service, ex. m1)
  - EXCEPTION_HANDLER DRF = gestionnaire d'erreurs du dépôt ; parseur JSON uniquement
  - journaux JSON corrélés par request_id, jamais de contenu de demande ni de donnée de santé

SQUELETTE D'ARCHITECTURE : aucune logique ici. À implémenter par le membre responsable.
"""
