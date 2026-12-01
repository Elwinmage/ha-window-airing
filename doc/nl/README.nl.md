<p align="center">
  <img src="../../custom_components/window_airing/brand/icon.png" alt="Window Airing" width="128">
</p>

# Window Airing
> <a href="https://elwinmage.github.io/elwintech/nl/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Onderdeel van [**ElwinTech**](https://elwinmage.github.io/elwintech/nl/) — het hele huis in Home Assistant, met zijn geanimeerde 3D-weergave: gebouw, water, aquarium, onderhoud en infrastructuur.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-window-airing.svg?style=flat-square&include_prereleases)](https://github.com/Elwinmage/ha-window-airing/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-window-airing.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing/commits/main)
[![Tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/tests.yml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/tests.yml)
[![Validate](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/validate.yml?branch=main&style=flat-square&label=hassfest%20%2B%20HACS)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/validate.yml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Beschikbare talen:**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](../fr/README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](../es/README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](../de/README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](../pl/README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](../pt/README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](../it/README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](README.nl.md)

Home Assistant-integratie die een **kamer** bewaakt en je vertelt wanneer het
geen zin meer heeft om een raam open te laten — met optioneel het uitschakelen
van de klimaatregeling, een regenmelding en een wintermodus op basis van een
maximale openingstijd. Alles wordt vanuit de kamer ontdekt; je kiest alleen de
ruimte en de gedeelde bron voor de buitentemperatuur (een sensor, of een
`weather`-entiteit zoals Met.no als er geen buitenvoeler is).

> De interface van de integratie bestaat in het Engels en het Frans. De namen
> van entiteiten en opties staan hier in het Engels, zoals ze op het scherm
> verschijnen.

## Architectuur

De integratie verzorgt het **mechanisme**, een meegeleverde blueprint verzorgt
het **meldingsbeleid**:

- **Integratie** (`custom_components/window_airing/`)
  - Ontdekt per ingestelde ruimte: de raamcontacten (via `device_class`), de
    temperatuursensoren (gemiddeld, met als terugval de
    `current_temperature` van het klimaatapparaat) en de `climate`-entiteiten.
  - Berekent het verschil binnen/buiten en een **trend** van de
    binnentemperatuur (vervangt de met de hand aangemaakte Afgeleide-helper).
  - Houdt zijn eigen **bewaarde toestand** bij (melding verstuurd,
    klimaatapparaat onthouden) — er hoeven geen `input_boolean`-helpers te
    worden aangemaakt.
  - **Grijpt in** op de klimaatregeling (uitschakelen als er lang genoeg open
    staat, herstellen bij het sluiten).
  - **Meldt** via `window_airing_alert`-gebeurtenissen (`type: airing | rain | season`),
    zonder herhaling: alleen bij de toestandsovergang.
  - Biedt entiteiten aan: verschilsensor, sensor voor het binnengemiddelde en
    de binaire sensoren *Airing no longer useful* (luchten heeft geen zin
    meer), *Open while raining* (open bij regen) en *Temperature rising*
    (temperatuur stijgt). De twee meldingssensoren zeggen over **welke ramen**
    het gaat (zie *Welk raam?*).
  - Somt de entiteiten op waarop elke kamer steunt (zie *Bewaakte entiteiten*
    hieronder).
- **Meldings-blueprint** (meegeleverd, staat onder "Window Airing")
  - Luistert naar de gebeurtenissen en stuurt ze door naar je `notify.*`-dienst,
    met optionele stille uren. Eén instantie voor het hele huis.

Deze scheiding houdt het beleid van de gebruiker (wie, hoe en wanneer melden)
buiten de integratie.

## Installatie

1. HACS → aangepaste repository → deze repository, type *Integration*.
   Installeer en herstart. Deze knop opent de repository direct: [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Elwinmage&repository=ha-window-airing&category=integration)
2. Instellingen → Apparaten en diensten → **Integratie toevoegen** →
   *Window Airing*. Kies een kamer en de buitensensor. Herhaal dit voor elke
   kamer.
3. Stel elke kamer af in **Configureren** (opties): drempel,
   openingsvertraging, trend, klimaatregeling, regen en overschrijvingen
   (*Override*).
4. Optioneel: **Integratie toevoegen** → *Window Airing* →
   *The house (winter mode)* voor de wintermodus (zie *Wintermodus*
   hieronder).
5. Instellingen → Automatiseringen → **Aanmaken vanuit blueprint** →
   *Surveillance fenêtre — Notifications*. Geef je meldingsdienst op (en de
   stille uren).

## Wintermodus

Het optionele item **huis** is uniek en geldt voor alle kamers. Het voegt een
schakelaar `Winter mode` toe. Zonder dit item behouden de kamers het hierboven
beschreven gedrag.

| | Zomer | Winter |
|---|---|---|
| Sluitmelding | Temperatuurverschil en trend, na de meldingsvertraging | Alleen de openingstijd, per raam |
| Vertraging | `Notify delay` van de kamer | `Maximum open time in winter` van het huis (10 min) |
| Herinneringen | Geen | Elke 10 min, hooguit 3, daarna stilte tot het raam dicht is |
| Uitgeschakelde klimaatapparaten | Alle die draaien | Die kunnen koelen (`cool` of `heat_cool` in `hvac_modes`) |
| Stille uren | Gerespecteerd | Genegeerd |

In de winter blijven apparaten die **alleen verwarmen** aan. Schakel
*Winter: also turn off heat-only devices* in bij de opties van de kamer voor
radiatoren zonder eigen open-raamdetectie. Beide seizoenen hebben nog steeds
*Manage climate* nodig. De regenmelding verandert niet.

### Automatische seizoenswissel

Kies in het item huis de klimaatapparaten die gevolgd worden. Zonder keuze
beweegt de schakelaar alleen met de hand. Elke automatische wissel geeft een
`season`-gebeurtenis, die de blueprint meldt.

- **Naar de winter**: de gevolgde klimaatapparaten hebben over de dag in
  totaal 30 min verwarmd. De tijd wordt één keer geteld als er meerdere
  tegelijk verwarmen, en begint om middernacht weer bij nul.
- **Naar de zomer**: 7 volle dagen achter elkaar zonder verwarmen (`0` zet dit
  uit).
- **Maanden**: de automatische winter kan alleen van oktober tot maart, de
  automatische zomer van april tot september. Beide beginmaanden zijn
  instelbaar. Met de hand werkt de schakelaar het hele jaar.
- **Handmatig gaat voor**: nadat je de schakelaar met de hand hebt omgezet,
  volgt er tot de volgende dag geen automatische wissel.

Het verwarmen wordt gelezen uit `hvac_action`. Biedt een klimaatapparaat dat
niet aan, dan wordt in plaats daarvan zijn toestand `heat` gebruikt: dat is
alleen zijn modus, dus zo'n apparaat telt als verwarmend zodra het op `heat`
staat, en de terugkeer naar de zomer treedt mogelijk nooit in.

De diagnostische sensor *Heating time today* toont de teller, met
`heating_now` en `days_without_heating` als attributen. De schakelaar heeft de
attributen `source` (`manual` of `auto`) en `changed_at`.

## Welk raam? (kaarten en templates)

Een melding gaat over een kamer, maar wat dicht moet is een raam. Naast de
gebeurtenis `window_airing_alert`, die weg is zodra ze is verstuurd, blijven
de betrokken ramen bewaard als **toestand**:

| Entiteit | Attribuut | Bevat |
|---|---|---|
| *Airing no longer useful* | `windows` | de te sluiten contacten: in de zomer alle open ramen, in de winter de ramen die langer dan de maximale tijd open staan |
| *Open while raining* | `windows` | de open contacten terwijl het regent |
| Kamersensor (verschil, gemarkeerd met `wa_room`) | `airing_windows`, `rain_windows` | dezelfde twee lijsten, naast `area_id`, `airing`, `raining` en `windows_open` |

De lijsten bevatten entiteits-ID's en zijn leeg als de melding uit staat. Een
kaart die het huis tekent, leest alleen de kamersensoren: de kaart
[House View](https://github.com/Elwinmage/ha-house-view-component) laat het
betrokken raam rood knipperen, met een pictogram van een open raam of van
regen erboven.

<p align="center">
  <img src="../images/anim-aeration.webp" alt="In de House View-kaart knippert een raam dat open is blijven staan rood onder een pictogram" width="440">
</p>

*House View-kaart, demonstratiegegevens.*

## Bewaakte entiteiten

Elke kamer toont welke entiteiten ze echt gebruikt, op twee plaatsen die uit
hetzelfde ontdekkingsresultaat worden gevoed:

- **Diagnostische sensor** *Monitored entities* (bijvoorbeeld `sensor.<room>_monitored_entities`) — toestand = aantal
  verschillende gebruikte entiteiten; attributen `windows`, `indoor_sensors`,
  `climates` (elk met een `*_source`: `auto` of `override`),
  `exterior_temp`, `rain_sensor`, `weather` en `excluded` (entiteiten van de
  ruimte die de ontdekking heeft weggelaten, met de reden `excluded_entity`
  of `excluded_platform`). Deze attributen worden niet in de geschiedenis
  opgeslagen.
- **Optieformulier** (*Configureren*) — een alleen-lezen overzicht bovenaan
  het formulier. Het toont de opgeslagen configuratie; sla op om het effect
  van een wijziging te zien.

## Opmerkingen / te controleren

- `device_class` van de **Shelly BLU DoorWindow**: controleer die in
  Ontwikkelhulpmiddelen → Statussen. Pas de optie "device_class" aan als het
  niet window/door/opening is.
- Heeft een kamer een temperatuursensor die er niet toe doet, gebruik dan de
  overschrijving van de binnentemperatuur (een temperatuursensor of een
  `climate`-entiteit).
- **Geen binnenvoeler?** Vindt de ontdekking geen temperatuursensor in de
  kamer, dan wordt in plaats daarvan de `current_temperature` van het
  klimaatapparaat gebruikt (bron getoond als *from climate*). Die wordt aan
  het toestel gemeten en kan dus afwijken.
- **Geen buitenvoeler?** Kies een `weather`-entiteit (bijvoorbeeld Met.no) als
  buitenbron: het huidige attribuut `temperature` wordt gebruikt. Het wordt
  ververst in het tempo van de aanbieder (ongeveer elk uur bij Met.no) en is
  een regionale schatting, dus het verschil is grover dan met een echte
  voeler — overweeg een iets hogere drempel.
- De `open_delay` bepaalt het uitschakelen van de klimaatregeling; de
  meldingen gebruiken de entiteit *Notify delay*, of in de winter de maximale
  openingstijd.
- De openingstijdstippen blijven bewaard over herstarts en sensoruitval heen:
  een niet-beschikbaar contact start de vertragingen niet opnieuw.
- Voor regen worden de regen-`binary_sensor` en/of de huidige toestand van de
  `weather`-entiteit gebruikt. Vooruitkijken met de verwachting
  (`weather.get_forecasts`) is een mogelijke uitbreiding.

## Tests

De integratie wordt getest in een echte Home Assistant-testinstantie
(`pytest-homeassistant-custom-component`); 100 % regel- en takdekking is
vereist.

```bash
pip install -r requirements-test.txt
pytest                # rapport in de terminal, reports/coverage.xml, reports/htmlcov/
pre-commit install    # voert dezelfde controles uit vóór elke commit
```
