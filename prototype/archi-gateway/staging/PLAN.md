# Archi 2.0 — préproduction privée VPS1

## Stade acquis

L'utilisateur a confirmé par capture le succès du workflow n8n réel dans
le laboratoire : import du credential et du workflow inactif, exécution
et validation des réponses tarif et Ollama, accès depuis le bridge
extérieur bloqué, nettoyage des conteneurs temporaires. Commit de
validation : 0bcfd6d260fd74876a3c0801015fd1f049ac3730.

Ce résultat valide le chemin technique testé, pas une sécurité de
production exhaustive, ni le raccordement du n8n existant.

## Phase actuelle : préparation, pas installation

Le script staging_preflight.py est en lecture seule. La unit systemd et
le backend Unix sont proposés, à valider sur VPS1. Vérifier les résultats
avant tout changement permanent. Aucun changement de n8n, du site,
d'Ollama, de Traefik, d'UFW ou d'ESP 360.

## Changements proposés (approbation avant installation)

- Compte système dédié archi-staging sans connexion interactive ni privilèges.
- Code root-owned dans /opt/archi-staging (gateway.py, staging_backend.py,
  relay.js) ; secret root-only dans /etc/archi-staging/gateway-token chargé
  via LoadCredential au démarrage systemd, sans variable publique ou Git.
- Service systemd archi-staging.service, écoute Unix uniquement dans
  /var/lib/archi-staging/socket/gateway.sock ; réutilise le catalogue et les
  règles commerciales testés, ne modifie pas Ollama sur 127.0.0.1:11434.
  Dossier d'état stable pour le montage du relais à travers les redémarrages.
  Aucun stockage de messages, aucun historique de conversation.
- Réseau Docker interne dédié archi-staging-net, séparé du laboratoire
  archi-lab-net. Aucun conteneur de production rattaché à ce stade.
- Relais Node archi-staging-relay utilisant l'image existante de n8n
  épinglée à son ID local (entrypoint Node, pas de n8n exécuté par ce relais).
  UID/GID dédiés, montage Unix et certificats en lecture seule, toutes
  capacités retirées, filesystem read-only, limites CPU/mémoire, aucun port
  hôte publié. HTTPS sur le port interne 18443 et redémarrage unless-stopped.
- Clé de CA distincte, root-only, durée proposée 365 jours ; certificat
  serveur pour DNS archi-staging-relay, validité proposée 30 jours.
  Jeton aléatoire généré localement, pas d'affichage dans Git, arguments,
  logs ou captures. La rotation et la sauvegarde protégée doivent être
  organisées avant toute production. Vérification TLS toujours active.
- Tests avec client temporaire avant toute décision de connecter n8n.
  Aucun webhook public, aucun formulaire réel, aucune donnée prospect.

## Procédure de retour arrière prévue

Arrêter le seul relais archi-staging-relay puis désactiver et arrêter
archi-staging.service. Vérifier les labels et les noms avant de supprimer
le conteneur et le réseau dédié devenu vide. Ne pas supprimer les secrets,
le compte système ou les fichiers de configuration automatiquement :
sauvegarde/effacement explicite après décision. Ne pas toucher à
archi-lab-net, à l'instance n8n existante, aux autres réseaux ou volumes.
Une procédure exécutable avec vérifications d'identité sera préparée
après validation du préflight et accord sur l'installation.

## Restant à valider

Compatibilité et durabilité systemd/Docker, comportement après redémarrage,
acquisition et rotation de la CA et du jeton, surveillance et alertes,
filtrage réseau réel, reprise après panne, limites de débit et concurrence,
qualification multi-tour/session, confidentialité et durée de conservation,
raccordement de n8n et du site uniquement après approbation. Le contrôle
systemd IPAddressDeny/Allow dépend du support du noyau ; le code fixe
également son endpoint Ollama en loopback. Aucun audit de sécurité complet.

## Installation du backend seul (étape distincte)

Après préflight 18/18 confirmé par l'utilisateur, l'installation du
backend seul est autorisée explicitement. `staging_install.py --apply`
relance le préflight, crée exclusivement le compte, les chemins de code et
configuration, le jeton root-only et la unit dédiée, vérifie la unit,
recharge les définitions systemd et active uniquement archi-staging.service.
Il vérifie le socket privé, les permissions et trois appels HTTP via Unix
(401 sans jeton, tarif et classification Ollama). Le contrôle n8n est en
lecture seule. En cas d'échec après écritures, il tente de désactiver et
arrêter le seul service créé et conserve les fichiers pour diagnostic.
Ce script ne crée aucun réseau ni relais Docker et ne publie aucun port.

L'installation n'est pas idempotente : une ressource existante fait échouer
le préflight pour éviter d'écraser une installation ou un secret. Ne pas
relancer aveuglément après échec. La commande de retour arrière immédiat
après installation réussie est `systemctl disable --now archi-staging.service`.
La suppression du compte, des fichiers et des secrets nécessite une
décision séparée. 11 tests de staging simulés et les 27 tests précédents
passent ; la unit, les cgroups et le socket réel n'ont pas encore été testés
sur VPS1.

## Installation du relais permanent (étape distincte)

La capture VPS1 du 2 janvier 2027 confirme le backend permanent
archi-staging.service actif et activé au démarrage, socket privé et jeton
root-only, refus 401, tarif HTTP 200, Ollama HTTP 200 en 5,84 s, et n8n
de production toujours actif. L'utilisateur a ensuite approuvé
l'installation du relais seul.

`staging_relay_install.py --apply` vérifie le backend, les permissions,
les noms libres, le LAB vide et n8n actif. Il crée une CA locale 365 jours
privée dans /etc/archi-staging/tls, un certificat serveur 30 jours pour
archi-staging-relay et le réseau interne archi-staging-net. Le relais Node
est isolé, sans publication de port, sans accès à la clé CA ni au jeton,
montages read-only, UID dédié et politique unless-stopped. Le script
réutilise l'image de n8n locale épinglée à son ID ; aucun workflow ou
conteneur de production n'est modifié.

Les clients temporaires vérifient CA invalide, nom invalide, 401, tarif,
Ollama et refus depuis le bridge extérieur. Ils sont nettoyés ; le relais
reste actif uniquement si les tests réussissent. En cas d'échec, seuls le
relais et le réseau étiquetés pour cette invocation sont retirés si
possible ; backend, fichiers et clés sont conservés pour diagnostic.
Ce script n'est pas idempotent : ne pas écraser ou recréer les certificats
après échec. La commande de retour arrière immédiat après installation
réussie est `docker stop archi-staging-relay`. Le backend reste indépendant.
Il faut ensuite prévoir une rotation avant l'expiration du certificat
(30 jours), vérifier la reprise après redémarrage, la supervision et
valider un chemin client n8n séparément. 14 tests de staging (dont une
validation OpenSSL réelle en développement) et 27 tests précédents
passent. Les assertions Docker et l'isolation réelle permanente restent
à vérifier sur VPS1.

## Redémarrage contrôlé

Capture VPS1 : installation relais staging validée, CA 365 j et certificat
30 j, aucun port hôte, redémarrage automatique configuré, refus du mauvais
certificat et hostname, HTTP 401 sans jeton, HTTP 200 tarif et Ollama,
accès depuis le bridge extérieur bloqué, backend et n8n existant actifs.
Aucun n8n n'est attaché au réseau de staging.

`staging_restart_test.py --restart-approved` vérifie les identités et
labels du relais/réseau, le backend actif et la présence de n8n de
production. Il redémarre uniquement archi-staging.service puis
archi-staging-relay, vérifie le nouveau PID, le nouveau StartedAt,
le socket et l'absence de port hôte, puis relance les tests HTTPS et
d'isolation avec les certificats existants. L'identité et StartedAt
du n8n existant sont comparés avant/après. Aucun autre service n'est
redémarré par ce script. Ce test n'est pas un redémarrage complet du VPS
ni un audit de panne exhaustive. Trois tests unitaires supplémentaires
vérifient les garde-fous d'identité ; la reprise réelle reste à confirmer.

## Raccordement n8n à la préproduction permanente

Capture VPS1 : redémarrage contrôlé validé. Nouveau PID du backend,
nouveau StartedAt du relais, socket privé, tests TLS et HTTP réussis,
isolation depuis le bridge extérieur testée et n8n de production non
redémarré. Aucun conteneur de production rattaché.

`staging_n8n_test.py --test` utilise le relais et le certificat permanents
sans les redémarrer. Il vérifie l'identité des deux services, le certificat
(non expirant dans les sept prochains jours), le jeton et au moins 4 Gio
de RAM disponible. Il adapte uniquement l'URL fixe du workflow LAB vers
https://archi-staging-relay:18443/v1/chat et conserve le déclencheur manuel,
l'authentification, la validation TLS et le workflow inactif. Il exécute
le véritable CLI n8n dans un conteneur temporaire (image locale épinglée,
SQLite neuf en tmpfs, 1 Gio/1 CPU, SSRF activé avec exception du seul
relais). Aucun port public, aucun volume ou identifiant de l'instance
de production, aucun webhook actif et uniquement des données fictives.
Les fichiers contenant le credential sont générés en local et supprimés
après le test ; le token n'est pas imprimé. Le script compare également
les identifiants et StartedAt des conteneurs persistants avant/après.
Les tests de développement sont 47 Python et 9 JavaScript ; l'exécution
contre l'infrastructure permanente reste à confirmer sur VPS1.
