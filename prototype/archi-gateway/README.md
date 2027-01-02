# Passerelle Archi 2.0 — prototype local

**Non installée, non exposée, non intégrée à n8n.** Développement sur une branche
dédiée. Python standard (3.10+ recommandé), sans dépendance de paquet externe.

## Observations de pré-audit (2 janvier 2027)

- Ollama et n8n sont présents sur VPS1. Ollama écoute en loopback.
- Qwen 2.5 1.5B a répondu deux fois (10,71 s puis 4,42 s, prompts différents).
  Le second test recommande AutoFlow et l'audit gratuit, mais sa question est
  encore générique. Ce n'est pas une validation globale du modèle.
- La tentative de connexion directe depuis n8n vers le service hôte a expiré.
  On garde Ollama sur loopback ; aucune ouverture de port n'est proposée ici.

## Fonctionnalités

- POST /v1/chat, Authorization: Bearer (secret serveur), JSON strict
  {"message":"question fictive"} ; réponse JSON {reply, requestId}.
- Le client ne choisit ni modèle, ni URL, ni prompt système, ni options.
- Modèle imposé Qwen 2.5 1.5B ; catalogue minimal et public, aucune écriture,
  aucun outil externe, aucun stockage de session.
- 6 requêtes de génération/minute globalement ; serveur séquentiel ; taille
  de requête limitée, délai upstream, nombre de tokens et threads bornés.
- Erreurs génériques, absence de logs de contenu et de données persistées.
- Écoute **127.0.0.1:18081**, accès Ollama **127.0.0.1:11434**, sans redirection
  ni proxy externe. La clé n'est pas incluse dans le code ou le navigateur.

## Tests sans Ollama
Depuis ce dossier : `python3 -m unittest -v`.
Les tests simulent le modèle et une partie du traitement HTTP. Ils ne constituent
pas un audit de sécurité ni un test en conditions réelles. Le test socket local
a été bloqué dans l'environnement de développement ; il reste à faire sur un
environnement autorisé.

## Démonstration locale (après approbation)
Prévoir un compte non privilégié et un secret aléatoire via l'environnement
(pas dans Git), uniquement pour des données fictives. Démarrer
`python3 gateway.py` dans une session de test; appeler localement POST
/v1/chat avec le jeton et un message fictif. Arrêter ensuite le processus.
Ne pas transmettre le secret ou le mettre dans le code frontend.

## Suite avant toute exposition réseau
- Effectuer la validation HTTP réelle et tester Ollama à travers la passerelle.
- Définir un accès réseau dédié de n8n vers le service, isolé et authentifié,
  sans changer l'écoute d'Ollama ; vérifier filtrage réseau, TLS pour toute
  communication hors loopback, contrôle d'origine et droits de n8n.
- Ne pas exposer directement le serveur HTTP Python, qui est volontairement
  minimal et prévu pour le labo. Le remplacer ou le placer derrière un serveur
  adapté après revue (débit, concurrence, délais globaux, contrôle d'accès).
- Tester un jeu diversifié de questions et d'injections. Le prompt seul ne
  garantit pas le respect des consignes ni la sécurité d'une réponse. Afficher
  en texte, jamais comme HTML, valider la sortie et les liens côté serveur.
- Le contrat multi-tour avec sessionId, offre et action n'est pas implémenté.
  Aucun traitement de données réelles tant que confidentialité et stockage ne
  sont pas validés. La synchronisation du catalogue doit également être prévue.

Ne pas publier, déployer ou modifier les services existants sans validation.
