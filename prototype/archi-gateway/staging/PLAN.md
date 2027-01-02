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
