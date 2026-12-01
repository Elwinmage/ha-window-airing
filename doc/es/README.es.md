<p align="center">
  <img src="../../custom_components/window_airing/brand/icon.png" alt="Window Airing" width="128">
</p>

# Window Airing
> <a href="https://elwinmage.github.io/elwintech/es/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Forma parte de [**ElwinTech**](https://elwinmage.github.io/elwintech/es/) — toda la casa en Home Assistant, con su vista 3D animada: edificio, agua, acuario, mantenimiento e infraestructura.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-window-airing.svg?style=flat-square&include_prereleases)](https://github.com/Elwinmage/ha-window-airing/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-window-airing.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing/commits/main)
[![Tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/tests.yml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/tests.yml)
[![Validate](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/validate.yml?branch=main&style=flat-square&label=hassfest%20%2B%20HACS)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/validate.yml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Idiomas disponibles:**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](../fr/README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](../de/README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](../pl/README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](../pt/README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](../it/README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](../nl/README.nl.md)

Integración de Home Assistant que vigila una **habitación** y le avisa cuando
ya no sirve de nada dejar una ventana abierta — con, de forma opcional, el
corte de la climatización, una alerta de lluvia y un modo invierno basado en un
tiempo máximo de apertura. Todo se descubre a partir de la habitación: usted
solo elige el área y la fuente común de temperatura exterior (un sensor, o una
entidad `weather` como Met.no cuando no hay sonda exterior).

> La interfaz de la integración existe en inglés y en francés. Los nombres de
> entidades y de opciones se citan aquí en inglés, tal como aparecen en pantalla.

## Arquitectura

La integración se ocupa del **mecanismo**; un blueprint incluido se ocupa de
la **política de notificación**:

- **Integración** (`custom_components/window_airing/`)
  - Descubre, para cada área configurada: los contactos de ventana (por
    `device_class`), los sensores de temperatura (promediados y, en su
    defecto, el `current_temperature` del climatizador) y las entidades
    `climate`.
  - Calcula la diferencia interior/exterior y una **tendencia** de la
    temperatura interior (sustituye al ayudante Derivada creado a mano).
  - Guarda su propio **estado persistente** (alerta enviada, climatización
    memorizada) — no hay que crear ayudantes `input_boolean`.
  - **Actúa** sobre la climatización (la apaga tras una apertura
    suficientemente larga y la restablece al cerrar).
  - **Avisa** mediante eventos `window_airing_alert` (`type: airing | rain | season`),
    sin duplicados: solo en el cambio de estado.
  - Expone entidades: sensor de diferencia, sensor de media interior y los
    sensores binarios *Airing no longer useful* (ya no conviene ventilar),
    *Open while raining* (abierto con lluvia) y *Temperature rising*
    (temperatura en aumento). Los dos sensores de alerta indican **qué
    ventanas** están afectadas (véase *¿Qué ventana?*).
  - Enumera las entidades de las que depende cada habitación (véase
    *Entidades vigiladas* más abajo).
- **Blueprint de notificación** (incluido, aparece bajo «Window Airing»)
  - Escucha los eventos y los envía a su servicio `notify.*`, con horas de
    silencio opcionales. Una sola instancia para toda la casa.

Esta separación deja la política del usuario (a quién avisar, cómo y cuándo)
fuera de la integración.

## Instalación

1. HACS → repositorio personalizado → este repositorio, tipo *Integration*.
   Instale y reinicie. Este botón abre directamente el repositorio: [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Elwinmage&repository=ha-window-airing&category=integration)
2. Configuración → Dispositivos y servicios → **Añadir integración** →
   *Window Airing*. Elija una habitación y el sensor exterior. Repita para
   cada habitación.
3. Ajuste cada habitación en **Configurar** (opciones): umbral, retardo de
   apertura, tendencia, climatización, lluvia y sustituciones (*Override*).
4. Opcional: **Añadir integración** → *Window Airing* →
   *The house (winter mode)* para disponer del modo invierno (véase
   *Modo invierno* más abajo).
5. Configuración → Automatizaciones → **Crear a partir de un plano** →
   *Surveillance fenêtre — Notifications*. Indique su servicio de
   notificación (y las horas de silencio).

## Modo invierno

La entrada opcional **casa** es única y común a todas las habitaciones. Añade
un interruptor `Winter mode`. Sin ella, las habitaciones conservan el
comportamiento descrito más arriba.

| | Verano | Invierno |
|---|---|---|
| Alerta de cierre | Diferencia de temperatura y tendencia, tras el retardo de notificación | Solo el tiempo de apertura, por ventana |
| Retardo | `Notify delay` de la habitación | `Maximum open time in winter` de la casa (10 min) |
| Recordatorios | Ninguno | Cada 10 min, 3 como máximo, y después silencio hasta que se cierre la ventana |
| Climatizadores apagados | Todos los que están en marcha | Los que pueden enfriar (`cool` o `heat_cool` en `hvac_modes`) |
| Horas de silencio | Respetadas | Ignoradas |

En invierno, los aparatos que **solo calientan** siguen encendidos. Active
*Winter: also turn off heat-only devices* en las opciones de la habitación para
los radiadores sin detección propia de ventana abierta. Las dos estaciones
siguen necesitando *Manage climate*. La alerta de lluvia no cambia.

### Cambio de estación automático

Elija en la entrada casa los climatizadores que hay que vigilar. Sin ninguno,
el interruptor solo se mueve a mano. Cada cambio automático emite un evento
`season`, que el blueprint notifica.

- **Hacia el invierno**: los climatizadores vigilados han calentado 30 min en
  total durante el día. El tiempo se cuenta una sola vez cuando varios
  calientan a la vez, y vuelve a cero a medianoche.
- **Hacia el verano**: 7 días completos seguidos sin calefacción (`0` lo
  desactiva).
- **Meses**: el invierno automático solo es posible de octubre a marzo, y el
  verano automático de abril a septiembre. Los dos meses de inicio son
  configurables. El interruptor funciona a mano todo el año.
- **Prioridad manual**: después de mover el interruptor a mano, no hay ningún
  cambio automático hasta el día siguiente.

La calefacción se lee en `hvac_action`. Si un climatizador no lo expone, se usa
su estado `heat` en su lugar: eso es solo su modo, así que ese climatizador
cuenta como si calentara siempre que está en `heat`, y la vuelta al verano
puede no producirse nunca.

El sensor de diagnóstico *Heating time today* muestra el contador, con
`heating_now` y `days_without_heating` como atributos. El interruptor tiene los
atributos `source` (`manual` o `auto`) y `changed_at`.

## ¿Qué ventana? (tarjetas y plantillas)

Una alerta se refiere a una habitación, pero lo que hay que cerrar es una
ventana. Además del evento `window_airing_alert`, que desaparece una vez
emitido, las ventanas afectadas se conservan como **estado**:

| Entidad | Atributo | Contiene |
|---|---|---|
| *Airing no longer useful* | `windows` | los contactos que hay que cerrar: todas las ventanas abiertas en verano, las que superan el tiempo máximo en invierno |
| *Open while raining* | `windows` | los contactos abiertos mientras llueve |
| Sensor de la habitación (diferencia, marcado `wa_room`) | `airing_windows`, `rain_windows` | las mismas dos listas, junto a `area_id`, `airing`, `raining` y `windows_open` |

Las listas contienen identificadores de entidad y están vacías cuando la alerta
está apagada. A una tarjeta que dibuja la casa le basta con leer los sensores
de habitación: la tarjeta
[House View](https://github.com/Elwinmage/ha-house-view-component) hace
parpadear en rojo la ventana afectada, con un pictograma de ventana abierta o
de lluvia encima.

<p align="center">
  <img src="../images/anim-aeration.webp" alt="En la tarjeta House View, una ventana que se ha quedado abierta parpadea en rojo bajo un pictograma" width="440">
</p>

*Tarjeta House View, datos de demostración.*

## Entidades vigiladas

Cada habitación muestra las entidades que usa realmente, en dos sitios
alimentados por el mismo resultado de descubrimiento:

- **Sensor de diagnóstico** *Monitored entities* (por ejemplo `sensor.<room>_monitored_entities`) — estado = número de
  entidades distintas utilizadas; atributos `windows`, `indoor_sensors`,
  `climates` (cada uno con un `*_source`: `auto` u `override`),
  `exterior_temp`, `rain_sensor`, `weather` y `excluded` (las entidades del
  área descartadas por el descubrimiento, con el motivo `excluded_entity` o
  `excluded_platform`). Estos atributos no se guardan en el historial.
- **Formulario de opciones** (*Configurar*) — un resumen de solo lectura en la
  parte superior del formulario. Refleja la configuración guardada; guarde
  para ver el efecto de un cambio.

## Notas / por comprobar

- `device_class` del **Shelly BLU DoorWindow**: compruébela en Herramientas
  para desarrolladores → Estados. Ajuste la opción «device_class» si no es
  window/door/opening.
- Si una habitación tiene un sensor de temperatura que no viene al caso, use
  la sustitución de la temperatura interior (un sensor de temperatura o una
  entidad `climate`).
- **¿Sin sonda interior?** Cuando el descubrimiento no encuentra ningún sensor
  de temperatura en la habitación, se usa en su lugar el
  `current_temperature` del climatizador (la fuente aparece como
  *from climate*). Se mide en el aparato, así que puede estar sesgado.
- **¿Sin sonda exterior?** Elija una entidad `weather` (Met.no, por ejemplo)
  como fuente exterior: se usa su atributo `temperature` actual. Se actualiza
  al ritmo del proveedor (más o menos cada hora con Met.no) y es una estimación
  regional, así que la diferencia es menos fina que con una sonda real —
  piense en un umbral algo más alto.
- El `open_delay` condiciona el corte de la climatización; las notificaciones
  usan la entidad *Notify delay*, o el tiempo máximo de apertura en invierno.
- Las horas de apertura se conservan entre reinicios y durante las caídas de
  sensor: un contacto no disponible no reinicia los retardos.
- La lluvia usa el `binary_sensor` de lluvia y/o el estado actual de la
  entidad `weather`. Anticiparse con la previsión (`weather.get_forecasts`) es
  una mejora posible.

## Pruebas

La integración se prueba en una instancia de prueba real de Home Assistant
(`pytest-homeassistant-custom-component`); se exige una cobertura del 100 % de
líneas y de ramas.

```bash
pip install -r requirements-test.txt
pytest                # informe en el terminal, reports/coverage.xml, reports/htmlcov/
pre-commit install    # ejecuta las mismas comprobaciones antes de cada commit
```
