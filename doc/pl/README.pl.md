<p align="center">
  <img src="../../custom_components/window_airing/brand/icon.png" alt="Window Airing" width="128">
</p>

# Window Airing
> <a href="https://elwinmage.github.io/elwintech/pl/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Część [**ElwinTech**](https://elwinmage.github.io/elwintech/pl/) — cały dom w Home Assistant, z animowanym widokiem 3D: budynek, woda, akwarium, konserwacja i infrastruktura.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-window-airing.svg?style=flat-square&include_prereleases)](https://github.com/Elwinmage/ha-window-airing/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-window-airing.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing/commits/main)
[![Tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/tests.yml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/tests.yml)
[![Validate](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/validate.yml?branch=main&style=flat-square&label=hassfest%20%2B%20HACS)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/validate.yml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Dostępne języki:**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](../fr/README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](../es/README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](../de/README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](../pt/README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](../it/README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](../nl/README.nl.md)

Integracja Home Assistant, która pilnuje **pokoju** i mówi, kiedy nie warto już
trzymać otwartego okna — a opcjonalnie wyłącza klimatyzację, ostrzega przed
deszczem i ma tryb zimowy oparty na maksymalnym czasie otwarcia. Wszystko jest
wykrywane na podstawie pokoju: wybierasz tylko obszar i wspólne źródło
temperatury zewnętrznej (czujnik albo encję `weather`, na przykład Met.no, gdy
nie ma czujnika zewnętrznego).

> Interfejs integracji jest dostępny po angielsku i po francusku. Nazwy encji
> i opcji są tu podane po angielsku, tak jak widać je na ekranie.

## Architektura

Integracja odpowiada za **mechanizm**, a dołączony blueprint za **zasady
powiadamiania**:

- **Integracja** (`custom_components/window_airing/`)
  - Wykrywa dla każdego skonfigurowanego obszaru: kontaktrony okienne (po
    `device_class`), czujniki temperatury (uśredniane, a gdy ich brak —
    `current_temperature` klimatyzatora) oraz encje `climate`.
  - Oblicza różnicę wewnątrz/na zewnątrz oraz **trend** temperatury
    wewnętrznej (zastępuje ręcznie tworzonego pomocnika Pochodna).
  - Przechowuje własny **trwały stan** (alert wysłany, klimatyzacja
    zapamiętana) — nie trzeba tworzyć pomocników `input_boolean`.
  - **Steruje** klimatyzacją (wyłącza ją po dostatecznie długim otwarciu,
    przywraca po zamknięciu).
  - **Zgłasza** zdarzeniami `window_airing_alert` (`type: airing | rain | season`),
    bez powtórzeń: tylko przy zmianie stanu.
  - Udostępnia encje: czujnik różnicy, czujnik średniej wewnętrznej oraz
    czujniki binarne *Airing no longer useful* (wietrzenie nic już nie daje),
    *Open while raining* (otwarte podczas deszczu) i *Temperature rising*
    (temperatura rośnie). Dwa czujniki alertów mówią, **których okien**
    dotyczą (zobacz *Które okno?*).
  - Wymienia encje, na których opiera się każdy pokój (zobacz *Monitorowane
    encje* poniżej).
- **Blueprint powiadomień** (dołączony, widoczny pod „Window Airing”)
  - Nasłuchuje zdarzeń i kieruje je do Twojej usługi `notify.*`, opcjonalnie
    z godzinami ciszy. Jedna instancja na cały dom.

Taki podział trzyma zasady użytkownika (kogo, jak i kiedy powiadamiać) poza
integracją.

## Instalacja

1. HACS → niestandardowe repozytorium → to repozytorium, typ *Integration*.
   Zainstaluj i uruchom ponownie. Ten przycisk otwiera repozytorium
   bezpośrednio: [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Elwinmage&repository=ha-window-airing&category=integration)
2. Ustawienia → Urządzenia oraz usługi → **Dodaj integrację** →
   *Window Airing*. Wybierz pokój i czujnik zewnętrzny. Powtórz dla każdego
   pokoju.
3. Dostrój każdy pokój w **Konfiguruj** (opcje): próg, opóźnienie otwarcia,
   trend, klimatyzacja, deszcz i nadpisania (*Override*).
4. Opcjonalnie: **Dodaj integrację** → *Window Airing* →
   *The house (winter mode)*, aby mieć tryb zimowy (zobacz *Tryb zimowy*
   poniżej).
5. Ustawienia → Automatyzacje → **Utwórz ze schematu** →
   *Surveillance fenêtre — Notifications*. Podaj swoją usługę powiadomień
   (i godziny ciszy).

## Tryb zimowy

Opcjonalny wpis **dom** jest jeden i wspólny dla wszystkich pokoi. Dodaje
przełącznik `Winter mode`. Bez niego pokoje zachowują opisane wyżej
działanie.

| | Lato | Zima |
|---|---|---|
| Alert zamknięcia | Różnica temperatur i trend, po opóźnieniu powiadomienia | Tylko czas otwarcia, osobno dla każdego okna |
| Opóźnienie | `Notify delay` pokoju | `Maximum open time in winter` domu (10 min) |
| Przypomnienia | Brak | Co 10 min, najwyżej 3, potem cisza do zamknięcia okna |
| Wyłączane klimatyzatory | Wszystkie pracujące | Te, które potrafią chłodzić (`cool` lub `heat_cool` w `hvac_modes`) |
| Godziny ciszy | Przestrzegane | Pomijane |

Zimą urządzenia, które **tylko grzeją**, pozostają włączone. Włącz
*Winter: also turn off heat-only devices* w opcjach pokoju dla grzejników bez
własnego wykrywania otwartego okna. Obie pory roku nadal wymagają
*Manage climate*. Alert deszczowy się nie zmienia.

### Automatyczna zmiana pory roku

Wybierz we wpisie dom klimatyzatory, które mają być obserwowane. Bez żadnego
przełącznik zmienia się tylko ręcznie. Każda automatyczna zmiana wysyła
zdarzenie `season`, o którym blueprint powiadamia.

- **Na zimę**: obserwowane klimatyzatory grzały w ciągu dnia łącznie 30 min.
  Czas liczy się raz, gdy kilka grzeje jednocześnie, i zeruje się o północy.
- **Na lato**: 7 pełnych dni z rzędu bez grzania (`0` to wyłącza).
- **Miesiące**: automatyczna zima jest możliwa tylko od października do marca,
  automatyczne lato od kwietnia do września. Oba miesiące początkowe można
  ustawić. Ręcznie przełącznik działa przez cały rok.
- **Pierwszeństwo zmiany ręcznej**: po ręcznym przestawieniu przełącznika do
  następnego dnia nie następuje żadna automatyczna zmiana.

Grzanie jest odczytywane z `hvac_action`. Jeśli klimatyzator go nie
udostępnia, zamiast niego używany jest stan `heat`: to tylko jego tryb, więc
taki klimatyzator liczy się jako grzejący zawsze, gdy jest w `heat`, a powrót
do lata może nigdy nie nastąpić.

Czujnik diagnostyczny *Heating time today* pokazuje licznik, z atrybutami
`heating_now` i `days_without_heating`. Przełącznik ma atrybuty `source`
(`manual` lub `auto`) oraz `changed_at`.

## Które okno? (karty i szablony)

Alert dotyczy pokoju, ale zamknąć trzeba okno. Oprócz zdarzenia
`window_airing_alert`, które znika po wysłaniu, okna, których alert dotyczy,
są przechowywane jako **stan**:

| Encja | Atrybut | Zawiera |
|---|---|---|
| *Airing no longer useful* | `windows` | kontaktrony do zamknięcia: latem wszystkie otwarte okna, zimą te otwarte dłużej niż czas maksymalny |
| *Open while raining* | `windows` | kontaktrony otwarte podczas deszczu |
| Czujnik pokoju (różnica, oznaczony `wa_room`) | `airing_windows`, `rain_windows` | te same dwie listy, obok `area_id`, `airing`, `raining` i `windows_open` |

Listy zawierają identyfikatory encji i są puste, gdy alert jest wyłączony.
Karcie rysującej dom wystarczą same czujniki pokoi: karta
[House View](https://github.com/Elwinmage/ha-house-view-component) sprawia, że
dane okno miga na czerwono, a nad nim widać piktogram otwartego okna lub
deszczu.

<p align="center">
  <img src="../images/anim-aeration.webp" alt="W karcie House View pozostawione otwarte okno miga na czerwono pod piktogramem" width="440">
</p>

*Karta House View, dane demonstracyjne.*

## Monitorowane encje

Każdy pokój pokazuje, których encji naprawdę używa, w dwóch miejscach
zasilanych tym samym wynikiem wykrywania:

- **Czujnik diagnostyczny** *Monitored entities* (na przykład `sensor.<room>_monitored_entities`) — stan = liczba
  różnych używanych encji; atrybuty `windows`, `indoor_sensors`, `climates`
  (każdy z `*_source`: `auto` lub `override`), `exterior_temp`,
  `rain_sensor`, `weather` oraz `excluded` (encje obszaru odrzucone przez
  wykrywanie, z powodem `excluded_entity` lub `excluded_platform`). Te
  atrybuty nie są zapisywane w historii.
- **Formularz opcji** (*Konfiguruj*) — podsumowanie tylko do odczytu na górze
  formularza. Pokazuje zapisaną konfigurację; zapisz, aby zobaczyć skutek
  zmiany.

## Uwagi / do sprawdzenia

- `device_class` czujnika **Shelly BLU DoorWindow**: sprawdź ją w Narzędzia
  deweloperskie → Stany. Zmień opcję „device_class”, jeśli nie jest to
  window/door/opening.
- Jeśli w pokoju jest czujnik temperatury, który nie ma tu znaczenia, użyj
  nadpisania temperatury wewnętrznej (czujnik temperatury lub encja
  `climate`).
- **Brak czujnika wewnętrznego?** Gdy wykrywanie nie znajdzie w pokoju żadnego
  czujnika temperatury, zamiast niego używana jest `current_temperature`
  klimatyzatora (źródło pokazane jako *from climate*). Jest mierzona przy
  urządzeniu, więc może być zafałszowana.
- **Brak czujnika zewnętrznego?** Wybierz encję `weather` (na przykład Met.no)
  jako źródło zewnętrzne: używany jest jej bieżący atrybut `temperature`.
  Odświeża się w rytmie dostawcy (mniej więcej co godzinę w Met.no) i jest
  szacunkiem regionalnym, więc różnica jest mniej dokładna niż z prawdziwym
  czujnikiem — warto ustawić nieco wyższy próg.
- `open_delay` decyduje o wyłączeniu klimatyzacji; powiadomienia korzystają
  z encji *Notify delay* albo, zimą, z maksymalnego czasu otwarcia.
- Godziny otwarcia są zachowywane po ponownym uruchomieniu i podczas zaników
  czujników: niedostępny kontaktron nie uruchamia opóźnień od nowa.
- Deszcz korzysta z deszczowego `binary_sensor` i/lub bieżącego stanu encji
  `weather`. Wyprzedzanie na podstawie prognozy (`weather.get_forecasts`) to
  możliwe rozszerzenie.

## Testy

Integracja jest testowana w prawdziwej testowej instancji Home Assistant
(`pytest-homeassistant-custom-component`); wymagane jest 100 % pokrycia linii
i gałęzi.

```bash
pip install -r requirements-test.txt
pytest                # raport w terminalu, reports/coverage.xml, reports/htmlcov/
pre-commit install    # uruchamia te same kontrole przed każdym commitem
```
