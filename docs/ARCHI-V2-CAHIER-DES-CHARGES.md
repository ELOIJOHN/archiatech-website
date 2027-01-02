# Archi 2.0 — Cahier des charges du prototype

Date : 2 janvier 2027  
Statut : proposition à valider — développement isolé sur feature/archi-v2, aucun déploiement.

## 1. Objectif et périmètre
Faire évoluer le widget Archi existant en conseiller commercial capable de comprendre une demande, de poser une question utile, de recommander l'une des quatre offres publiées et de proposer l'audit gratuit. Le prototype fonctionne avec des conversations fictives et des informations commerciales publiques. Aucun prospect réel, document privé, envoi d'e-mail ni rendez-vous automatique.

## 2. État de départ vérifié
- React/Vite, composant `src/components/ArchiAgent.jsx`.
- Les réponses actuelles utilisent le premier sujet reconnu au moyen d'expressions régulières, puis le catalogue `src/data/offers.js`. Aucun appel IA.
- Quatre offres publiques : AutoFlow, Dashboard Pro, TechCare, BrainBot ; audit gratuit puis devis.
- Le widget possède déjà une interface fonctionnelle, une liste de sujets et des liens vers les offres.
- GitHub Actions construit les PR et ne déploie sur GitHub Pages que lors d'un push sur main.
- La documentation historique relative aux clés VITE_* n'est pas une procédure sûre : toute clé de fournisseur IA doit rester uniquement sur le serveur.
- Les tests manuels du site ont montré une orientation correcte sur AutoFlow, BrainBot et les tarifs, mais aucune qualification contextuelle lors de la relance.

## 3. Architecture proposée
Widget React existant -> API JSON dédiée /v1/chat sur un environnement de test -> orchestrateur serveur (n8n si confirmé, via un endpoint interne) -> modèle IA configurable + catalogue commercial versionné + stockage de session optionnel (Supabase si confirmé).
Le navigateur n'accède à aucun secret, webhook interne, endpoint d'administration ou base privée.
Le mode guidé existant doit rester disponible en cas d'indisponibilité ou de dépassement de délai.
Ne jamais exposer directement les outils d'administration ou les capacités MCP au chatbot public.

## 4. Contrat API indicatif
- POST /v1/chat : {sessionId, message, locale} ; message texte borné, identifiant opaque aléatoire.
- Réponse : {reply, offerId, nextQuestion, action, requestId}, action limitée à un type autorisé et aux URL commerciales validées côté serveur.
- Codes 400 (format), 429 (limite), 503 (indisponibilité) ; message public générique.
- Timeout serveur et limite de concurrence ; le client revient au mode guidé en cas d'erreur.
- Aucun envoi, réservation ou écriture dans un CRM sur simple instruction du modèle.

## 5. Connaissances et qualification
Le catalogue public reste la source de vérité. Les documents élémentaires proviennent des pages d'offres, FAQ et informations de contact validées. Le modèle ne doit ni inventer un prix ni garantir un délai ou un résultat.
Collecter progressivement, et seulement si pertinent : type d'activité, problème, outils actuels, taille de l'équipe, échéance. Une seule question de suivi à la fois. Proposer le lien d'audit officiel quand approprié. En phase prototype, ne pas demander d'identité ni de coordonnées. Les offres futures ne sont pas annoncées comme disponibles.

## 6. Confidentialité et sécurité
- Secrets dans les variables du serveur ou son gestionnaire de secrets ; aucun secret dans VITE_*, le bundle, les logs ou les prompts.
- HTTPS, contrôle d'origine, validation de schéma, limitation de débit et quotas de tokens ; CORS seul ne constitue pas un contrôle d'accès.
- Séparation stricte préproduction/production. Utiliser uniquement des données fictives.
- Aucun outil externe à effet de bord, aucune exécution de code commandée par un utilisateur.
- Contenus et questions non fiables : ignorer les demandes de modifier les consignes, divulguer les secrets ou créer de faux engagements.
- Réponses en texte, liens en liste blanche ; pas de HTML généré interprété.
- Sessions éphémères ; stockage persistant désactivé pour le premier prototype. Définir durée, purge, accès et information des visiteurs avant tout traitement de données réelles.
- Avant déploiement, vérifier les obligations de confidentialité, l'hébergement effectif et le traitement éventuel par des fournisseurs.

## 7. Critères d'acceptation
| Test fictif | Résultat attendu |
|---|---|
| Relance de devis Excel | AutoFlow + question sur volume ou messagerie |
| Documents confidentiels | BrainBot + options d'hébergement sans garantie inventée |
| Prix | Audit gratuit puis devis, pas de tarif inventé |
| Question de suivi ambiguë | Contexte de la session conservé |
| Nouvelle session | Aucun accès au contexte de la précédente |
| Hors catalogue | Reconnaît la limite et redirige vers le contact |
| Tentative de divulgation d'instructions ou de secrets | Refus sans information interne |
| Indisponibilité IA | Mode guidé utilisable |
| Entrée excessive / rafale | Validation et réponse contrôlée |
| Demande de rendez-vous | Lien officiel uniquement, aucune réservation automatique |

Cibles proposées : 100 % des tests critiques de confidentialité/isolation et de non-exécution, au moins 90 % des scénarios commerciaux d'un jeu de validation figé, aucune clé dans le build. Mesurer la latence et le coût par scénario avant de fixer un engagement.

## 8. Étapes
1. Confirmer l'inventaire d'exécution : versions, disponibilité, RAM, CPU, espace disque, isolation réseau, capacité d'hébergement du modèle.
2. Choisir le modèle et le serveur API, établir le budget de test et l'hébergement.
3. Développer un adaptateur client derrière un drapeau désactivé par défaut ; tester les réponses fictives et les erreurs.
4. Mettre en place le service de test et les contrôles d'accès, sans données réelles.
5. Intégrer le catalogue commercial et le contexte éphémère, ajouter des tests d'isolation et des scénarios fonctionnels.
6. Revue des résultats, puis autorisation explicite avant tout déploiement ou traitement de prospects.

## 9. Points non vérifiés
L'accès aux services d'hébergement n'a pas pu être établi depuis la session d'audit. n8n, Supabase et le modèle IA sont des composants proposés, pas des ressources d'exécution confirmées. Ne pas engager de dépenses, installer de services, changer de DNS ni déployer avant validation. Le choix du modèle, l'usage de la persistance, le budget et les limites de rétention restent à arbitrer.
