<p align="center">
  <img src="../../custom_components/window_airing/brand/icon.png" alt="Window Airing" width="128">
</p>

# Window Airing
> <a href="https://elwinmage.github.io/elwintech/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Fait partie d'[**ElwinTech**](https://elwinmage.github.io/elwintech/) — toute la maison dans Home Assistant, avec sa vue 3D animée : bâtiment, eau, aquarium, entretien et infrastructure.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-window-airing.svg?style=flat-square&include_prereleases)](https://github.com/Elwinmage/ha-window-airing/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-window-airing.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing/commits/main)
[![Tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/tests.yml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/tests.yml)
[![Validate](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/validate.yml?branch=main&style=flat-square&label=hassfest%20%2B%20HACS)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/validate.yml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Langues disponibles :**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](../es/README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](../de/README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](../pl/README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](../pt/README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](../it/README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](../nl/README.nl.md)

Intégration Home Assistant qui surveille une **pièce** et vous dit quand il
n'est plus utile de garder une fenêtre ouverte — avec, en option, la coupure de
la climatisation, une alerte pluie et un mode hiver piloté par une durée
maximale d'ouverture. Tout est découvert à partir de la pièce ; vous ne
choisissez que la zone et la source commune de température extérieure (un
capteur, ou une entité `weather` comme Met.no quand il n'y a pas de sonde
extérieure).

## Architecture

L'intégration fait le **mécanisme**, un blueprint fourni fait la **politique
de notification** :

- **Intégration** (`custom_components/window_airing/`)
  - Découvre, pour chaque zone configurée : les contacts de fenêtre (par
    `device_class`), les capteurs de température (moyennés, avec repli sur le
    `current_temperature` du climatiseur) et les entités `climate`.
  - Calcule l'écart intérieur/extérieur et une **tendance** de la température
    intérieure (remplace l'entité Dérivée créée à la main).
  - Garde son propre **état persistant** (alerte envoyée, climatisation
    mémorisée) — aucun `input_boolean` à créer.
  - **Agit** sur la climatisation (coupure après une ouverture assez longue,
    remise en état à la fermeture).
  - **Signale** par des événements `window_airing_alert` (`type: airing | rain | season`),
    dédoublonnés sur le front.
  - Expose des entités : capteur d'écart, capteur de moyenne intérieure, et
    capteurs binaires *aération plus utile*, *ouvert sous la pluie*,
    *température en hausse*. Les deux capteurs d'alerte disent **quelles
    fenêtres** sont concernées (voir *Quelle fenêtre ?*).
  - Liste les entités dont dépend chaque pièce (voir *Entités surveillées*
    plus bas).
- **Blueprint de notification** (fourni, apparaît sous « Window Airing »)
  - Écoute les événements et les envoie à votre service `notify.*`, avec des
    heures de silence en option. Une seule instance pour toute la maison.

Cette séparation garde la politique de l'utilisateur (qui prévenir, comment,
quand) hors de l'intégration.

## Installation

1. HACS → dépôt personnalisé → ce dépôt, type *Intégration*. Installer,
   redémarrer. Ce bouton ouvre directement le dépôt : [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Elwinmage&repository=ha-window-airing&category=integration)
2. Paramètres → Appareils et services → **Ajouter une intégration** →
   *Window Airing*. Choisir une pièce et le capteur extérieur. Recommencer pour
   chaque pièce.
3. Régler chaque pièce dans **Configurer** (options) : seuil, délai
   d'ouverture, tendance, climatisation, pluie, et remplacements (*Override*).
4. En option : **Ajouter une intégration** → *Window Airing* →
   *La maison (mode hiver)* pour obtenir le mode hiver (voir *Mode hiver* plus bas).
5. Paramètres → Automatisations → **Créer à partir d'un Blueprint** →
   *Surveillance fenêtre — Notifications*. Indiquer votre service de
   notification (et les heures de silence).

## Mode hiver

L'entrée optionnelle **maison** est unique et commune à toutes les pièces. Elle
ajoute un interrupteur `Mode hiver`. Sans elle, les pièces gardent le
comportement décrit plus haut.

| | Été | Hiver |
|---|---|---|
| Alerte de fermeture | Écart de température et tendance, après le délai de notification | Durée d'ouverture seule, par fenêtre |
| Délai | `Délai avant notification` de la pièce | `Durée d'ouverture maximale en hiver` de la maison (10 min) |
| Rappels | Aucun | Toutes les 10 min, 3 au plus, puis silence jusqu'à la fermeture de la fenêtre |
| Climatiseurs coupés | Tous ceux qui tournent | Ceux qui savent refroidir (`cool` ou `heat_cool` dans `hvac_modes`) |
| Heures de silence | Respectées | Ignorées |

En hiver, les appareils qui ne font **que chauffer** restent allumés. Activez
*Hiver : couper aussi les appareils qui ne font que chauffer* dans les options de la
pièce pour les radiateurs sans détection de fenêtre ouverte. Les deux saisons
demandent toujours *Gérer la climatisation*. L'alerte pluie ne change pas.

### Changement de saison automatique

Choisissez les climatiseurs à surveiller dans l'entrée maison. Sans aucun,
l'interrupteur ne bouge qu'à la main. Chaque changement automatique émet un
événement `season`, que le blueprint notifie.

- **Vers l'hiver** : les climatiseurs surveillés ont chauffé 30 min au total
  dans la journée. Le temps n'est compté qu'une fois quand plusieurs chauffent
  ensemble, et repart de zéro à minuit.
- **Vers l'été** : 7 jours pleins d'affilée sans chauffage (`0` le désactive).
- **Mois** : l'hiver automatique n'est possible que d'octobre à mars, l'été
  automatique d'avril à septembre. Les deux mois de début sont réglables.
  L'interrupteur fonctionne à la main toute l'année.
- **Priorité au manuel** : après un changement à la main, aucun changement
  automatique n'a lieu avant le lendemain.

Le chauffage est lu dans `hvac_action`. Si un climatiseur ne l'expose pas, son
état `heat` est utilisé à la place : ce n'est que son mode, donc un tel
climatiseur compte comme en chauffe dès qu'il est en `heat`, et le retour à
l'été peut ne jamais se déclencher.

Le capteur de diagnostic *Temps de chauffe aujourd'hui* montre le compteur,
avec `heating_now` et `days_without_heating` en attributs. L'interrupteur a
les attributs `source` (`manual` ou `auto`) et `changed_at`.

## Quelle fenêtre ? (cartes et modèles)

Une alerte concerne une pièce, mais c'est une fenêtre qu'il faut fermer. En
plus de l'événement `window_airing_alert`, qui disparaît une fois émis, les
fenêtres concernées sont gardées comme **état** :

| Entité | Attribut | Contient |
|---|---|---|
| *Aération plus utile* | `windows` | les contacts à fermer : toutes les fenêtres ouvertes en été, celles ouvertes au-delà de la durée maximale en hiver |
| *Ouvert sous la pluie* | `windows` | les contacts ouverts pendant qu'il pleut |
| Capteur de la pièce (écart, marqué `wa_room`) | `airing_windows`, `rain_windows` | les deux mêmes listes, à côté de `area_id`, `airing`, `raining` et `windows_open` |

Les listes contiennent des identifiants d'entité et sont vides quand l'alerte
est éteinte. Une carte qui dessine la maison ne lit que les capteurs de pièce :
la carte [House View](https://github.com/Elwinmage/ha-house-view-component)
fait clignoter en rouge la fenêtre concernée, sous un pictogramme de fenêtre
ouverte ou de pluie.

<p align="center">
  <img src="../images/anim-aeration.webp" alt="Dans la carte House View, une fenêtre restée ouverte clignote en rouge sous un pictogramme" width="440">
</p>

*Carte House View, données de démonstration.*

## Entités surveillées

Chaque pièce montre les entités qu'elle utilise vraiment, à deux endroits
alimentés par le même résultat de découverte :

- **Capteur de diagnostic** *Entités surveillées* (par exemple `sensor.<room>_monitored_entities`) — état = nombre
  d'entités distinctes utilisées ; attributs `windows`, `indoor_sensors`,
  `climates` (chacun avec un `*_source` : `auto` ou `override`),
  `exterior_temp`, `rain_sensor`, `weather`, et `excluded` (les entités de la
  zone écartées par la découverte, avec la raison `excluded_entity` ou
  `excluded_platform`). Ces attributs ne sont pas enregistrés dans
  l'historique.
- **Formulaire d'options** (*Configurer*) — un récapitulatif en lecture seule
  en haut du formulaire. Il reflète la configuration enregistrée ; enregistrez
  pour voir l'effet d'un changement.

## Notes / à vérifier

- `device_class` du **Shelly BLU DoorWindow** : vérifiez-la dans Outils de
  développement → États. Ajustez l'option « device_class » si ce n'est pas
  window/door/opening.
- Si une pièce a un capteur de température hors sujet, utilisez le
  remplacement de la température intérieure (un capteur de température ou une
  entité `climate`).
- **Pas de sonde intérieure ?** Quand la découverte ne trouve aucun capteur de
  température dans la pièce, le `current_temperature` du climatiseur est
  utilisé à la place (source affichée *via climatisation*). Il est mesuré sur
  l'appareil, donc il peut être biaisé.
- **Pas de sonde extérieure ?** Choisissez une entité `weather` (Met.no par
  exemple) comme source extérieure : son attribut `temperature` courant est
  utilisé. Il se rafraîchit au rythme du fournisseur (environ toutes les heures
  pour Met.no) et c'est une estimation régionale, donc l'écart est plus
  grossier qu'avec une vraie sonde — pensez à un seuil un peu plus élevé.
- Le `open_delay` conditionne la coupure de la climatisation ; les
  notifications utilisent l'entité *Délai avant notification*, ou la durée maximale
  d'ouverture en hiver.
- Les heures d'ouverture sont gardées d'un redémarrage à l'autre et pendant
  les pertes de capteur : un contact indisponible ne relance pas les délais.
- La pluie utilise le `binary_sensor` de pluie et/ou l'état courant de
  l'entité `weather`. L'anticipation par les prévisions
  (`weather.get_forecasts`) est un ajout possible.

## Tests

L'intégration est testée dans une vraie instance de test de Home Assistant
(`pytest-homeassistant-custom-component`) ; 100 % de couverture des lignes et
des branches sont exigés.

```bash
pip install -r requirements-test.txt
pytest                # rapport dans le terminal, reports/coverage.xml, reports/htmlcov/
pre-commit install    # lance les mêmes contrôles avant chaque commit
```
