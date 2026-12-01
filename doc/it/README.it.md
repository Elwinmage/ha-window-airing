<p align="center">
  <img src="../../custom_components/window_airing/brand/icon.png" alt="Window Airing" width="128">
</p>

# Window Airing
> <a href="https://elwinmage.github.io/elwintech/it/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Fa parte di [**ElwinTech**](https://elwinmage.github.io/elwintech/it/) — tutta la casa in Home Assistant, con la sua vista 3D animata: edificio, acqua, acquario, manutenzione e infrastruttura.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-window-airing.svg?style=flat-square&include_prereleases)](https://github.com/Elwinmage/ha-window-airing/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-window-airing.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing/commits/main)
[![Tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/tests.yml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/tests.yml)
[![Validate](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/validate.yml?branch=main&style=flat-square&label=hassfest%20%2B%20HACS)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/validate.yml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Lingue disponibili:**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](../fr/README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](../es/README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](../de/README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](../pl/README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](../pt/README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](../nl/README.nl.md)

Integrazione per Home Assistant che sorveglia una **stanza** e avvisa quando
non serve più tenere una finestra aperta — con, in opzione, lo spegnimento
della climatizzazione, un avviso di pioggia e una modalità inverno basata su un
tempo massimo di apertura. Tutto viene rilevato a partire dalla stanza: si
scelgono soltanto l'area e la sorgente comune della temperatura esterna (un
sensore, oppure un'entità `weather` come Met.no quando non c'è una sonda
esterna).

> L'interfaccia dell'integrazione esiste in inglese e in francese. I nomi
> delle entità e delle opzioni sono citati qui in inglese, così come compaiono
> a schermo.

## Architettura

L'integrazione si occupa del **meccanismo**, un blueprint incluso si occupa
della **politica di notifica**:

- **Integrazione** (`custom_components/window_airing/`)
  - Rileva, per ogni area configurata: i contatti delle finestre (tramite
    `device_class`), i sensori di temperatura (in media, con ripiego sulla
    `current_temperature` del climatizzatore) e le entità `climate`.
  - Calcola lo scarto interno/esterno e una **tendenza** della temperatura
    interna (sostituisce l'aiutante Derivata creato a mano).
  - Conserva il proprio **stato persistente** (avviso inviato, climatizzatore
    memorizzato) — nessun aiutante `input_boolean` da creare.
  - **Agisce** sulla climatizzazione (la spegne dopo un'apertura abbastanza
    lunga, la ripristina alla chiusura).
  - **Segnala** con eventi `window_airing_alert` (`type: airing | rain | season`),
    senza doppioni: solo al cambio di stato.
  - Espone entità: sensore dello scarto, sensore della media interna e i
    sensori binari *Airing no longer useful* (arieggiare non serve più),
    *Open while raining* (aperto sotto la pioggia) e *Temperature rising*
    (temperatura in aumento). I due sensori di avviso dicono **quali
    finestre** sono coinvolte (vedere *Quale finestra?*).
  - Elenca le entità su cui si basa ogni stanza (vedere *Entità sorvegliate*
    più sotto).
- **Blueprint di notifica** (incluso, compare sotto «Window Airing»)
  - Ascolta gli eventi e li inoltra al proprio servizio `notify.*`, con ore di
    silenzio facoltative. Una sola istanza per tutta la casa.

Questa separazione tiene la politica dell'utente (chi avvisare, come e quando)
fuori dall'integrazione.

## Installazione

1. HACS → repository personalizzato → questo repository, tipo *Integration*.
   Installare, riavviare. Questo pulsante apre direttamente il repository: [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Elwinmage&repository=ha-window-airing&category=integration)
2. Impostazioni → Dispositivi e servizi → **Aggiungi integrazione** →
   *Window Airing*. Scegliere una stanza e il sensore esterno. Ripetere per
   ogni stanza.
3. Regolare ogni stanza in **Configura** (opzioni): soglia, ritardo di
   apertura, tendenza, climatizzazione, pioggia e sostituzioni (*Override*).
4. Facoltativo: **Aggiungi integrazione** → *Window Airing* →
   *The house (winter mode)* per avere la modalità inverno (vedere
   *Modalità inverno* più sotto).
5. Impostazioni → Automazioni → **Crea dal progetto** →
   *Surveillance fenêtre — Notifications*. Indicare il proprio servizio di
   notifica (e le ore di silenzio).

## Modalità inverno

La voce facoltativa **casa** è unica e comune a tutte le stanze. Aggiunge un
interruttore `Winter mode`. Senza di essa, le stanze mantengono il
comportamento descritto sopra.

| | Estate | Inverno |
|---|---|---|
| Avviso di chiusura | Scarto di temperatura e tendenza, dopo il ritardo di notifica | Solo il tempo di apertura, per finestra |
| Ritardo | `Notify delay` della stanza | `Maximum open time in winter` della casa (10 min) |
| Promemoria | Nessuno | Ogni 10 min, 3 al massimo, poi silenzio finché la finestra non viene chiusa |
| Climatizzatori spenti | Tutti quelli in funzione | Quelli in grado di raffrescare (`cool` o `heat_cool` in `hvac_modes`) |
| Ore di silenzio | Rispettate | Ignorate |

In inverno, gli apparecchi che **riscaldano soltanto** restano accesi.
Attivare *Winter: also turn off heat-only devices* nelle opzioni della stanza
per i radiatori senza un proprio rilevamento di finestra aperta. Le due
stagioni richiedono comunque *Manage climate*. L'avviso di pioggia non cambia.

### Cambio di stagione automatico

Scegliere nella voce casa i climatizzatori da tenere d'occhio. Senza alcuno,
l'interruttore si muove solo a mano. Ogni cambio automatico emette un evento
`season`, che il blueprint notifica.

- **Verso l'inverno**: i climatizzatori osservati hanno riscaldato per 30 min
  in totale nella giornata. Il tempo è contato una volta sola quando più
  apparecchi riscaldano insieme, e riparte da zero a mezzanotte.
- **Verso l'estate**: 7 giorni interi di fila senza riscaldamento (`0` lo
  disattiva).
- **Mesi**: l'inverno automatico è possibile solo da ottobre a marzo, l'estate
  automatica da aprile a settembre. I due mesi di inizio sono configurabili.
  L'interruttore funziona a mano tutto l'anno.
- **Priorità al manuale**: dopo aver spostato l'interruttore a mano, non
  avviene alcun cambio automatico fino al giorno dopo.

Il riscaldamento è letto da `hvac_action`. Se un climatizzatore non lo espone,
al suo posto si usa lo stato `heat`: è soltanto la sua modalità, quindi un tale
climatizzatore conta come in riscaldamento ogni volta che è in `heat`, e il
ritorno all'estate potrebbe non scattare mai.

Il sensore diagnostico *Heating time today* mostra il contatore, con
`heating_now` e `days_without_heating` come attributi. L'interruttore ha gli
attributi `source` (`manual` o `auto`) e `changed_at`.

## Quale finestra? (schede e template)

Un avviso riguarda una stanza, ma ciò che va chiuso è una finestra. Oltre
all'evento `window_airing_alert`, che scompare una volta emesso, le finestre
coinvolte sono conservate come **stato**:

| Entità | Attributo | Contiene |
|---|---|---|
| *Airing no longer useful* | `windows` | i contatti da chiudere: tutte le finestre aperte in estate, quelle aperte oltre il tempo massimo in inverno |
| *Open while raining* | `windows` | i contatti aperti mentre piove |
| Sensore della stanza (scarto, contrassegnato `wa_room`) | `airing_windows`, `rain_windows` | le stesse due liste, accanto a `area_id`, `airing`, `raining` e `windows_open` |

Le liste contengono identificativi di entità e sono vuote quando l'avviso è
spento. A una scheda che disegna la casa basta leggere i sensori di stanza: la
scheda [House View](https://github.com/Elwinmage/ha-house-view-component) fa
lampeggiare in rosso la finestra coinvolta, con sopra un pittogramma di
finestra aperta o di pioggia.

<p align="center">
  <img src="../images/anim-aeration.webp" alt="Nella scheda House View, una finestra rimasta aperta lampeggia in rosso sotto un pittogramma" width="440">
</p>

*Scheda House View, dati dimostrativi.*

## Entità sorvegliate

Ogni stanza mostra le entità che usa davvero, in due punti alimentati dallo
stesso risultato del rilevamento:

- **Sensore diagnostico** *Monitored entities* (per esempio `sensor.<room>_monitored_entities`) — stato = numero di
  entità distinte utilizzate; attributi `windows`, `indoor_sensors`,
  `climates` (ciascuno con un `*_source`: `auto` o `override`),
  `exterior_temp`, `rain_sensor`, `weather` ed `excluded` (le entità dell'area
  scartate dal rilevamento, con il motivo `excluded_entity` o
  `excluded_platform`). Questi attributi non sono registrati nello storico.
- **Modulo delle opzioni** (*Configura*) — un riepilogo di sola lettura in
  cima al modulo. Riflette la configurazione salvata; salvare per vedere
  l'effetto di una modifica.

## Note / da verificare

- `device_class` dello **Shelly BLU DoorWindow**: verificarla in Strumenti per
  sviluppatori → Stati. Regolare l'opzione «device_class» se non è
  window/door/opening.
- Se una stanza ha un sensore di temperatura non pertinente, usare la
  sostituzione della temperatura interna (un sensore di temperatura o
  un'entità `climate`).
- **Nessuna sonda interna?** Quando il rilevamento non trova alcun sensore di
  temperatura nella stanza, al suo posto si usa la `current_temperature` del
  climatizzatore (sorgente indicata come *from climate*). È misurata
  sull'apparecchio, quindi può essere falsata.
- **Nessuna sonda esterna?** Scegliere un'entità `weather` (per esempio Met.no)
  come sorgente esterna: si usa il suo attributo `temperature` corrente. Si
  aggiorna al ritmo del fornitore (circa ogni ora per Met.no) ed è una stima
  regionale, quindi lo scarto è più grossolano che con una vera sonda —
  conviene una soglia un po' più alta.
- L'`open_delay` condiziona lo spegnimento della climatizzazione; le notifiche
  usano l'entità *Notify delay*, oppure il tempo massimo di apertura in
  inverno.
- Gli orari di apertura sono conservati tra un riavvio e l'altro e durante le
  interruzioni dei sensori: un contatto non disponibile non fa ripartire i
  ritardi.
- La pioggia usa il `binary_sensor` di pioggia e/o lo stato corrente
  dell'entità `weather`. L'anticipo tramite le previsioni
  (`weather.get_forecasts`) è una possibile aggiunta.

## Test

L'integrazione è testata in una vera istanza di test di Home Assistant
(`pytest-homeassistant-custom-component`); è richiesta una copertura del 100 %
di righe e rami.

```bash
pip install -r requirements-test.txt
pytest                # rapporto nel terminale, reports/coverage.xml, reports/htmlcov/
pre-commit install    # esegue gli stessi controlli prima di ogni commit
```
