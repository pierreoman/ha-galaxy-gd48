# Honeywell Galaxy GD48 pour Home Assistant

Intégration personnalisée (HACS) pour les centrales **Galaxy Dimension (GD48, GD520…)** équipées d'un
module Ethernet. Elle reçoit en local les messages **SIA DC-03** (blocs binaires, comme sur la liaison série)
envoyés par le module, les acquitte, et crée des entités. Aucun cloud Honeywell.

> Version 0.3.0 : **lecture seule** (état, alarmes, zones). Armer/désarmer viendra dans une seconde étape.

## Pourquoi pas l'intégration « SIA » de Home Assistant ?
Le module Galaxy parle le SIA classique par blocs (trame `F#010357`…), pas le SIA-DCS/DC-09 attendu par HA :
HA ne répond jamais, et le module réémet en boucle.

## Entités
- `alarm_control_panel` : état (armé / désarmé / déclenché) déduit des événements
- `binary_sensor` Communication (alerte si aucun message depuis 26 h ; le test cyclique est à 24 h)
- `binary_sensor` Zone N alarme (une par zone, 1001 à 1028 par défaut)
- `sensor` Dernier événement (attributs : code SIA, groupe, utilisateur, heure…)
- événement `galaxy_gd48_event` sur le bus HA, pour vos automatisations

## Installation (HACS)
1. HACS > menu ⋮ > Dépôts personnalisés > URL de ce dépôt, catégorie *Intégration*.
2. Télécharger, redémarrer Home Assistant.
3. Paramètres > Appareils et services > Ajouter > « Honeywell Galaxy GD48 ».
4. Dans RSS (module Ethernet > Transmission) : format SIA, protocole TCP, IP primaire = IP de Home Assistant,
   port = celui choisi (10000 par défaut), même code client. Décochez le chiffrement « Transmiss° Alarmes ».

## Tests
`python3 tests/test_sia_server.py` (protocole seul, sans Home Assistant).

## Crédits
Format des blocs et table des codes d'événements d'après **openGalaxy** (Alexander Bruines, GPLv2).
Licence de ce dépôt : GPLv2.
