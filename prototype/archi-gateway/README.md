# Passerelle Archi 2.0 — prototype local

**Prototype testé ponctuellement sur VPS1, non installé comme service, non exposé, non intégré à n8n.** Développement sur une branche
dédiée. Python standard (3.10+ recommandé), sans dépendance de paquet externe.

## Observations de pré-audit (2 janvier 2027)

- Ollama et n8n sont présents sur VPS1. Ollama écoute en loopback.
- Qwen 2.5 1.5B a répondu deux fois (10,71 s puis 4,42 s, prompts différents).
  Le second test recommande AutoFlow et l'audit gratuit, mais sa question est
  encore générique. Ce n'est pas une validation globale du modèle.
- La tentative de connexion directe depuis n8n vers le service hôte a expiré.
  On garde Ollama sur loopback ; aucune ouverture de port n'est proposée ici.

## Validation du premier prototype sur VPS1

- 19 tests simulés réussis sur VPS1. Premier test HTTP réel : 200 en 6,21 s,
  réponse AutoFlow correcte mais trop courte.
- Trois essais commerciaux (5,30 s, 5,55 s, 5,33 s) : orientation AutoFlow et
  BrainBot correcte mais incomplète ; erreur critique sur le tarif
  (le modèle a déclaré AutoFlow gratuit).
- Décision : remplacer la génération de texte libre par une classification
  fermée et des réponses commerciales fixes côté serveur. Les demandes de
  prix et de confidentialité reconnues localement passent avant le modèle.

## Fonctionnalités

- POST /v1/chat, Authorization: Bearer (secret serveur), JSON strict
  {"message":"question fictive"} ; réponse JSON {reply, requestId}.
- Le client ne choisit ni modèle, ni URL, ni prompt système, ni options.
- Modèle imposé Qwen 2.5 1.5B ; catalogue minimal et public, aucune écriture,
  aucun outil externe, aucun stockage de session. Le modèle sélectionne un
  code parmi sept ; sa sortie textuelle brute n'est jamais retournée. Le
  serveur sélectionne une réponse prédéfinie, ou pose une question neutre si
  le code est inconnu. Les demandes de prix reconnues ne sollicitent pas
  Ollama : seul l'audit est gratuit, les prestations sont sur devis.
  Cette approche ne garantit pas une bonne classification du besoin.
- 6 requêtes acceptées/minute globalement ; serveur séquentiel ; taille
  de requête limitée, délai upstream, nombre de tokens et threads bornés.
- Erreurs génériques, absence de logs de contenu et de données persistées.
- Écoute **127.0.0.1:18081**, accès Ollama **127.0.0.1:11434**, sans redirection
  ni proxy externe. La clé n'est pas incluse dans le code ou le navigateur.

## Tests sans Ollama
Depuis ce dossier : `python3 -m unittest -v`.
Les 27 tests simulent le modèle et une partie du traitement HTTP, y compris
les régressions de tarif, la confidentialité et les sorties non autorisées.
Ils ne constituent pas un audit de sécurité ni une validation réelle de la
nouvelle version. Le premier prototype a été testé via HTTP sur VPS1 ; la
nouvelle version doit être retestée via `python3 smoke_test.py` sur VPS1
(compte non privilégié, Ollama en loopback, port 18081 libre). Ce script
démarre puis arrête le serveur de test, utilise un jeton éphémère, vérifie
l'authentification et utilise des questions fictives exclusivement.

## Démonstration locale (après approbation)
Prévoir un compte non privilégié et un secret aléatoire via l'environnement
(pas dans Git), uniquement pour des données fictives. Démarrer
`python3 gateway.py` dans une session de test; appeler localement POST
/v1/chat avec le jeton et un message fictif. Arrêter ensuite le processus.
Ne pas transmettre le secret ou le mettre dans le code frontend.

## Suite avant toute exposition réseau
- Refaire la validation HTTP réelle et tester la classification Ollama avec la nouvelle version.
- Définir un accès réseau dédié de n8n vers le service, isolé et authentifié,
  sans changer l'écoute d'Ollama ; vérifier filtrage réseau, TLS pour toute
  communication hors loopback, contrôle d'origine et droits de n8n.
- Ne pas exposer directement le serveur HTTP Python, qui est volontairement
  minimal et prévu pour le labo. Le remplacer ou le placer derrière un serveur
  adapté après revue (débit, concurrence, délais globaux, contrôle d'accès).
- Tester un jeu diversifié de questions et d'injections. Le prompt seul ne
  garantit pas le respect des consignes ; un code autorisé peut être mal choisi. Afficher
  en texte, jamais comme HTML, valider la sortie et les liens côté serveur.
- Le contrat multi-tour avec sessionId, offre et action n'est pas implémenté.
  Aucun traitement de données réelles tant que confidentialité et stockage ne
  sont pas validés. La synchronisation du catalogue doit également être prévue.

Ne pas publier, déployer ou modifier les services existants sans validation.
