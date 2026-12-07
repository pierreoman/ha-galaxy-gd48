# Honeywell Galaxy GD48 pour Home Assistant

Intégration personnalisée (HACS) pour les centrales **Galaxy Dimension GD48** équipées d'un module Ethernet.
Tout fonctionne **en local**, sans cloud :
- le module envoie ses événements SIA (port TCP 10000) à Home Assistant, qui les acquitte ;
- Home Assistant envoie les ordres (Arrêt, MES) en SIA en clair vers le module (port TCP 10005).

## Entités
**Boutons** : Arrêt (avec acquittement d'une alarme en attente), MES Totale, MES Partielle, MES Forcée.

**Capteurs**
- **Alarme** : Arrêt / Totale / Partielle / Intrusion (l'icône change selon l'état)
- **Test cyclique** : OK / Défaut (Défaut si aucun message de la centrale depuis le délai configuré, 70 min par défaut)
- **Dernière intrusion** : dernière zone ayant déclenché une intrusion, avec date et heure (conservée au redémarrage)
- **Dernier événement** : dernier événement reçu (attributs : code SIA, zone, utilisateur, libellé)

**Clavier** (optionnel, désactivable) : entité de centrale d'alarme avec « Armer » = MES Forcée et « Désarmer » protégé par un code.

Les événements sont aussi publiés sur le bus HA (`galaxy_gd48_event`, `galaxy_gd48_text`) pour vos automatisations.

## Réglages nécessaires dans la centrale (logiciel RSS)
- **Module Ethernet > Transmission** : format SIA, niveau 4, transmission simple, protocole TCP, adresse IP primaire = IP de Home Assistant, port 10000, **Code Client** de votre choix
- **Module Ethernet > Options générales > Commandes SIA** : « Adresse IP SIA » = IP de Home Assistant
- **Encryptage** : toutes les cases décochées (Transmiss° Alarmes, Accès à distance, Alarm Monitoring, Commandes SIA)
- Test cyclique toutes les heures
- **Utilisateurs système > Distant** : un code à 6 chiffres
- Envoyer la configuration à la centrale après chaque modification

## Installation
1. HACS : ajouter ce dépôt (catégorie Intégration), télécharger, redémarrer Home Assistant.
2. Paramètres > Appareils et services > Ajouter une intégration > Galaxy GD48 (port 10000).
3. Configurer (roue dentée) :
   - **Code Client (dans Module Ethernet/Transmission)** : le même que dans RSS ; vide = accepter tous les codes
   - **Adresse IP du module Ethernet Galaxy**
   - **Code Distant (Utilisateurs système)** : le même que l'utilisateur Distant dans RSS
   - **Code du clavier HA** : facultatif, pour l'entité Clavier
   - **Test cyclique** : délai maximum sans message avant « Défaut »

Les codes ne sont stockés que dans Home Assistant (jamais dans les fichiers ni les journaux).

## Dépannage
- « code distant refusé par la centrale » : le Code Distant de HA est différent de celui de l'utilisateur Distant dans la centrale, ou la configuration n'a pas été envoyée à la centrale, ou une case « Encryptage » est cochée.
- Aucun événement : vérifier l'IP primaire et le port 10000 dans RSS, et que le Code Client correspond à celui de HA (ou le laisser vide).
- Pour voir les échanges : `logger: logs: custom_components.galaxy_gd48: debug` (le code distant n'apparaît jamais).
