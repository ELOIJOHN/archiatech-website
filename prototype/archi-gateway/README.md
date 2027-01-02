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

## Laboratoire réseau HTTPS (VPS1, lancement ponctuel)

Observations utilisateur : le prototype hybride a réussi 27 tests simulés et
6 tests HTTP réels sur VPS1. Le réseau Docker `archi-lab-net` a été créé
avec `--internal` et inspecté vide (172.24.0.0/16, passerelle 172.24.0.1).

Le script `network_lab.py` est une démonstration isolée, **pas un service de
production**. Il exige un réseau de laboratoire interne vide et réutilise
l'image locale exacte de n8n sans démarrer n8n (entrypoint Node uniquement).
Aucun téléchargement d'image, branchement de conteneur existant, changement
manuel du pare-feu, port hôte publié ou modification de l'écoute Ollama.
Trois conteneurs éphémères à privilèges réduits sont utilisés : relais TLS
dans le réseau privé, client HTTPS dans ce même réseau, puis client de test
sans jeton sur le bridge Docker par défaut.

Le backend Python non privilégié écoute sur un socket Unix temporaire, monté
en lecture seule dans le relais TLS (Node). Ollama demeure sur 127.0.0.1:11434.
Le client vérifie une CA éphémère et le nom du certificat, puis utilise un
jeton aléatoire sur HTTPS. Les secrets ne sont ni imprimés, ni transmis en
arguments de commande ou via des variables Docker. Le client extérieur ne
reçoit ni jeton ni socket. Aucun code ne désactive la vérification TLS.

Depuis un dossier contenant gateway.py, network_lab.py, network_relay.js et
network_client.js, exécuter `python3 network_lab.py` depuis le terminal root
VPS1 (Docker, Python 3.10+ et OpenSSL existants). Le script vérifie
l'absence de port publié, les deux erreurs TLS attendues, le refus HTTP 401,
le tarif, une classification Ollama et l'accès depuis le bridge extérieur.
En fin d'exécution normale, il supprime les conteneurs portant son identifiant
de test, arrête le backend et efface les fichiers de test. En cas d'arrêt
brutal, vérifier `docker ps -a --filter label=archiatech.lab` avant tout
nettoyage. Le réseau archi-lab-net reste en place.

Vérifications de développement : syntaxe Python/Node, 27 tests existants,
validation du certificat OpenSSL et rejet d'un nom incorrect. Le test
Docker complet reste à effectuer sur VPS1 ; aucun résultat d'isolation
effective n'est revendiqué avant ce test. Un refus depuis un seul bridge
n'est pas un audit réseau complet. Il faut encore décider de l'identité
durable du service, de la distribution/rotation de la CA et du jeton, de
la persistance des configurations et du raccordement de n8n.

## Fonctionnement réel de n8n en laboratoire

Le premier test réseau HTTPS sur VPS1 a réussi les sept contrôles : pas de
port hôte publié, CA non approuvée refusée, mauvais nom refusé, HTTP 401 sans
jeton, HTTP 200 pour le tarif et Ollama, accès depuis le bridge extérieur
testé bloqué. Les conteneurs temporaires ont été supprimés par le script.

Le mode `python3 network_lab.py --n8n` reprend ce laboratoire et ajoute
un conteneur CLI n8n jetable à partir de l'image déjà présente de n8n.
Il exige au moins 4 Gio de mémoire disponible à l'instant de lancement,
limite le conteneur à 1 Gio et un CPU, utilise SQLite dans un tmpfs neuf,
sans volumes ou identifiants de n8n de production et sans port publié.
Le workflow `n8n_workflow.json` reste inactif : déclencheur manuel puis
deux nodes HTTP Request. Le secret d'authentification est créé uniquement au
moment du test et importé comme credential dans cette base temporaire.
Le CA éphémère est configuré via NODE_EXTRA_CA_CERTS ; SSRF est activé avec
une autorisation pour le nom du relais seul. Aucune option TLS de
contournement n'est utilisée. Les sorties brutes du CLI ne sont pas
affichées (elles peuvent contenir des informations d'authentification).
Seuls les résultats commerciaux et techniques vérifiés sont affichés.
Les conteneurs, la base et la CA du test sont supprimés ensuite.

Télécharger aussi n8n_workflow.json et n8n_lab_runner.cjs dans le même
dossier que les scripts du laboratoire précédent. Tests de développement :
`node --test n8n_lab_runner.test.cjs` (six tests simulés de parsing,
régression commerciale et configuration statique) et
`python3 -m unittest -q` (27 tests). La compatibilité avec le CLI exact
de n8n 2.50.19, le trust store et l'exécution effective du workflow doivent
être confirmés sur VPS1. Ce laboratoire ne modifie pas les workflows
existants et n'est pas un déploiement de production.

### Correction de la lecture du résultat CLI

Premier essai n8n sur VPS1 : import du credential OK, import du workflow
OK, commande d'exécution avec statut 0, mais le validateur n'a pas trouvé
le JSON d'exécution (EXECUTION_JSON_NOT_FOUND). L'exécution fonctionnelle
n'est donc pas encore confirmée. Le niveau de journalisation error pouvait
masquer la sortie ; le laboratoire utilise maintenant info/console,
toujours capturés sans affichage des sorties brutes. Le validateur examine
les deux flux et reconnaît les enveloppes JSON de journalisation et les
préfixes. En cas d'échec, il n'affiche qu'une longueur et la présence du
marqueur runData. Les 9 tests JavaScript simulés passent ; aucun changement
de configuration de n8n de production.

## Préproduction (préparation uniquement)

L'essai corrigé n8n sur VPS1 a réussi : authentification, exécution réelle
du workflow et validation des sorties tarif/Ollama, isolation testée depuis
le bridge extérieur, arrêt et nettoyage des services de test confirmés.

Le dossier staging/ contient une proposition de service persistant privé,
un backend Unix, un préflight de contrôle des collisions en lecture seule
et le plan de déploiement/retour arrière. Six tests simulés supplémentaires
vérifient les permissions et refus de chemins non sûrs du socket. Ces
fichiers n'ont pas été déployés et la unit systemd reste à valider sur VPS1.
Consulter staging/PLAN.md avant toute installation permanente.

## Mémoire conversationnelle — prototype (non déployé)

- Requête historique `{"message":"..."}` : format et réponse inchangés, sans session.
- Opt-in API : `{"message":"...","sessionId":null}` crée une session après
  une réponse réussie. Réutiliser le `sessionId` retourné dans les requêtes
  suivantes au même backend. Un identifiant inconnu ou expiré renvoie 410
  (`session_expired`) ; le client peut alors proposer de recommencer.
- Premier scénario validé en tests simulés : AutoFlow → Excel et/ou Outlook
  → volume mensuel → proposition d'audit. Les autres offres gardent leurs
  réponses existantes ; les suivis spécialisés restent à développer.
- Mémoire uniquement dans le processus : identifiant aléatoire de 192 bits,
  code offre, étape, code outil parmi trois possibilités et heure monotone.
  Ni transcription, ni volume exact, ni données personnelles volontairement
  conservés dans la session. Les messages ordinaires sont toujours transmis
  au classificateur Ollama local quand les règles ne suffisent pas.
- Expiration logique après 15 minutes sans réponse réussie, purge des entrées
  expirées à la prochaine requête valide, perte intégrale au redémarrage,
  plafond 100 sessions (429 si plein), limite globale 6 requêtes/minute
  inchangée. Aucun identifiant de session ne doit être journalisé.
- Les règles de prix et confidentialité restent prioritaires. Un identifiant
  est une capacité secrète à protéger ; avant raccordement web, lier les
  sessions côté serveur au visiteur, éviter leur stockage dans les historiques
  d'exécution n8n, examiner rétention/logs et tester sous charge. Aucun
  changement du workflow n8n ni du site dans ce prototype.
- Contrôles : `python3 -m unittest -q` ; test réel facultatif sur VPS1
  `python3 session_smoke_test.py` (écoute locale sur port éphémère, données
  fictives, aucune modification du service staging).
