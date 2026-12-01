<p align="center">
  <img src="../../custom_components/window_airing/brand/icon.png" alt="Window Airing" width="128">
</p>

# Window Airing
> <a href="https://elwinmage.github.io/elwintech/pt/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Faz parte do [**ElwinTech**](https://elwinmage.github.io/elwintech/pt/) — toda a casa no Home Assistant, com a sua vista 3D animada: edifício, água, aquário, manutenção e infraestrutura.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-window-airing.svg?style=flat-square&include_prereleases)](https://github.com/Elwinmage/ha-window-airing/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-window-airing.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing/commits/main)
[![Tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/tests.yml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/tests.yml)
[![Validate](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/validate.yml?branch=main&style=flat-square&label=hassfest%20%2B%20HACS)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/validate.yml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Idiomas disponíveis:**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](../fr/README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](../es/README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](../de/README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](../pl/README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](../it/README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](../nl/README.nl.md)

Integração para o Home Assistant que vigia uma **divisão** e avisa quando já
não vale a pena manter uma janela aberta — com, opcionalmente, o corte da
climatização, um alerta de chuva e um modo de inverno baseado num tempo máximo
de abertura. Tudo é descoberto a partir da divisão: só tem de escolher a área
e a fonte comum de temperatura exterior (um sensor, ou uma entidade `weather`
como a Met.no quando não há sonda exterior).

> A interface da integração existe em inglês e em francês. Os nomes das
> entidades e das opções são citados aqui em inglês, tal como aparecem no ecrã.

## Arquitetura

A integração trata do **mecanismo**, um blueprint incluído trata da
**política de notificação**:

- **Integração** (`custom_components/window_airing/`)
  - Descobre, para cada área configurada: os contactos de janela (por
    `device_class`), os sensores de temperatura (em média, recorrendo na sua
    falta ao `current_temperature` do climatizador) e as entidades `climate`.
  - Calcula a diferença interior/exterior e uma **tendência** da temperatura
    interior (substitui o auxiliar Derivada criado à mão).
  - Guarda o seu próprio **estado persistente** (alerta enviado, climatização
    memorizada) — não é preciso criar auxiliares `input_boolean`.
  - **Atua** sobre a climatização (desliga-a após uma abertura
    suficientemente longa, repõe-na ao fechar).
  - **Sinaliza** através de eventos `window_airing_alert` (`type: airing | rain | season`),
    sem duplicados: apenas na mudança de estado.
  - Expõe entidades: sensor da diferença, sensor da média interior e os
    sensores binários *Airing no longer useful* (arejar já não compensa),
    *Open while raining* (aberto com chuva) e *Temperature rising*
    (temperatura a subir). Os dois sensores de alerta dizem **que janelas**
    estão em causa (ver *Que janela?*).
  - Lista as entidades de que cada divisão depende (ver *Entidades vigiadas*
    mais abaixo).
- **Blueprint de notificação** (incluído, aparece em «Window Airing»)
  - Escuta os eventos e encaminha-os para o seu serviço `notify.*`, com horas
    de silêncio opcionais. Uma única instância para toda a casa.

Esta separação mantém a política do utilizador (quem avisar, como e quando)
fora da integração.

## Instalação

1. HACS → repositório personalizado → este repositório, tipo *Integration*.
   Instale e reinicie. Este botão abre diretamente o repositório: [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Elwinmage&repository=ha-window-airing&category=integration)
2. Configuração → Dispositivos & serviços → **Adicionar integração** →
   *Window Airing*. Escolha uma divisão e o sensor exterior. Repita para cada
   divisão.
3. Ajuste cada divisão em **Configurar** (opções): limiar, atraso de
   abertura, tendência, climatização, chuva e substituições (*Override*).
4. Opcional: **Adicionar integração** → *Window Airing* →
   *The house (winter mode)* para ter o modo de inverno (ver *Modo de inverno*
   mais abaixo).
5. Configuração → Automatizações → **Criar a partir de um blueprint** →
   *Surveillance fenêtre — Notifications*. Indique o seu serviço de
   notificação (e as horas de silêncio).

## Modo de inverno

A entrada opcional **casa** é única e comum a todas as divisões. Acrescenta um
interruptor `Winter mode`. Sem ela, as divisões mantêm o comportamento
descrito acima.

| | Verão | Inverno |
|---|---|---|
| Alerta de fecho | Diferença de temperatura e tendência, após o atraso de notificação | Apenas o tempo de abertura, por janela |
| Atraso | `Notify delay` da divisão | `Maximum open time in winter` da casa (10 min) |
| Lembretes | Nenhum | De 10 em 10 min, 3 no máximo, depois silêncio até a janela ser fechada |
| Climatizadores desligados | Todos os que estão a funcionar | Os que conseguem arrefecer (`cool` ou `heat_cool` em `hvac_modes`) |
| Horas de silêncio | Respeitadas | Ignoradas |

No inverno, os aparelhos que **só aquecem** ficam ligados. Ative
*Winter: also turn off heat-only devices* nas opções da divisão para os
radiadores sem deteção própria de janela aberta. As duas estações continuam a
precisar de *Manage climate*. O alerta de chuva não muda.

### Mudança de estação automática

Escolha na entrada casa os climatizadores a vigiar. Sem nenhum, o interruptor
só se move à mão. Cada mudança automática emite um evento `season`, que o
blueprint notifica.

- **Para o inverno**: os climatizadores vigiados aqueceram 30 min no total
  durante o dia. O tempo é contado uma só vez quando vários aquecem em
  simultâneo, e volta a zero à meia-noite.
- **Para o verão**: 7 dias completos seguidos sem aquecimento (`0` desativa-o).
- **Meses**: o inverno automático só é possível de outubro a março, o verão
  automático de abril a setembro. Os dois meses de início são configuráveis.
  O interruptor funciona à mão durante todo o ano.
- **Prioridade ao manual**: depois de mover o interruptor à mão, não há
  nenhuma mudança automática até ao dia seguinte.

O aquecimento é lido em `hvac_action`. Se um climatizador não o expuser, é
usado em vez disso o seu estado `heat`: isso é apenas o seu modo, pelo que um
climatizador assim conta como estando a aquecer sempre que está em `heat`, e o
regresso ao verão pode nunca ser desencadeado.

O sensor de diagnóstico *Heating time today* mostra o contador, com
`heating_now` e `days_without_heating` como atributos. O interruptor tem os
atributos `source` (`manual` ou `auto`) e `changed_at`.

## Que janela? (cartões e modelos)

Um alerta diz respeito a uma divisão, mas o que é preciso fechar é uma janela.
Além do evento `window_airing_alert`, que desaparece depois de emitido, as
janelas em causa são mantidas como **estado**:

| Entidade | Atributo | Contém |
|---|---|---|
| *Airing no longer useful* | `windows` | os contactos a fechar: todas as janelas abertas no verão, as que estão abertas para lá do tempo máximo no inverno |
| *Open while raining* | `windows` | os contactos abertos enquanto chove |
| Sensor da divisão (diferença, marcado `wa_room`) | `airing_windows`, `rain_windows` | as mesmas duas listas, ao lado de `area_id`, `airing`, `raining` e `windows_open` |

As listas contêm identificadores de entidade e ficam vazias quando o alerta
está desligado. A um cartão que desenha a casa basta ler os sensores de
divisão: o cartão
[House View](https://github.com/Elwinmage/ha-house-view-component) faz piscar
a vermelho a janela em causa, com um pictograma de janela aberta ou de chuva
por cima.

<p align="center">
  <img src="../images/anim-aeration.webp" alt="No cartão House View, uma janela que ficou aberta pisca a vermelho sob um pictograma" width="440">
</p>

*Cartão House View, dados de demonstração.*

## Entidades vigiadas

Cada divisão mostra as entidades que realmente utiliza, em dois sítios
alimentados pelo mesmo resultado da descoberta:

- **Sensor de diagnóstico** *Monitored entities* (por exemplo `sensor.<room>_monitored_entities`) — estado = número de
  entidades distintas utilizadas; atributos `windows`, `indoor_sensors`,
  `climates` (cada um com um `*_source`: `auto` ou `override`),
  `exterior_temp`, `rain_sensor`, `weather` e `excluded` (as entidades da área
  rejeitadas pela descoberta, com o motivo `excluded_entity` ou
  `excluded_platform`). Estes atributos não são gravados no histórico.
- **Formulário de opções** (*Configurar*) — um resumo só de leitura no topo do
  formulário. Reflete a configuração guardada; guarde para ver o efeito de
  uma alteração.

## Notas / a verificar

- `device_class` do **Shelly BLU DoorWindow**: verifique-a em Ferramentas de
  programador → Estados. Ajuste a opção «device_class» se não for
  window/door/opening.
- Se uma divisão tiver um sensor de temperatura que não vem ao caso, use a
  substituição da temperatura interior (um sensor de temperatura ou uma
  entidade `climate`).
- **Sem sonda interior?** Quando a descoberta não encontra nenhum sensor de
  temperatura na divisão, é usado em vez disso o `current_temperature` do
  climatizador (fonte indicada como *from climate*). É medido no aparelho,
  pelo que pode estar enviesado.
- **Sem sonda exterior?** Escolha uma entidade `weather` (por exemplo a Met.no)
  como fonte exterior: é usado o seu atributo `temperature` atual. É
  atualizado ao ritmo do fornecedor (cerca de uma vez por hora na Met.no) e é
  uma estimativa regional, pelo que a diferença é mais grosseira do que com
  uma sonda verdadeira — considere um limiar um pouco mais alto.
- O `open_delay` condiciona o corte da climatização; as notificações usam a
  entidade *Notify delay*, ou o tempo máximo de abertura no inverno.
- As horas de abertura são mantidas entre reinícios e durante as falhas de
  sensor: um contacto indisponível não faz recomeçar os atrasos.
- A chuva usa o `binary_sensor` de chuva e/ou o estado atual da entidade
  `weather`. A antecipação pelas previsões (`weather.get_forecasts`) é um
  acrescento possível.

## Testes

A integração é testada numa verdadeira instância de teste do Home Assistant
(`pytest-homeassistant-custom-component`); é exigida uma cobertura de 100 % de
linhas e de ramos.

```bash
pip install -r requirements-test.txt
pytest                # relatório no terminal, reports/coverage.xml, reports/htmlcov/
pre-commit install    # executa as mesmas verificações antes de cada commit
```
