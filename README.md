# Honeywell Galaxy GD48 pour Home Assistant

Intégration personnalisée (HACS) pour les centrales **Galaxy Dimension (GD48)** équipées d'un module Ethernet.
Tout fonctionne **en local**, sans cloud :
- le module envoie ses événements SIA (port TCP 10000) à Home Assistant, qui les acquitte ;
- Home Assistant envoie les ordres (Arrêt, MES) en SIA en clair vers le module (port TCP 10005).

## Entités
**Boutons** : Arrêt (avec acquittement d'une alarme en attente), MES Totale, MES Partielle, MES Forcée.
**Capteurs** :
- Alarme : Arrêt / Totale / Partielle / Intrusion
- Test cyclique : OK / Défaut (Défaut si aucun message de la centrale depuis le délai configuré, 70 min par défaut)
- Dernière intrusion : dernière zone ayant déclenché une intrusion, avec date et heure (conservée au redémarrage)
- Dernier événement : dernier événement reçu (attributs : code SIA, zone, utilisateur, libellé)

Les événements sont aussi publiés sur le bus HA (`galaxy_gd48_event`, `galaxy_gd48_text`) pour vos automatisations.

## Réglages nécessaires dans la centrale (RSS)
- Format SIA niveau 4, TCP, IP primaire = IP de Home Assistant, port 10000, code client = votre compte
- « Adresse IP SIA » (commandes) = IP de Home Assistant
- Toutes les cases « Encryptage » décochées (alarmes, accès à distance, commandes SIA)
- Test cyclique toutes les heures
- Un utilisateur « REMOTE / Distant » avec un code à 6 chiffres

## Installation
1. HACS : ajouter ce dépôt (catégorie Intégration), télécharger, redémarrer Home Assistant.
2. Paramètres > Appareils et services > Ajouter une intégration > Galaxy GD48 (port 10000).
3. Configurer : IP du module Ethernet, **Code distant**, délai du test cyclique.

Le code distant n'est stocké que dans Home Assistant (jamais dans les fichiers ni les journaux).
