<p align="center">
  <img src="../../custom_components/window_airing/brand/icon.png" alt="Window Airing" width="128">
</p>

# Window Airing
> <a href="https://elwinmage.github.io/elwintech/de/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Teil von [**ElwinTech**](https://elwinmage.github.io/elwintech/de/) — das ganze Haus in Home Assistant, mit seiner animierten 3D-Ansicht: Gebäude, Wasser, Aquarium, Wartung und Infrastruktur.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-window-airing.svg?style=flat-square&include_prereleases)](https://github.com/Elwinmage/ha-window-airing/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-window-airing.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing/commits/main)
[![Tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/tests.yml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/tests.yml)
[![Validate](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/validate.yml?branch=main&style=flat-square&label=hassfest%20%2B%20HACS)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/validate.yml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Verfügbare Sprachen:**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](../fr/README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](../es/README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](../pl/README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](../pt/README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](../it/README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](../nl/README.nl.md)

Home-Assistant-Integration, die einen **Raum** überwacht und Ihnen sagt, wann
es sich nicht mehr lohnt, ein Fenster offen zu lassen — dazu optional das
Abschalten der Klimatisierung, ein Regenalarm und ein Wintermodus, der sich
nach einer maximalen Öffnungsdauer richtet. Alles wird aus dem Raum ermittelt;
Sie wählen nur den Bereich und die gemeinsame Quelle der Außentemperatur (einen
Sensor oder eine `weather`-Entität wie Met.no, wenn es keinen Außenfühler
gibt).

> Die Oberfläche der Integration gibt es auf Englisch und Französisch. Die
> Namen der Entitäten und Optionen stehen hier auf Englisch, so wie sie
> angezeigt werden.

## Architektur

Die Integration übernimmt den **Mechanismus**, ein mitgelieferter Blueprint die
**Benachrichtigungsregeln**:

- **Integration** (`custom_components/window_airing/`)
  - Ermittelt für jeden eingerichteten Bereich: die Fensterkontakte (über
    `device_class`), die Temperatursensoren (gemittelt, ersatzweise die
    `current_temperature` des Klimageräts) und die `climate`-Entitäten.
  - Berechnet die Differenz innen/außen und einen **Trend** der
    Innentemperatur (ersetzt den von Hand angelegten Ableitungs-Helfer).
  - Führt ihren eigenen **gespeicherten Zustand** (Alarm gesendet, Klimagerät
    gemerkt) — es müssen keine `input_boolean`-Helfer angelegt werden.
  - **Greift** in die Klimatisierung ein (ausschalten, wenn lange genug
    geöffnet ist; wiederherstellen beim Schließen).
  - **Meldet** über `window_airing_alert`-Ereignisse (`type: airing | rain | season`),
    ohne Wiederholung: nur beim Zustandswechsel.
  - Stellt Entitäten bereit: Differenzsensor, Sensor der mittleren
    Innentemperatur und die Binärsensoren *Airing no longer useful* (Lüften
    lohnt nicht mehr), *Open while raining* (offen bei Regen) und
    *Temperature rising* (Temperatur steigt). Die beiden Alarmsensoren nennen,
    **welche Fenster** gemeint sind (siehe *Welches Fenster?*).
  - Listet die Entitäten auf, auf die sich jeder Raum stützt (siehe
    *Überwachte Entitäten* weiter unten).
- **Benachrichtigungs-Blueprint** (mitgeliefert, erscheint unter „Window Airing“)
  - Hört auf die Ereignisse und leitet sie an Ihren `notify.*`-Dienst weiter,
    auf Wunsch mit Ruhezeiten. Eine Instanz für das ganze Zuhause.

Diese Trennung hält die Regeln des Nutzers (wen, wie und wann benachrichtigen)
aus der Integration heraus.

## Installation

1. HACS → benutzerdefiniertes Repository → dieses Repository, Typ
   *Integration*. Installieren, neu starten. Diese Schaltfläche öffnet das
   Repository direkt: [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Elwinmage&repository=ha-window-airing&category=integration)
2. Einstellungen → Geräte & Dienste → **Integration hinzufügen** →
   *Window Airing*. Einen Raum und den Außensensor wählen. Für jeden Raum
   wiederholen.
3. Jeden Raum unter **Konfigurieren** (Optionen) einstellen: Schwelle,
   Öffnungsverzögerung, Trend, Klimatisierung, Regen und Überschreibungen
   (*Override*).
4. Optional: **Integration hinzufügen** → *Window Airing* →
   *The house (winter mode)* für den Wintermodus (siehe *Wintermodus* weiter
   unten).
5. Einstellungen → Automationen → **Aus Blueprint erstellen** →
   *Surveillance fenêtre — Notifications*. Ihren Benachrichtigungsdienst
   angeben (und die Ruhezeiten).

## Wintermodus

Der optionale Eintrag **Haus** ist einmalig und gilt für alle Räume. Er fügt
einen Schalter `Winter mode` hinzu. Ohne ihn behalten die Räume das oben
beschriebene Verhalten.

| | Sommer | Winter |
|---|---|---|
| Schließ-Alarm | Temperaturdifferenz und Trend, nach der Benachrichtigungsverzögerung | Nur die Öffnungsdauer, je Fenster |
| Verzögerung | `Notify delay` des Raums | `Maximum open time in winter` des Hauses (10 min) |
| Erinnerungen | Keine | Alle 10 min, höchstens 3, dann Ruhe, bis das Fenster geschlossen wird |
| Ausgeschaltete Klimageräte | Alle laufenden | Die, die kühlen können (`cool` oder `heat_cool` in `hvac_modes`) |
| Ruhezeiten | Beachtet | Ignoriert |

Im Winter bleiben Geräte, die **nur heizen**, eingeschaltet. Aktivieren Sie
*Winter: also turn off heat-only devices* in den Optionen des Raums für
Heizkörper ohne eigene Fenster-offen-Erkennung. Beide Jahreszeiten setzen
weiterhin *Manage climate* voraus. Der Regenalarm ändert sich nicht.

### Automatischer Wechsel der Jahreszeit

Wählen Sie im Eintrag Haus die Klimageräte, die beobachtet werden. Ohne
Auswahl bewegt sich der Schalter nur von Hand. Jeder automatische Wechsel löst
ein `season`-Ereignis aus, das der Blueprint meldet.

- **Zum Winter**: Die beobachteten Klimageräte haben im Lauf des Tages
  insgesamt 30 min geheizt. Heizen mehrere gleichzeitig, wird die Zeit nur
  einmal gezählt; um Mitternacht beginnt sie wieder bei null.
- **Zum Sommer**: 7 volle Tage in Folge ohne Heizen (`0` schaltet das ab).
- **Monate**: Der automatische Winter ist nur von Oktober bis März möglich, der
  automatische Sommer von April bis September. Beide Anfangsmonate sind
  einstellbar. Von Hand funktioniert der Schalter das ganze Jahr.
- **Vorrang der Handbedienung**: Nach einem Umschalten von Hand gibt es bis
  zum nächsten Tag keinen automatischen Wechsel.

Das Heizen wird aus `hvac_action` gelesen. Stellt ein Klimagerät dieses
Attribut nicht bereit, wird stattdessen sein Zustand `heat` verwendet: Das ist
nur sein Modus, ein solches Gerät gilt also als heizend, sobald es auf `heat`
steht, und die Rückkehr zum Sommer wird womöglich nie ausgelöst.

Der Diagnosesensor *Heating time today* zeigt den Zähler, mit `heating_now`
und `days_without_heating` als Attributen. Der Schalter hat die Attribute
`source` (`manual` oder `auto`) und `changed_at`.

## Welches Fenster? (Karten und Templates)

Ein Alarm betrifft einen Raum, geschlossen werden muss aber ein Fenster. Neben
dem Ereignis `window_airing_alert`, das nach dem Auslösen verschwunden ist,
bleiben die betroffenen Fenster als **Zustand** erhalten:

| Entität | Attribut | Inhalt |
|---|---|---|
| *Airing no longer useful* | `windows` | die zu schließenden Kontakte: im Sommer alle offenen Fenster, im Winter die, die länger als die Höchstdauer offen sind |
| *Open while raining* | `windows` | die bei Regen offenen Kontakte |
| Raumsensor (Differenz, mit `wa_room` markiert) | `airing_windows`, `rain_windows` | dieselben beiden Listen, neben `area_id`, `airing`, `raining` und `windows_open` |

Die Listen enthalten Entitäts-IDs und sind leer, wenn der Alarm aus ist. Eine
Karte, die das Haus zeichnet, liest allein die Raumsensoren: Die Karte
[House View](https://github.com/Elwinmage/ha-house-view-component) lässt das
betroffene Fenster rot blinken, mit einem Piktogramm für offenes Fenster oder
Regen darüber.

<p align="center">
  <img src="../images/anim-aeration.webp" alt="In der House-View-Karte blinkt ein offen gelassenes Fenster rot unter einem Piktogramm" width="440">
</p>

*House-View-Karte, Demonstrationsdaten.*

## Überwachte Entitäten

Jeder Raum zeigt, welche Entitäten er tatsächlich verwendet, an zwei Stellen,
die aus demselben Ermittlungsergebnis gespeist werden:

- **Diagnosesensor** *Monitored entities* (z. B. `sensor.<room>_monitored_entities`) — Zustand = Anzahl der
  verschiedenen verwendeten Entitäten; Attribute `windows`, `indoor_sensors`,
  `climates` (jeweils mit einem `*_source`: `auto` oder `override`),
  `exterior_temp`, `rain_sensor`, `weather` und `excluded` (Entitäten des
  Bereichs, die die Ermittlung verworfen hat, mit dem Grund `excluded_entity`
  oder `excluded_platform`). Diese Attribute werden nicht im Verlauf
  aufgezeichnet.
- **Optionsformular** (*Konfigurieren*) — eine schreibgeschützte Übersicht
  oben im Formular. Sie zeigt die gespeicherte Konfiguration; speichern Sie,
  um die Wirkung einer Änderung zu sehen.

## Hinweise / zu prüfen

- `device_class` des **Shelly BLU DoorWindow**: Prüfen Sie sie unter
  Entwicklerwerkzeuge → Zustände. Passen Sie die Option „device_class“ an,
  wenn sie nicht window/door/opening ist.
- Hat ein Raum einen unpassenden Temperatursensor, nutzen Sie die
  Überschreibung der Innentemperatur (ein Temperatursensor oder eine
  `climate`-Entität).
- **Kein Innenfühler?** Findet die Ermittlung im Raum keinen
  Temperatursensor, wird stattdessen die `current_temperature` des Klimageräts
  verwendet (Quelle angezeigt als *from climate*). Sie wird am Gerät gemessen
  und kann daher verfälscht sein.
- **Kein Außenfühler?** Wählen Sie eine `weather`-Entität (z. B. Met.no) als
  Außenquelle: Verwendet wird ihr aktuelles Attribut `temperature`. Es wird im
  Takt des Anbieters aktualisiert (bei Met.no etwa stündlich) und ist eine
  regionale Schätzung, die Differenz ist also gröber als mit einem echten
  Fühler — erwägen Sie eine etwas höhere Schwelle.
- Das `open_delay` steuert das Abschalten der Klimatisierung; die
  Benachrichtigungen verwenden die Entität *Notify delay* oder im Winter die
  maximale Öffnungsdauer.
- Die Öffnungszeitpunkte bleiben über Neustarts und Sensorausfälle hinweg
  erhalten: Ein nicht verfügbarer Kontakt startet die Verzögerungen nicht neu.
- Für Regen werden der Regen-`binary_sensor` und/oder der aktuelle Zustand der
  `weather`-Entität verwendet. Eine Vorausschau über die Vorhersage
  (`weather.get_forecasts`) ist eine mögliche Erweiterung.

## Tests

Die Integration wird in einer echten Home-Assistant-Testinstanz getestet
(`pytest-homeassistant-custom-component`); verlangt werden 100 % Zeilen- und
Zweigabdeckung.

```bash
pip install -r requirements-test.txt
pytest                # Bericht im Terminal, reports/coverage.xml, reports/htmlcov/
pre-commit install    # führt dieselben Prüfungen vor jedem Commit aus
```
