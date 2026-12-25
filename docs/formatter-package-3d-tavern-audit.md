Да, конечно. Извини — нужно было сразу выдать отчёт в сообщении. Ниже привожу его целиком, с таблицами и техническими деталями. Файл можно не открывать.

# **Tavern Package 3D Analysis**

**Полный архитектурный и технический аудит UTF-8-миграции диалогов таверны**

**Repository:** `knightofflamingsword-beep/pirates-archlinux`\
**Baseline:** [`e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`](https://github.com/knightofflamingsword-beep/pirates-archlinux/commit/e5c2cc66c9fa67a8c6df719efb137b207a1d45a5?utm_source=chatgpt.com)\
**Primary file:** `src/town/Tavern.cpp`\
**Scope:** read-only source audit; Russian UTF-8 migration design for Formatter Package 3D.

## **0. Итог аудита**

На закреплённом baseline `e5c2cc6` в `Tavern.cpp::VisitTavern` подтверждены **84 прямые операции форматтера: 55&#x20;**`SetText`**&#x20;и 29&#x20;**`AppendText`. Числа и исходная построчная карта из `docs/formatter-package-3-inventory.md` совпадают с текущим `Tavern.cpp`.

Документ инвентаризации, однако, указывает другой собственный baseline — `d25baaae555ede05294f90f3c19cca7d2d2b918a`. Поэтому он использован как исходная карта, а не как доказательство состояния текущего `main`. Его предупреждение остаётся в силе: группировка `SetText → AppendText` в документе лексическая и не заменяет анализ потока управления.

**Ключевой архитектурный вывод:** Package 3D нельзя безопасно реализовать как механическую замену 84 вызовов. Реальные цепочки пересекают четыре внешних производителя текста:

1. `EventLog.cpp::DescribeLogEvent()` — append-only продолжение вступительной реплики.
2. `Missions.cpp::DescribeNearbyDeliveryMission()` — append-only слух бармена, причём в отдельных случаях helper создаёт корабль и меняет состояние миссии.
3. `TownGossip.cpp::CommentAboutDaughterOrUpgradeOrGoods()` — helper, который при успехе **делает новый&#x20;**`SetText`**&#x20;и заменяет** префикс бармена.
4. `Missions.cpp::CreateRaymondoQuest()` — после согласия на семейные новости заменяет предложение собственной многофразовой сводкой и создаёт/обновляет квест.

Отдельно обнаружена неразрешённая неоднозначность контракта сохранённых `DeliveryMission`: ветка `MT_NationAttacksTown` передаёт `delivery.ship` в `@NATIONALITY`, после чего общий postlude использует положительное значение того же поля как индекс корабля для `SF_Rumoured`. Проверенная текущая ветка не доказывает исторический смысл поля для такой записи; активный producer записей этого типа в `g_deliveryMissions` не установлен. Это не подтверждённый OOB. Полный provenance-разбор приведён в §6.3.

В отчёте приведена полная таблица 84 прямых операций, логические состояния диалога, межпроцедурные цепочки, производители аргументов, типы токенов, игровые эффекты, открытые вопросы и production-linked тестовая матрица. Implementation assignment намеренно не включён: общий аналитический этап проекта не закрыт.

**Проверки:** выполнен статический анализ исходников на указанном commit. Игра не запускалась, тестовый стенд не собирался, runtime/visual parity не подтверждён. Во время исходного аудита не изменялись исходники, тесты, ресурсы, CMake или runtime behavior. Канонический отчёт добавляется отдельно в этом Markdown-only обновлении.

## **1. Методика и границы**

### **1.1 Зафиксированный набор источников**

Все относящиеся к выводам ссылки в этом документе относятся к одному commit `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.

Проверены, в частности:

- `src/town/Tavern.cpp`, `src/town/Tavern.h`;
- `docs/formatter-package-3-inventory.md`;
- `localization/ru/text.ini`;
- `src/core/TextFormat.h/.cpp`, `src/core/Utf8FormatName.h/.cpp`;
- `src/game/EventLog.cpp`, `src/game/GameTypes.h`, `src/game/GameGlobals.h/.cpp`;
- `src/game/NameTables.cpp`, `src/game/Utf8Names.h/.cpp`, `src/core/Utf8NamesCodec.h`;
- `src/game/ShipSpawn.cpp`, `src/game/MonthlyUpdate.cpp`;
- `src/quest/Missions.cpp`, `src/quest/DeliveryMissions.cpp`;
- `src/town/TownGossip.cpp/.h`;
- `src/duel/Duel.h/.cpp`, `src/game/Challenge.cpp/.h`.

### **1.2 Что подтверждается статически**

Подтверждаются точные количества вызовов, аргументные выражения, ветви `if/switch`, место вызова helper-функций, порядок `WordWrap`/показа окон, прямые изменения известных game-state полей и типы токенов в `text.ini`.

Статический анализ **не доказывает**, что каждая ветка достижима в реальном сохранении, что все инварианты миссий выполняются или что визуальный layout совпадает после UTF-8-перехода. В частности, для массива `g_deliveryMissions` не выполнено runtime-наблюдение за каждой разновидностью заполненной записи; поэтому обнаруженный типовой конфликт `MT_NationAttacksTown` ниже отмечен как обязательный blocker с точной проверкой происхождения записи.

## **2. Карта VisitTavern: диалоговые подсистемы и состояния**

`VisitTavern(int cityIndex)` — один долгоживущий scene loop, а не набор независимых сообщений. Входные и накопленные флаги, состояние города, миссии, event log, случайные числа и результаты предыдущих разговоров влияют на доступные варианты и их порядок.

### **2.1 Вход и ранний отказ (Tavern.cpp:230–258)**

**Условия входа:** вызов при посещении города; берутся нация последнего города для звуков и `cityIndex` для сцены/состояния текущего города.

**Действия до первого текста:** `StartTavernSounds`, очистка `g_townSceneDialogText`, установка `g_townSceneTextPending`, `BeginTownScene`, начальная анимация и сброс координат курсора.

**Ранний Modern-отказ:** если включён `g_bPirateHavenRelations`, город пиратский и благосклонность игрока ниже `HAVEN_HOSTILE_FAVOR_BELOW`, текст `g_textPirateHunter` выводится, оборачивается `WordWrap(48,0)`, показывается через `ShowTavernBox`, затем сцена и звуки закрываются, выполнение возвращается без основного цикла.

`g_textPirateHunter` объявлен в `Challenge.h`, определён как статическая ASCII-строка в `Challenge.cpp`. В ней нет `@`-токенов. Это token-free literal, не dynamic template.

### **2.2 Основной цикл и вступление (Tavern.cpp:260–338)**

В каждой итерации:

1. `SortTopPirates()`, idle-анимация и освещение.
2. Создаются click regions для четырёх персонажей и двери.
3. Вычисляется последний значимый event log entry: `eventIndex = g_logEventCount - 1`; если последний event — `LE_PlayerVisitedCity`, индекс уменьшается на один.
4. Выбирается вступительный текст.
5. К нему добавляется одна из двух финальных строк: «inquiries completed» или «who would you like to talk to».
6. `WordWrap(56,0)` и `ChooseTavernPerson(command)` возвращают команду выбора.

`format` выбирается по двум независимым признакам: английский ли язык и относится ли event к диапазону player events. Поэтому у него четыре варианта. Во всех форматах есть `@CITYNAME`; фактический аргумент один — `g_cityNames[cityIndex]`. Это не заранее раскрытая строка: `format` остаётся исходным шаблоном, его нужно передать в токеновый UTF-8 formatter.

Если event отсутствует, используется отдельный `SetText` с тем же `@CITYNAME`. Если event есть, после `SetText(format, city)` вызывается `DescribeLogEvent(eventIndex)`, который добавляет event-фразу к текущему буферу. В зависимости от настроек event log helper может напрямую вставить `"- "` и `"\n"` через `strcat(g_strBuffer, ...)`. Для English после helper ещё добавляется `"! "`. Только после этого добавляется одна из двух финальных строк и выполняется wrap/выбор персонажа.

**Предусловие:** код обращается к `g_eventLog[eventIndex].type` до проверки `eventIndex == -1`. Поэтому корректность пути при `g_logEventCount == 0` зависит от внешнего инварианта «event log не пуст на входе». Это не следует менять в рамках текстовой миграции, но test fixture должен задавать валидное состояние event log.

### **2.3 Бармен: городские слухи, миссии и розыск (Tavern.cpp:339–814)**

#### **Вход**

Ветка активируется выбором `TS_Bartender`, если бит `TP_Bartender` ещё не установлен. После начала разговора есть два пути:

- `CF_HasAnnoyingCaptainInTavern`: бармен отказывается говорить, выводится отдельное сообщение; ветка не устанавливает `TP_Bartender`.
- Обычный путь: устанавливается `TP_Bartender`, создаётся префикс `"The bartender motions you over, "` и далее выбирается gossip/delivery.

#### **Первичная реплика**

Случайная проверка `rand()%3` определяет, будет ли вызван `DescribeNearbyDeliveryMission`. Если helper не выдал пригодный результат/корабль, вызывается `CommentAboutDaughterOrUpgradeOrGoods` — при необходимости дважды из-за `||`. Этот helper может установить собственный текст, тем самым заменить начальный префикс. Если оба вызова возвращают false, в исходный префикс добавляется одна из пяти ветвей `remark`.

#### **Ветка обнаруженного злодея**

Затем находится ближайшая миссия типа `BMT_HuntPerson` либо `BMT_VillainRoaming`. Ветка «villain here» зависит от состояния корабля (dock/current city) и параметров `Mission`. По типу злодея строится один из трёх вариантов:

- evil villain: `EVILNAME`;
- criminal: `NPCADJECTIVE`, `CHAR`, `NPCNAME`;
- top pirate: `TOP10`.

К реплике добавляются два варианта выбора. `TAVERN_CHOICE_CONFRONT_VILLAIN = 0` означает согласие на конфронтацию. `SetMessagePicture`, `WordWrap(48,0)` и `ShowTavernBox` должны оставаться в том же порядке.

При согласии формируются `DuelOptions`: `text0` — начальная реплика; `text2` — текст при проигрыше; `text1` зависит от подробного типа миссии. Для criminal branch текст включает issuing city, reward, возможность подарка (`RAREPROP1`/`RAREPROP2`) и пару вариантов выбора; для Raymondo — сведения о родственнике и карте; для Montalban — текст о фрагменте карты.

`DuelOptions::text0/text1/text2` в `Duel.h` — объекты `String`, а не указатели на `g_strBuffer`. Присваивание `options.textN = g_strBuffer` создаёт собственную строковую копию. Поэтому после присваивания последующая запись в глобальный буфер не должна менять уже сохранённые дуэльные реплики. При UTF-8-пути необходимо столь же явно скопировать owning UTF-8-текст в owning storage до передачи в `Duel`.

**Результаты:** на успешном исходе обновляются лог миссии, награда/предметы, favor, карты, состояние родственника/дочери, романтический прогресс, корабль злодея и сама миссия. На неуспешном исходе снижается morale, создаётся текст заключения, проходит тюремный переход и миссия/корабль закрываются. Не переносить текстовые цепочки отдельно от этого кода.

#### **Слухи о пути злодея**

Если корабль злодея не пристыкован в городе, но миссия подходит по условиям, строятся отдельные группы реплик:

- злодей направляется в посещаемый город;
- злодей был в городе отправления, но уже ушёл;
- злодей находится неподалёку и не пристыкован;
- злодей пристыкован в городе назначения.

Для каждой группы есть отдельные варианты `EVILNAME`, `NPCNAME`/`NPCADJECTIVE`, `TOP10`. Различаются порядок токенов и аргументов, наличие `CHAR` и количество названий городов. Эти варианты не следует сводить к одному шаблону с универсальным набором аргументов без явной проверки сигнатуры.

После каждой такой реплики добавляется acknowledgment, выполняется `WordWrap(48,0)`, устанавливается picture и вызывается `ShowTavernBox`. Только после показа сообщения обновляется event log, quest info и вызывается `ShowVillainQuestSummary` либо `ShowShipRouteOnMap`.

Это границы уже потреблённого текста: последующие quest summary и map route — отдельные фазы UI, а не append к предыдущей реплике.

### **2.4 Бармен: межпроцедурные producers (Missions.cpp / TownGossip.cpp)**

`DescribeNearbyDeliveryMission()` — append-only producer: он пишет в буфер, созданный вызывающим `SetText`, и возвращает индекс delivery mission. Для некоторых типов миссий при `delivery.ship == -1` он запускает `LaunchDeliveryShip()` и тем самым создаёт корабль, присваивает ему нацию и сохраняет индекс в delivery record. В конце helper помечает ship `SF_Rumoured`, если индекс положительный. Это игровая логика, а не чистая функция форматирования.

`CommentAboutDaughterOrUpgradeOrGoods()` не является append-only:

- goods: выбирает `good` и `bestCity`, выбирает один из нескольких `format` и вызывает `SetText`, заменяя префикс бармена;
- upgrade: новый `SetText` с `@CITYNAME/@UPGRADE`, затем `AppendText` с `@UPGRADED`;
- daughter: один из четырёх самостоятельных `SetText`-вариантов с учётом текущего города и уже начатого знакомства.

Если helper возвращает true, вызывающий код может сделать `strcat(g_strBuffer,"\n")`. Если helper дважды не сработал, вызывающий добавляет `remark` к исходному префиксу. При UTF-8-ошибке нельзя просто повторить вызов helper: его ветви вызывают RNG и читают/выбирают состояние. Следует выполнить producer один раз, зафиксировать typed result и форматировать его один раз; либо сразу выбрать целую legacy chain как fallback.

### **2.5 Бармен: результаты миссии после дуэли и дочь (Tavern.cpp:525–603)**

Тексты исхода миссии — отдельные сообщения, построенные до/после выполнения `Duel`. На победе над Mendoza строится цепочка 553 → 555 → 560: вводная фраза, ранг и имя игрока, город, затем wrap в три строки и выполнение анимации/обновления состояния найденной дочери. На проигрыше строится отдельное сообщение о тюрьме (587), wrap в три строки и переход в prison scene.

Не соединять эти варианты в одну длинную последовательность: между ними располагаются результаты дуэли, игровые side effects и выходы из scene. Строки в `DuelOptions` — независимые snapshots; текст дочери и тюрьмы — отдельные буферные публикации.

### **2.6 Бармен: промежуточные окна и финал (Tavern.cpp:641–814)**

Для delivery route и villain gossip `ShowTavernBox` показывается до обновления журнала/quest summary/карты. При наличии `deliveryShip > 0` после первичного окна открывается маршрут корабля. В конце ветки бармена задаётся `SCENE_BOX_WAIT_ANIMATION`, при необходимости проигрывается анимация выхода, глобальный буфер очищается, показывается timed wait-box, звуки останавливаются, а `animation` меняется на `TAVERN_ANIM_AFTER_BARTENDER`.

**Граница:** нельзя задержать публикацию текста до конца всей ветки или повторно показать его после `ShowTavernBox`. Точное место wrap и окна — часть поведения.

### **2.7 Барменша: охрана, повышение, слухи и карта (Tavern.cpp:815–1155)**

#### **Captain-in-tavern**

Если у города `CF_HasAnnoyingCaptainInTavern`, появляется отдельное сообщение и два ответа: `TAVERN_CHOICE_APOLOGISE = 0`, `TAVERN_CHOICE_CHALLENGE_CAPTAIN = 1`. При выборе второго варианта перед дуэлью очищается `g_strBuffer` и показывается отдельная wait-box-анимация; в `DuelOptions` передаётся текстовая метка `"Annoying Captain"`. При победе очищается `CF_HasAnnoyingCaptainInTavern`, показывается admiration-реплика, добавляются рекруты и ставится `TAVERN_RECRUITS_WAITING`. При проигрыше переход идёт к `leaveTavern`. При извинении сцена остаётся в tavern без этой победной последовательности.

#### **Обычные слухи барменши**

Если не найден быстрый quest summary, выполняется `do/while` цикл: очищается `g_strBuffer`, случайно выбирается одна из `BARMAID_RUMOUR_COUNT` категорий, а цикл повторяется, пока одна ветвь не создаст непустой текст.

Подсистемы:

- **promotion:** при `CF_PromotedThisVisit` один из двух вариантов: Letter of Marque (имя + `NATIONALITY` + продолжение) или обычное повышение (имя + `RANK` + ответ игрока). Флаг promotion очищается после текста;
- **specialist:** поиск соседнего smuggler ship; текст строится с `SPEC` и `SHIPNAME`, дополняется нацией, типом корабля и городом. Выбранный корабль помечается `SF_HasSpecialist | SF_Rumoured | SF_TippedOff`, скорость ставится в 0, добавляется event log entry;
- **notoriety:** сравниваются `topPirateOrdinalNoticed` и текущий ordinal; при новом рекорде строится текст и обновляется заметившее состояние;
- **treasure fleet:** текст и acknowledgment входят в один `SetText`; создаётся log event, все корабли treasure fleet помечаются `SF_Rumoured`;
- **top pirate:** при необходимости создаётся ship, он получает owner/stock/flags, удаляются случайные upgrades; создаётся villain quest и выбирается `specialMove`; затем строится текст о пирате и золоте, помечаются флаги знания города;
- **bounty:** по минимальному favor среди европейских наций строится `NATIONALITY + NUM`;
- **quiet:** короткая статическая реплика;
- **rich ship:** выбирается корабль с высоким золотым запасом, золото поднимается до минимального порога, текст `SHIPNAME/CITYNAME/NUM` дополняется `ANATIONALITY/SHIPTYPE`, корабль помечается слухом и его скорость останавливается.

После выбора слух оборачивается `WordWrap(52,0)` и показывается. При `shipToShow >= 0` заново вызывается `GetShipName`, создаётся отдельный маршрутный label через `SetText` и `ShowShipRouteOnMap(g_strBuffer,...)`. Это уже подготовленный route title, не часть предыдущей цепочки. Если есть quest, дополнительно вызывается `ShowVillainQuestSummary`. После этого показывается анимация выхода; буфер очищается и при необходимости показывается timed wait-box.

### **2.8 Рекруты (Tavern.cpp:1156–1219)**

Вход: `g_curRecruitableMen >= TAVERN_MIN_RECRUITS` (значение константы 3). По диапазону `wealthLevel / s_tavernWealthPerBand` выбирается один из четырёх `SetText`-вариантов. В одном сообщении находятся narrative + обе строки ответа. Первые два варианта включают `CITYNAME`; все — два числа: количество предлагаемых men и текущий crew.

`ShowMessageBox` возвращает индекс варианта: `TAVERN_CHOICE_HIRE_RECRUITS = 0` нанимает всех доступных рекрутов, очищает recruitable stock, обновляет crew/cargo allocation и ставит `TAVERN_RECRUITS_JOINED`; любой другой ответ ведёт в отказ и ставит `TAVERN_RECRUITS_DECLINED`. На следующей итерации `TAVERN_RECRUITS_JOINED` переводится в `TAVERN_RECRUITS_ABSENT`. Тексты и индексы ответов должны переноситься совместно.

### **2.9 Таинственный путешественник: карты, товары, новости, родственники (Tavern.cpp:1220–1404)**

#### **Карта сокровищ**

Сначала отмечается `TP_MysteriousTraveler`. Цена карты вычисляется из сложности; при высоком ранге искомого пирата она уменьшается вдвое. Покупка возможна только при достаточном золоте, если карта в городе ещё не продана и у квеста отсутствуют координаты/части карты по предусмотренным условиям, с дополнительной случайной проверкой.

Если координаты отсутствуют, `GiveMapPiece(... MAP_PIECE_START ...)` вызывается до формирования предложения. При корректном quest state строится один из двух самостоятельных текстов (`TOP10 + NUM`): первая часть или дополнительная часть карты. Ответ `TAVERN_CHOICE_BUY = 0` снимает золото, даёт карту и устанавливает `CF_TravelerSoldMap`; отказ может сбросить координаты квеста, если состояние обозначено как missing pieces.

#### **Предложение предмета**

При переходе `travelerOffers` через RNG выбирается item, family news или news. Цена предмета зависит от prosperity, difficulty и `s_tavernItemPriceUnit`; цикл исключает уже имеющиеся advanced items и может принудительно выбрать jewelry.

Если предмет ещё не куплен, формат использует `APROP1`; если уже есть — `APROP2`. В обеих ветвях аргументы включают player name, второе свойство (`PROP3`) и цену. Если золота не хватает, append добавляет только остаток денег. Если хватает, append добавляет баланс с currency marker `\x01` и две опции. После `WordWrap(48,0)` показывается окно. Ответ 0 покупает: добавляет log event, списывает золото, увеличивает `uniqueItems` и количество предмета. Отказ помечает `TP_MysteriousTraveler`.

#### **Новости о городе**

Выбирается случайный город среди тех, где детали ещё неизвестны и место видимо; после ограниченного числа попыток формируется предложение с `CITYNAME` и двумя опциями. Согласие (0) устанавливает `CF_DetailsKnown`, вызывает `ShowMap` и помечает разговор завершённым; отказ ставит decline animation и тот же talk bit. `ShowMap` — промежуточный UI-переход после закрытия диалогового окна, не продолжение текстовой цепочки.

#### **Новости о семье**

Фиксированная строка с 1000 currency marker и двумя опциями выводится первой. При согласии вызывается `CreateRaymondoQuest()`. Этот helper — **новый владелец текста**: он делает `SetText("I believe you have @ARELATIVE...")`, затем несколько `AppendText`, включая `CITYNAME` и, если злодей в пути, `SHIPNAME`; создаёт/находит корабль и mission, добавляет/обновляет villain quest, пишет event log и обновляет quest info. После helper выполняется wrap и ещё одна `ShowTavernBox`, затем summary и списание `s_tavernFamilyNewsPrice`.

Следовательно, нельзя считать family-offer текст и helper-generated quest summary одной append-цепочкой. После согласия helper полностью заменяет offer message. Кроме того, сохранение RNG/side effects внутри `CreateRaymondoQuest()` критично.

### **2.10 Выход из таверны (Tavern.cpp:1405–1428)**

`TC_Leave` задаёт farewell-текст, показывает timed message, останавливает dialog sounds, по Modern пути делает scene fade, затем закрывает town scene, очищает click regions, останавливает tavern sounds и возвращает управление. Есть и другие ветви к `leaveTavern` (например, проигрыш в captain duel), поэтому cleanup label должен остаться структурно тем же.

## **3. Полная карта 84 прямых операций Tavern.cpp**

В таблице ниже каждая прямая операция перечислена отдельной строкой. `—` означает отсутствие `@`-токенов. Аргументы идут в том же порядке, что и в исходнике. Подпись chain обозначает логический контекст, а не утверждение, что соседние строки выполняются на каждом пути.

| №  | Строка | Операция   | Формат / токены → аргументы                                                                                         | Цепочка / потребитель                                                                      |
| -- | ------ | ---------- | ------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| 1  | 251    | SetText    | `g_textPirateHunter` — token-free static literal                                                                    | Ранний pirate-haven отказ → wrap 48 → ShowTavernBox → return                               |
| 2  | 292    | SetText    | `@CITYNAME` → `g_cityNames[cityIndex]`                                                                              | Вступление, когда нет подходящего event → финальная фраза → wrap/ChooseTavernPerson        |
| 3  | 315    | SetText    | dynamic `format` (`@CITYNAME`) → `g_cityNames[cityIndex]`                                                           | Вступление перед `DescribeLogEvent`                                                        |
| 4  | 325    | AppendText | `Your inquiries here are completed` —                                                                               | Альтернатива последней строке вступления                                                   |
| 5  | 327    | AppendText | `Who would you like to talk to` —                                                                                   | Альтернатива последней строке вступления                                                   |
| 6  | 344    | SetText    | Отказ бармена, без токенов                                                                                          | Guard-ветка → wrap 40 → ShowTavernBox                                                      |
| 7  | 352    | SetText    | Префикс `The bartender motions you over` —                                                                          | Начальная цепочка бармена; может быть дополнена delivery/remark или заменена gossip helper |
| 8  | 382    | AppendText | dynamic `remark`, без токенов                                                                                       | Добавляет один из пяти статических city remarks к префиксу 352                             |
| 9  | 402    | SetText    | `@EVILNAME` → `g_evilNames[villain - V_Mendoza]`                                                                    | Villain-here evil variant; затем options 420                                               |
| 10 | 407    | SetText    | `@NPCADJECTIVE @CHAR @NPCNAME` → `villain-V_Chatterly`, char(`mission % 26 + 'A'`), `g_criminalNames[...]`          | Villain-here criminal variant; затем options 420                                           |
| 11 | 415    | SetText    | `@TOP10` → `g_topPirateNames[villain]`                                                                              | Villain-here top-pirate variant; затем options 420                                         |
| 12 | 420    | AppendText | Yes/No options —                                                                                                    | Завершает villain confrontation prompt → `ShowTavernBox`; choice 0 confront                |
| 13 | 430    | SetText    | `@PCNAME` → `g_playerName`                                                                                          | `DuelOptions.text0`; копируется в owning String                                            |
| 14 | 435    | SetText    | Lose/guard text —                                                                                                   | Начало `DuelOptions.text2`                                                                 |
| 15 | 437    | AppendText | Continuation of lose text —                                                                                         | Завершает `DuelOptions.text2`                                                              |
| 16 | 443    | SetText    | Criminal surrender opening —                                                                                        | Начало `DuelOptions.text1` для apprehend branch                                            |
| 17 | 444    | AppendText | `@CITYNAME` → `g_cityNames[issuingCity]`                                                                            | Продолжение surrender text                                                                 |
| 18 | 451    | AppendText | `@NUM` → `mission.reward`                                                                                           | Reward sentence, currency marker следует после числа                                       |
| 19 | 455    | AppendText | `@RAREPROP1` → `item`                                                                                               | Условная rare-property offer, если предмет отсутствует                                     |
| 20 | 460    | AppendText | `@RAREPROP2` → `item`                                                                                               | Альтернатива rare-property offer, если предмет уже имеется                                 |
| 21 | 465    | AppendText | Trial / accept-gift choices —                                                                                       | Две опции криминального квеста                                                             |
| 22 | 468    | AppendText | `@NUM` → `mission.reward`                                                                                           | Альтернативный reward текст, когда rare gift не предлагается                               |
| 23 | 480    | SetText    | Raymondo surrender opening —                                                                                        | Начало `DuelOptions.text1` для defeat Raymondo                                             |
| 24 | 482    | AppendText | `@RELATIVE` → `g_player.nRelativesFound`                                                                            | Фраза о родственнике                                                                       |
| 25 | 485    | AppendText | Map fragment —                                                                                                      | Завершение Raymondo reward text                                                            |
| 26 | 492    | SetText    | Montalban map opening —                                                                                             | Начало `DuelOptions.text1` для defeat Montalban                                            |
| 27 | 494    | AppendText | Map fragment continuation —                                                                                         | Завершение Montalban reward text                                                           |
| 28 | 511    | SetText    | `@EVILNAME` → `g_evilNames[villainHere - V_Mendoza]`                                                                | Duel opponent label                                                                        |
| 29 | 513    | SetText    | `@CHAR @NPCNAME` → char letter, `g_criminalNames[...]`                                                              | Duel opponent label, criminal branch                                                       |
| 30 | 518    | SetText    | `@TOP10` → `g_topPirateNames[villainHere]`                                                                          | Duel opponent label, pirate branch                                                         |
| 31 | 522    | SetText    | `Mendoza` —                                                                                                         | Fallback opponent label if no quest index                                                  |
| 32 | 553    | SetText    | Daughter hostage intro —                                                                                            | Отдельная победная реплика после Mendoza; позже wrap three lines                           |
| 33 | 555    | AppendText | `@RANK @PCNAME` → unsigned rank, `g_playerName`                                                                     | Продолжение daughter message                                                               |
| 34 | 560    | AppendText | `@CITYNAME` → `g_cityNames[daughterCity]`                                                                           | Завершает daughter message перед scene/state update                                        |
| 35 | 587    | SetText    | `@CITYNAME` → `g_cityNames[cityIndex]`                                                                              | Отдельный arrest/prison текст после проигрыша                                              |
| 36 | 616    | SetText    | `@EVILNAME @CITYNAME @NUM` → evil name, starting city, daysAgo                                                      | Villain en route to visited city                                                           |
| 37 | 623    | SetText    | `@NPCADJECTIVE @CHAR @NPCNAME @CITYNAME @NUM` → adjective index, char letter, criminal name, starting city, daysAgo | En-route criminal variant                                                                  |
| 38 | 633    | SetText    | `@TOP10 @CITYNAME @NUM` → top-pirate name, starting city, daysAgo                                                   | En-route pirate variant                                                                    |
| 39 | 640    | AppendText | Acknowledgement —                                                                                                   | Завершает одну из строк 616/623/633 перед wrap/show                                        |
| 40 | 663    | SetText    | `@EVILNAME @NUM @CITYNAME` → evil name, daysAgo, destination city                                                   | Villain left starting city                                                                 |
| 41 | 670    | SetText    | `@NPCADJECTIVE @NPCNAME @NUM @CITYNAME` → adjective index, criminal name, daysAgo, destination city                 | Criminal left-city variant; здесь `CHAR` отсутствует                                       |
| 42 | 679    | SetText    | `@TOP10 @NUM @CITYNAME` → top-pirate name, daysAgo, destination city                                                | Pirate left-city variant                                                                   |
| 43 | 686    | AppendText | Acknowledgement —                                                                                                   | Завершает строки 663/670/679                                                               |
| 44 | 712    | SetText    | `@EVILNAME @CITYNAME @CITYNAME` → evil name, start city, destination city                                           | Nearby undocked villain                                                                    |
| 45 | 720    | SetText    | `@NPCADJECTIVE @NPCNAME @CITYNAME @CITYNAME` → adjective index, criminal name, start city, destination city         | Nearby undocked criminal                                                                   |
| 46 | 730    | SetText    | `@TOP10 @CITYNAME @CITYNAME` → pirate name, start city, destination city                                            | Nearby undocked top pirate                                                                 |
| 47 | 741    | SetText    | `@EVILNAME @CITYNAME` → evil name, destination city                                                                 | Docked villain / hideout                                                                   |
| 48 | 748    | SetText    | `@NPCADJECTIVE @NPCNAME @CITYNAME` → adjective index, criminal name, destination city                               | Docked criminal                                                                            |
| 49 | 756    | SetText    | `@TOP10 @CITYNAME` → pirate name, destination city                                                                  | Docked top pirate                                                                          |
| 50 | 764    | AppendText | Acknowledgement —                                                                                                   | Завершает одну из ветвей 712–756 перед wrap/show                                           |
| 51 | 822    | SetText    | Captain/guard warning —                                                                                             | Вход в barmaid guard conversation                                                          |
| 52 | 824    | AppendText | Apologise / challenge options —                                                                                     | Закрывает guard prompt; indexes 0 and 1                                                    |
| 53 | 839    | SetText    | `Annoying Captain` —                                                                                                | Duel opponent label, отдельный текстовый snapshot                                          |
| 54 | 861    | SetText    | Admiration / recruit notification —                                                                                 | После победы над guard captain → wrap/show                                                 |
| 55 | 886    | SetText    | `@PCNAME @NATIONALITY` → player name, `stats.nation`                                                                | Letter of Marque promotion branch                                                          |
| 56 | 890    | AppendText | Promotion continuation —                                                                                            | Завершает Letter of Marque branch                                                          |
| 57 | 893    | SetText    | `@PCNAME @RANK` → player name, unsigned promotion rank                                                              | Ordinary promotion branch                                                                  |
| 58 | 897    | AppendText | Player modest reply —                                                                                               | Завершает ordinary promotion branch                                                        |
| 59 | 923    | SetText    | `@SPEC @SHIPNAME` → specialist index, `g_sTmpShipName`                                                              | Specialist-on-ship rumour                                                                  |
| 60 | 927    | AppendText | `@ANATIONALITY @SHIPTYPE @CITYNAME` → ship nation, ship type, destination city                                      | Продолжение specialist rumour                                                              |
| 61 | 939    | SetText    | `@PCNAME @ORDINAL` → player name, top-pirate ordinal                                                                | Notoriety rumour                                                                           |
| 62 | 943    | AppendText | Reply —                                                                                                             | Завершает notoriety rumour                                                                 |
| 63 | 954    | SetText    | `@CITYNAME` → treasure fleet city                                                                                   | Полная treasure fleet реплика с acknowledgment внутри одного format                        |
| 64 | 1035   | SetText    | `@TOP10 @ORDINAL @CITYNAME @CITYNAME` → pirate name, ordinal, base city, nearby city                                | Новый top-pirate quest rumour                                                              |
| 65 | 1040   | AppendText | `@NUM` → rounded ship gold                                                                                          | Продолжение top-pirate rumour                                                              |
| 66 | 1067   | SetText    | `@NATIONALITY @NUM` → bounty nation, `-leastFavor`                                                                  | Bounty rumour                                                                              |
| 67 | 1078   | SetText    | Quiet tavern text —                                                                                                 | Quiet rumour                                                                               |
| 68 | 1106   | SetText    | `@SHIPNAME @CITYNAME @NUM` → `g_sTmpShipName`, destination city, rounded gold                                       | Rich vessel rumour                                                                         |
| 69 | 1110   | AppendText | `@ANATIONALITY @SHIPTYPE` → ship nation, ship type                                                                  | Continuation of rich vessel rumour                                                         |
| 70 | 1131   | SetText    | `@NATIONALITY @SHIPTYPE @CITYNAME` → ship nation, type, destination city name                                       | Standalone route-map label; `ShowShipRouteOnMap` consumes already-formatted text           |
| 71 | 1162   | SetText    | `@CITYNAME @NUM @NUM` → city, recruit count, current crew                                                           | Recruit offer; lowest wealth band                                                          |
| 72 | 1168   | SetText    | `@CITYNAME @NUM @NUM` → city, recruit count, current crew                                                           | Recruit offer; second wealth band                                                          |
| 73 | 1174   | SetText    | `@NUM @NUM` → recruit count, current crew                                                                           | Recruit offer; third wealth band                                                           |
| 74 | 1180   | SetText    | `@NUM @NUM` → recruit count, current crew                                                                           | Recruit offer; highest wealth band                                                         |
| 75 | 1240   | SetText    | `@TOP10 @NUM` → buried-treasure pirate name, map price                                                              | Initial map-piece offer                                                                    |
| 76 | 1245   | SetText    | `@TOP10 @NUM` → pirate name, map price                                                                              | Additional map-piece offer                                                                 |
| 77 | 1302   | SetText    | `@APROP1 @PCNAME @PROP3 @NUM` → item index, player name, same item index, cost                                      | First-time special-item offer                                                              |
| 78 | 1306   | SetText    | `@APROP2 @PCNAME @PROP3 @NUM` → item index, player name, same item index, cost                                      | Duplicate/upgrade special-item offer                                                       |
| 79 | 1311   | AppendText | `@NUM` → current gold balance                                                                                       | Unaffordable-item branch; no buy/decline options appended                                  |
| 80 | 1314   | AppendText | `@NUM` → current gold balance + `\x01` currency marker                                                              | Affordable-item branch                                                                     |
| 81 | 1315   | AppendText | Buy / too-expensive options —                                                                                       | Completes affordable-item branch; choice 0 buy                                             |
| 82 | 1344   | SetText    | `@CITYNAME` → random news city name                                                                                 | News offer, choice lines included in format                                                |
| 83 | 1364   | SetText    | Family-news fixed offer, 1000 + `\x01`, choice lines —                                                              | Family-news first prompt; later replaced by CreateRaymondoQuest result                     |
| 84 | 1412   | SetText    | Farewell literal —                                                                                                  | Leave branch → timed ShowTavernBox → cleanup                                               |

## **4. Реальные цепочки форматирования и буферный контракт**

### **4.1 Важные операции над буфером**

В `Tavern.cpp` найдены следующие прямые действия над `g_strBuffer`:

| Строки | Действие                    | Значение                                                                   |
| ------ | --------------------------- | -------------------------------------------------------------------------- |
| 319    | `strcat(g_strBuffer, "! ")` | Английский event-intro terminator после `DescribeLogEvent`                 |
| 363    | `strcat(g_strBuffer, "\n")` | Завершающий newline после успешного `CommentAboutDaughterOrUpgradeOrGoods` |
| 471    | `strcat(g_strBuffer, "\n")` | Завершающий newline после альтернативного reward текста criminal mission   |
| 808    | `g_strBuffer[0] = '\0'`     | Очистка после bartender dialogue перед timed exit box                      |
| 831    | `g_strBuffer[0] = '\0'`     | Очистка перед wait-box после вызова challenge captain                      |
| 881    | `g_strBuffer[0] = '\0'`     | Начало следующей попытки в barmaid rumour do/while                         |
| 1148   | `g_strBuffer[0] = '\0'`     | Очистка после barmaid conversation                                         |
| 1210   | `g_strBuffer[0] = '\0'`     | Очистка после recruit dialog                                               |
| 1394   | `g_strBuffer[0] = '\0'`     | Очистка после traveler conversation                                        |

В самом `Tavern.cpp` нет обращения к `g_savedStrBuffer`. Это упрощает только локальную инвентаризацию; оно не означает, что другие town-scene helpers не используют собственные save/restore механизмы.

### **4.2 Полные цепочки**

| ID                                  | Начало / продолжение                                                                                                            | Развилки                                                                            | Wrap / промежуточный consumer                                                                   | Завершение / следующее состояние                                                                     |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| T3D-01 Intro/no event               | 292 → 325 или 327                                                                                                               | Две финальные реплики взаимоисключающие                                             | WordWrap 56 → ChooseTavernPerson                                                                | Возврат `command` в main loop                                                                        |
| T3D-02 Intro/event                  | 315 → `DescribeLogEvent` → optional `strcat("! ")` → 325 или 327                                                                | `format` выбирается по language × playerEvent; EventLog switch выбирает тип события | WordWrap 56 → ChooseTavernPerson                                                                | Вводная реплика полностью собрана до выбора                                                          |
| T3D-03 Bartender basic prefix       | 352 → возможно `DescribeNearbyDeliveryMission` append **или** `remark` 382                                                      | Delivery attempt/random gate; gossip helper success may replace prefix              | WordWrap 48 → ShowTavernBox                                                                     | После окна optional ShowShipRouteOnMap; then exit animation / buffer clear                           |
| T3D-04 Gossip helper goods/daughter | helper SetText (6 variants)                                                                                                     | Goods price/city; daughter city/current romance state                               | Caller wrap 48 → ShowTavernBox                                                                  | Caller raw newline concat, scene animation                                                           |
| T3D-05 Gossip helper upgrade        | helper SetText + helper AppendText                                                                                              | Nearest upgrade city                                                                | Caller wrap 48 → ShowTavernBox                                                                  | Helper owns complete text; caller appends newline                                                    |
| T3D-06 Villain-here prompt          | 402 **or** 407 **or** 415 → 420                                                                                                 | EVIL/CRIMINAL/TOP10                                                                 | Picture → WordWrap 48 → ShowTavernBox                                                           | Choice 0 launches confrontation branch                                                               |
| T3D-07 Duel text snapshots          | 430→copy text0; 435→437→copy text2; reward-specific text1: 443→444→451→455 **or** 460→465, else 468; or 480→482→485; or 492→494 | Detailed mission type and special-item state                                        | WordWrapToThreeLines(48/72) before copying to `DuelOptions`; Duel consumes owning String values | Duel result branch; snapshots survive later g_strBuffer changes                                      |
| T3D-08 Daughter rescue              | 553→555→560                                                                                                                     | Only victory over Mendoza                                                           | WordWrapToThreeLines 32                                                                         | Daughter animation/state update; romanceProgress increment                                           |
| T3D-09 Prison                       | 587                                                                                                                             | Only failed villain confrontation                                                   | WordWrapToThreeLines 32                                                                         | Prison scene transition and mission cleanup                                                          |
| T3D-10 Villain en route             | 616 **or** 623 **or** 633 → 640                                                                                                 | Evil/criminal/top pirate                                                            | WordWrap48 → ShowTavernBox                                                                      | AddLogEvent, update quest info, show summary or route                                                |
| T3D-11 Villain left city            | 663 **or** 670 **or** 679 → 686                                                                                                 | Evil/criminal/top pirate                                                            | WordWrap48 → ShowTavernBox                                                                      | AddLogEvent, update quest info, show summary or route                                                |
| T3D-12 Nearby villain               | 712/720/730 **or** 741/748/756 → 764                                                                                            | Undocked/docked × villain family                                                    | WordWrap48 → ShowTavernBox                                                                      | AddLogEvent, update quest info, show summary or route                                                |
| T3D-13 Guard captain                | 822→824                                                                                                                         | Choice 0 apologise, 1 challenge                                                     | WordWrap48 → ShowTavernBox; before Duel, wait-box is shown after explicit clear                 | Duel; win removes city flag and adds recruits; loss jumps to leave                                   |
| T3D-14 Barmaid promotion            | 886→890 **or** 893→897                                                                                                          | Letter of Marque vs other rank                                                      | WordWrap52 → ShowTavernBox                                                                      | Clear CF_PromotedThisVisit; optional picture                                                         |
| T3D-15 Barmaid specialist           | 923→927                                                                                                                         | Nearby eligible smuggler ship                                                       | WordWrap52 → ShowTavernBox                                                                      | Rumour/tipped flags, speed=0, event log; optional route label 1131 is a separate SetText             |
| T3D-16 Barmaid notoriety            | 939→943                                                                                                                         | Player ordinal beats noticed ordinal                                                | WordWrap52 → ShowTavernBox                                                                      | Update `topPirateOrdinalNoticed`                                                                     |
| T3D-17 Treasure fleet               | 954                                                                                                                             | One complete SetText including acknowledgment                                       | WordWrap52 → ShowTavernBox                                                                      | Log event and mark treasure fleet ships rumoured                                                     |
| T3D-18 Top pirate quest             | 1035→1040                                                                                                                       | New quest vs existing quest path; actual output only on new quest                   | WordWrap52 → ShowTavernBox                                                                      | May create ship/quest and update city knowledge; quest summary follows                               |
| T3D-19 Bounty / quiet               | 1067 **or** 1078                                                                                                                | Eligibility and random test                                                         | WordWrap52 → ShowTavernBox if non-empty                                                         | No AppendText                                                                                        |
| T3D-20 Rich ship                    | 1106→1110                                                                                                                       | Highest eligible rich ship                                                          | WordWrap52 → ShowTavernBox                                                                      | Rumoured/tipped flags, speed=0, separate route display possible                                      |
| T3D-21 Recruit offer                | exactly one of 1162/1168/1174/1180                                                                                              | Wealth band                                                                         | WordWrap56 → ShowMessageBox                                                                     | Choice 0 hire; other choice decline; state and crew update                                           |
| T3D-22 Map offer                    | 1240 **or** 1245                                                                                                                | Initial vs additional map piece                                                     | WordWrap56 → ShowTavernBox                                                                      | Choice 0 buy; gold/map/flags mutate                                                                  |
| T3D-23 Item offer insufficient      | 1302 **or** 1306 → 1311                                                                                                         | APROP1/APROP2 and balance below cost                                                | WordWrap48 → ShowTavernBox                                                                      | No buy option text is appended                                                                       |
| T3D-24 Item offer affordable        | 1302 **or** 1306 → 1314→1315                                                                                                    | APROP1/APROP2 and sufficient gold                                                   | WordWrap48 → ShowTavernBox                                                                      | Choice 0 buy; logs, gold, unique item count mutate                                                   |
| T3D-25 News offer                   | 1344                                                                                                                            | Random eligible city                                                                | WordWrap56 → ShowTavernBox                                                                      | Choice 0 marks details known and opens map                                                           |
| T3D-26 Family offer                 | 1364                                                                                                                            | Preconditions and traveler RNG                                                      | WordWrap56 → ShowTavernBox                                                                      | Choice 0 calls CreateRaymondoQuest; helper replaces text; second wrap/show, summary, price deduction |
| T3D-27 Farewell                     | 1412                                                                                                                            | TC_Leave                                                                            | ShowTavernBox with leave timeout                                                                | EndTownScene and sound cleanup                                                                       |

### **4.3 Что считается полным chain и что нельзя переносить отдельно**

- Любой `AppendText` внутри `VisitTavern` относится к тому конкретному branch owner, а не просто к ближайшему тексту выше по файлу.
- Append calls в `DescribeLogEvent`, `DescribeNearbyDeliveryMission` и `CreateRaymondoQuest` принадлежат helper-коду, но расширяют/заменяют текст именно в том месте, где helper вызывается.
- `CommentAboutDaughterOrUpgradeOrGoods` может перезаписать префикс 352; нельзя насильно включать результат helper в prepend/append контекст.
- `SetText` для opponent label (511/513/518/522, 839) — отдельная публикация/копирование для duel setup, не продолжение player prompt.
- `DuelOptions` имеет owning String semantics, поэтому копирование текста в опции — отдельная точка фиксации результата.
- После `ShowTavernBox`, `ShowMessageBox`, `ShowMap`, `ShowShipRouteOnMap` или `ShowVillainQuestSummary` нельзя задним числом добавлять фрагменты к уже потреблённому сообщению. Дополнительные окна являются другой UI phase.
- Wrap-функции — преобразование текущего буфера. Вся нужная цепочка должна быть завершена до `WordWrap`/`WordWrapToThreeLines`.
- Ручные `strcat` 319/363/471 являются частью результата. Их следует заменить на append literal в том же буферном домене или оставить как тщательно проверенный UTF-8-safe append; нельзя допускать, чтобы они обрезали/повреждали multibyte output.

## **5. Динамические производители, кодировки и lifetime**

| Производитель / значение               | Где выбирается или создаётся                      | Форматный контракт                                                                                             | Кодировка / lifetime                                                                                 | Риск при миграции                                                                                                        |
| -------------------------------------- | ------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `format` intro                         | `VisitTavern` 296–314                             | Четыре static template варианты; каждый содержит `@CITYNAME`; один NameRecord argument                         | Указатель на string literal; lifetime статический; source templates ASCII                            | Runtime-selected format всё равно tokenized format. Нельзя отправлять в literal API                                      |
| `remark`                               | `VisitTavern` 366–380                             | Один из пяти token-free ASCII string literals; append к префиксу                                               | Указатель на static literal                                                                          | Не прогонять через token expansion; сохранять выбранный remark и append к правильной chain                               |
| `g_textPirateHunter`                   | `Challenge.cpp:38`, declaration `Challenge.h:193` | Token-free ASCII refusal literal                                                                               | Static const char array                                                                              | Может использоваться `FormatUtf8Literal`; не требует Name/VAR arg                                                        |
| Evil villain names                     | `g_evilNames[]`, `NameTables.cpp` publisher       | `EVILNAME` — `__MALE`; имя + masculine grammar                                                                 | `NameRecord` legacy bytes, Russian name-table path валидирует UTF-8 input и делает legacy projection | `Utf8FormatName::TryCreate`; не терять male semantics                                                                    |
| Criminal names                         | `g_criminalNames[]`                               | `NPCNAME` — `__MALE`, обычно paired с `NPCADJECTIVE` и иногда `CHAR`                                           | `NameRecord`, legacy projection                                                                      | Не превращать в plain string, иначе ломается грамматика                                                                  |
| Top pirate names                       | `g_topPirateNames[]`                              | `TOP10` — `__MALE`; ordinal идёт отдельным `ORDINAL` VAR index                                                 | `NameRecord`; static table loaded via name tables                                                    | NameRecord metadata и list index ordinal раздельные аргументы                                                            |
| Player name                            | `g_playerName`                                    | `PCNAME` — `__MALE`                                                                                            | `NameRecord` mirror may be CP1251; authoritative UTF-8 copy can be in `GetUtf8Names().playerName`    | Prefer full UTF-8 stored name with gender/plural metadata from NameRecord                                                |
| City names                             | `g_cityNames[128]`                                | `CITYNAME` — `__PER`; gender from record, singular                                                             | NameRecord compatibility mirror, plus authoritative 128-entry UTF-8 name store                       | Prefer UTF-8 store value plus current metadata; reject unsupported metadata; no silent CP1251 reinterpretation           |
| Ship name                              | `g_sTmpShipName`                                  | `SHIPNAME` — `__PER`; gender-aware                                                                             | Mutable global scratch populated by `GetShipName()`                                                  | Snapshot immediately as typed UTF-8 argument before another `GetShipName` overwrites it                                  |
| `GetShipName` name source              | `ShipSpawn.cpp:109–`                              | Fleet slot uses player ship names; NPC ship uses ship name table by hull/nation/name index or random entry     | Player ship UTF-8 store may contain characters absent from CP1251 mirror; NPC names are `NameRecord` | Use UTF8 store for player fleet; convert NPC names through NameRecord adapter                                            |
| Delivery mission description           | `Missions.cpp:248–347`                            | Switch by `delivery.type`; variable number of `@NATIONALITY`, `@NATION`, `@CITYNAME`, `@SHIPNAME`; append-only | Args from city stats, delivery record, GetShipName scratch; helper may spawn ship                    | Must return typed fragment/descriptor or append into same typed chain; preserve side effects and type/index checks       |
| Gossip goods format                    | `TownGossip.cpp:188–247`                          | Dynamic `format` selected by good and best city; `@ITEM @CITYNAME @NUM`                                        | Template static literals; good/index/price from current state                                        | Preserve format selection, order, and that helper replaces caller buffer                                                 |
| Gossip upgrade                         | `TownGossip.cpp:249–270`                          | `@CITYNAME @UPGRADE` then `@UPGRADED`                                                                          | City name + upgrade list indices; helper evaluates `GossipUpgradeOfferedIn` twice                    | One producer evaluation; no duplicate RNG/side effects; preserve linked token pairs                                      |
| Gossip daughter                        | `TownGossip.cpp:272–305`                          | Four static literals; some contain `@CITYNAME`; no dynamic preformatted output                                 | City state / romance progress                                                                        | Preserve current-city vs other-city and introduced vs not-introduced branches                                            |
| `CreateRaymondoQuest`                  | `Missions.cpp:154–193`                            | `@ARELATIVE`, then optional `@CITYNAME @SHIPNAME`; multiple appends                                            | Relative count; GetShipName mutable scratch; writes mission/quest/log                                | Helper owns a new chain and replaces preceding family prompt. Test full branch and fallback when relatives limit reached |
| `ShowShipRouteOnMap(g_strBuffer, ...)` | Tavern.cpp:1131–1133                              | Receives already-formatted route label                                                                         | Prepared display text; lifetime through route call                                                   | Must not be formatted again; make owning copy if API does not copy synchronously                                         |
| `DuelOptions.text0/text1/text2`        | Tavern.cpp 430–500, `Duel.h:115–139`              | Already formatted text copied into `String`                                                                    | Owning String                                                                                        | No re-expansion; UTF-8 path must copy with explicit UTF8-aware ownership                                                 |

### **5.1 Name encoding recommendation**

The Russian name-table path in `NameTables.cpp` reads UTF-8 assets, validates/parses them (`ReadUtf8TextAssetWithDiagnostics`, `NameTableText::DecodeUtf8Lines`) and publishes `NameRecord` values by copying gender, plural and text into byte-oriented game structures. The `Utf8Names` subsystem separately exposes authoritative UTF-8 storage:

- `GetUtf8Names().playerName`;
- `GetUtf8Names().cityNames[index]`;
- `GetUtf8Names().playerShipNames[index]` (8 player fleet slots).

For those names, prefer the UTF-8 store, while taking grammatical gender/plural from the corresponding `NameRecord`. NPC names, evil names, top-pirate names and ordinary generated ship names are still represented by legacy `NameRecord` and should be converted with `Utf8FormatName::TryCreate`, which explicitly validates metadata and decodes the configured legacy code page. Do not guess whether bytes are UTF-8.

`GetShipName()` writes `g_sTmpShipName`; it is mutable global scratch. Capture the typed UTF-8 value before any further calls that may update it.

### **5.2 Уже готовые тексты**

Следующие значения нельзя повторно раскрывать через token formatter:

- `remark` и `g_textPirateHunter` — обычные литералы без токенов, но это не уже раскрытый динамический output;
- `g_strBuffer`, переданный в `ShowShipRouteOnMap` после `SetText`, — уже раскрытый и переведённый display text;
- `DuelOptions.textN` — копии ранее отформатированного содержимого;
- тексты после завершения `DescribeLogEvent`/`CreateRaymondoQuest` — готовый output, а не raw templates.

В то же время `format` — dynamic pointer на raw template, а не готовый output. `g_sTmpShipName` — аргумент типа NameRecord, а не готовый sentence fragment.

## **6. Реальные типы аргументов и токены**

### **6.1 Типы из&#x20;**`localization/ru/text.ini`

Типы ниже прочитаны из секций реального `localization/ru/text.ini`, а количество `Value` и `Link` проверено на baseline. Индексная граница включительная снизу и исключительная сверху.

| Токен          | text.ini Type | Число Value | Валидный аргумент            | Примечание                                                                         |
| -------------- | ------------- | ----------- | ---------------------------- | ---------------------------------------------------------------------------------- |
| `ANATIONALITY` | `__VAR`       | 8           | `ListIndex(0..7)`            | Прилагательное по нации/типу места; paired with `SHIPTYPE` in ship rumours         |
| `APROP1`       | `__VAR`       | 17          | `ListIndex(0..16)`           | 17 special-item names; links to PROP1/2/3 and other property forms                 |
| `APROP2`       | `__VAR`       | 17          | `ListIndex(0..16)`           | Variant adjective/property form; links to PROP1/2/3 and alternatives               |
| `CHAR`         | `__CHAR`      | —           | `Character(char32_t)`        | Указывать именно character, not list index; current letter expression produces A–Z |
| `CITYNAME`     | `__PER`       | —           | `Name(text, gender, plural)` | Gender-aware personal/name token, singular semantics                               |
| `EVILNAME`     | `__MALE`      | —           | `Name(...)`                  | Forced masculine agreement                                                         |
| `ITEM`         | `__VAR`       | 7           | `ListIndex(0..6)`            | Good/resource index `GT_Gold..GT_Cannons`; not special item index                  |
| `NATION`       | `__VAR`       | 5           | `ListIndex(0..4)`            | Colonial 4 + pirate; narrower than `eNation`                                       |
| `NATIONALITY`  | `__VAR`       | 8           | `ListIndex(0..7)`            | Nation/adjective list; 8 Russian values                                            |
| `NPCADJECTIVE` | `__VAR`       | 5           | `ListIndex(0..4)`            | Criminal kind adjective, argument `villain - V_Chatterly`                          |
| `NPCNAME`      | `__MALE`      | —           | `Name(...)`                  | Fixed masculine semantics                                                          |
| `NUM`          | `__NUM`       | —           | `Number(int)`                | Signed integer; keep currency marker separate                                      |
| `ORDINAL`      | `__VAR`       | 12          | `ListIndex(0..11)`           | Ordinal rank; actual game ordinal convention must be preserved                     |
| `PCNAME`       | `__MALE`      | —           | `Name(...)`                  | Player name with masculine token semantics                                         |
| `PROP1`        | `__VAR`       | 17          | `ListIndex(0..16)`           | Linked property form                                                               |
| `PROP2`        | `__VAR`       | 17          | `ListIndex(0..16)`           | Linked property form                                                               |
| `PROP3`        | `__VAR`       | 17          | `ListIndex(0..16)`           | Used for the second half of item offer                                             |
| `RANK`         | `__VAR`       | 10          | `ListIndex(0..9)`            | Rank promotion index; source casts to unsigned char                                |
| `RAREPROP1`    | `__VAR`       | 17          | `ListIndex(0..16)`           | First rare-property form; linked to other prop forms                               |
| `RAREPROP2`    | `__VAR`       | 17          | `ListIndex(0..16)`           | Alternate rare-property form                                                       |
| `RELATIVE`     | `__VAR`       | 4           | `ListIndex(0..3)`            | Linked to `ARELATIVE`                                                              |
| `SHIPNAME`     | `__PER`       | —           | `Name(text, gender, plural)` | Ship name has grammatical metadata                                                 |
| `SHIPTYPE`     | `__VAR`       | 27          | `ListIndex(0..26)`           | Must map to eShipType enum domain used by text.ini                                 |
| `SPEC`         | `__VAR`       | 8           | `ListIndex(0..7)`            | Specialist index; linked to `SPECED`                                               |
| `TOP10`        | `__MALE`      | —           | `Name(...)`                  | Top pirate name, forced masculine agreement                                        |
| `UPGRADE`      | `__VAR`       | 8           | `ListIndex(0..7)`            | Linked to `UPGRADED`                                                               |
| `UPGRADED`     | `__VAR`       | 8           | `ListIndex(0..7)`            | Linked grammatical counterpart                                                     |

**Helper-transitive tokens:** `ARELATIVE` is `__VAR` with 4 values and link to `RELATIVE`; `SPECED` is `__VAR` with 8 values and link to `SPEC`. `PROP1`/`PROP2` have 17 values and are linked to `PROP3`, `APROP1`, `APROP2`, `RAREPROP1`, `RAREPROP2`. These matter even when the direct `Tavern.cpp` string only mentions one member of a linked pair.

### **6.2 Важные диапазоны исходных типов**

| Source expression                                                     | Token(s)                                                         | Expected domain                | Audit note                                                                                                                                |
| --------------------------------------------------------------------- | ---------------------------------------------------------------- | ------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `g_player.promotions[nation]` cast to `unsigned char`                 | `RANK`                                                           | 0..9                           | Validate before constructing `ListIndex`; do not truncate a corrupt value into an apparently valid rank                                   |
| `g_player.nRelativesFound`                                            | `RELATIVE`/`ARELATIVE`                                           | 0..3                           | `CreateRaymondoQuest` returns -1 once count reaches four; guard that no format call occurs on that path                                   |
| `mission % CRIMINAL_LETTER_COUNT + 'A'`                               | `CHAR`                                                           | ASCII A..Z                     | Character codepoint, not index; modulo base must remain 26                                                                                |
| `villain - V_Chatterly`                                               | `NPCADJECTIVE`                                                   | 0..4                           | Ensure villain kind really is criminal before subtraction                                                                                 |
| `villain - V_Mendoza`                                                 | Evil-name record offset                                          | `g_evilNames[3]`               | Must match `VillainKind == EVIL` branch                                                                                                   |
| `good` in gossip helper                                               | `ITEM`                                                           | `GT_Luxuries..GT_Sugar` (2..5) | `ITEM` list has 7 values, but helper deliberately considers only cargo goods                                                              |
| `item` in item offer                                                  | `APROP1/APROP2/PROP3/RAREPROP*`                                  | 0..16                          | `SPECIAL_ITEM_COUNT=17`; do not confuse with `ITEM` seven-good list                                                                       |
| `stats.nation`, ship nation                                           | `NATIONALITY`, `ANATIONALITY`                                    | 0..7                           | Game enum `eNation` has NAT_None=-1 and slots up to Jesuit=6; 8th text value is settlement category; ensure source mapping is intentional |
| `targetStats.nation` for `NATION` in delivery helper                  | `NATION`                                                         | 0..4                           | This list is narrower; producer preconditions must prove Indian/Jesuit cannot arrive on these branches                                    |
| `s.type` / `g_ships[...].type`                                        | `SHIPTYPE`                                                       | 0..26                          | Enum/text.ini alignment needs compile-time or production test, not blind cast                                                             |
| `specialist = shipToShow % SPECIALIST_COUNT`                          | `SPEC`                                                           | 0..7                           | `SPECIALIST_COUNT=8` aligns with text.ini                                                                                                 |
| `g_topPirates[0].ordinal`, `tp.ordinal`                               | `ORDINAL`                                                        | 0..11                          | Check game ordinal is zero-/one-based relative to token list; preserve legacy mapping                                                     |
| `g_missions[mission].reward`, `daysAgo`, price, cash                  | `NUM`                                                            | signed int                     | Currency markers `\x01` stay in format, not in numeric arg                                                                                |
| `g_cityNames[index]`, `g_sTmpShipName`, `g_playerName`, villain names | `CITYNAME`, `SHIPNAME`, `PCNAME`, `EVILNAME`, `NPCNAME`, `TOP10` | NameRecord                     | Carry text + gender + plural metadata; fixed masculine token overrides are significant                                                    |

### **6.3 Контракт динамического `MT_NationAttacksTown` аргумента — OPEN / UNRESOLVED**

Предыдущий вывод о том, что `delivery.ship` в этой ветке доказанно является индексом корабля, отозван. Текущий baseline содержит разные пути для `Mission` и `DeliveryMission`; их нельзя объединять.

**Подтверждённое происхождение данных**

- `DeliveryMissions.cpp::SpawnDeliveryMission()` вызывает `CreateEmptyShip()` и `AddMission()`, заполняет созданную `Mission` и возвращает её индекс. Эта функция не создаёт запись `g_deliveryMissions`.
- `MonthlyUpdate.cpp::MarkDeliveryMissionShip()` обновляет `g_missions[missionIndex].city` и flags корабля, на который указывает `g_missions[missionIndex].ship`. Она не пишет в `g_deliveryMissions`.
- Ветка `MT_NationAttacksTown` в `SpawnDeliveryMissionsNearPlayer()` использует путь `Mission`, а не массив gossip-записей `g_deliveryMissions`.
- `Missions.cpp::LaunchDeliveryShip(DeliveryMission&, ...)` действует иначе: для уже существующей `DeliveryMission` создаёт отдельную `Mission`, затем присваивает `delivery.ship = g_missions[missionIndex].ship`. Helper меняет поле `ship`, но не создаёт `DeliveryMission` и не устанавливает `type` или `targetCity`. Его вызывают отдельные cases в `DescribeNearbyDeliveryMission()`; case `MT_NationAttacksTown` его не вызывает.
- При новой игре `InitializeGameData()` вызывает `ResetPlayer(true, RST_LoseEverything)`; `ResetPlayer()` заполняет весь массив `g_deliveryMissions` байтами `0xFF`.
- `MonthlyUpdate.cpp` читает существующие `g_deliveryMissions`; для части shipless delivery types применяет событие и ставит `delivery.type = -1`. Этот цикл не создаёт активные записи.
- `LoadOrSaveGameCore()` сериализует/десериализует весь массив `g_deliveryMissions`. Чтение массива выполняется и в режиме `SV_LoadOld`; old-save ветвление не пропускает этот массив.

В проверенном baseline не найден активный source writer, который назначает `g_deliveryMissions[i].type` и `.targetCity`. Источник активных записей остаётся неустановленным: они могут поступать из serialized state либо из producer вне проверенного baseline. Это не доказывает, что поддерживаемый старый save содержит `MT_NationAttacksTown`.

**Текущий потребитель и оставшаяся неоднозначность**

В `Missions.cpp::DescribeNearbyDeliveryMission()`:

```cpp
case MT_NationAttacksTown:
    g_textFormatter.AppendText(
        "'I've heard the @NATIONALITY plan to capture the city of @CITYNAME.'\n",
        delivery.ship, g_cityNames[target]);
    break;
```

После `switch` общий postlude:

```cpp
short shipIndex = delivery.ship;
if (shipIndex > 0) {
    g_ships[shipIndex].flags =
        (eShipFlags)(g_ships[shipIndex].flags | SF_Rumoured);
}
```

Один и тот же сохранённый `delivery.ship` передаётся formatter-у как индекс списка `NATIONALITY`, а при положительном значении трактуется общим postlude как ship-slot index. Producer, доказывающий контракт этого поля для сохранённой `MT_NationAttacksTown` записи, не установлен. Ship-slot assignment через `LaunchDeliveryShip()` доказан только для типов, вызывающих этот helper.

**Вывод:** семантика `DeliveryMission::ship` для сохранённой записи `MT_NationAttacksTown` остаётся unresolved. Возможна несогласованность двух потребителей, но OOB не подтверждён. Если значение — nation/list index, postlude всё равно может выставить `SF_Rumoured` на одноимённом ship slot; намеренность этого legacy-поведения не доказана. Не подменять аргумент на `g_ships[delivery.ship].nation` и не менять postlude в рамках форматтер-миграции без отдельного решения владельца.

**Что закроет B1**
1. Исторический producer либо авторитетная legacy-реализация, записывавшая `g_deliveryMissions.type/targetCity/ship`.
2. Provenance-confirmed save поддерживаемой версии с `type == MT_NationAttacksTown`, с анализом исходного 12-байтового record.
3. Проверка диапазона `ship` в релевантных версиях save.
4. Подтверждение intended applicability общего `SF_Rumoured` postlude к этому типу.


## **7. Игровые побочные эффекты и инварианты сохранения**

Миграция текста обязана оставить в прежнем порядке все следующие наблюдаемые действия:

| Подсистема           | Игровые действия, которые нельзя менять вместе с форматированием                                                                                                                                       |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Scene entry/exit     | `StartTavernSounds`, `BeginTownScene`, `EndTownScene`, click-region count/ids, town scene pending flag, sound stop order, animations, timed waits and optional scene fade                              |
| Main loop            | `SortTopPirates`, player-event selection, `ChooseTavernPerson` command, debug clearing of `g_talkedToInTavern`, `TAVERN_RECRUITS_JOINED → ABSENT` transition                                           |
| Conversation gating  | `TP_Bartender`, `TP_Barmaid`, `TP_MysteriousTraveler`, `CF_HasAnnoyingCaptainInTavern`, `CF_PromotedThisVisit`, `CF_TravelerSoldMap`                                                                   |
| Delivery gossip      | delivery mission selection, `LaunchDeliveryShip`, ship name generation, `SF_Rumoured`, generated ship/mission assignment, RNG sequence                                                                 |
| Villain gossip       | mission and villain selection, docked/undocked checks, destination/start-city interpretation, `AddLogEvent`, `UpdateVillainQuestInfo`, map/summary invocation                                          |
| Villain quest result | `Duel` outcome, `specialItems` change, `uniqueItems`, gold reward, favor update, capture log event, map-piece grants, daughter found state, romance progress, `HandleMissionOutcome`, ship destruction |
| Prison path          | morale decrement, scene transition, prison stay, out-of-prison state reset, mission cleanup and ship destruction                                                                                       |
| Guard/barmaid        | guard flag clear only on success, recruit pool increment, recruit result state, animation and sound sequence                                                                                           |
| Promotion            | rank display uses same nation/rank; clear `CF_PromotedThisVisit` only after message construction                                                                                                       |
| Specialist rumour    | specialist flags, ship rumour/tip flags, ship speed zero, event log, picture                                                                                                                           |
| Treasure fleet       | event log, `SF_Rumoured` for treasure ships, talk bit, picture                                                                                                                                         |
| Top pirate           | optional ship creation; stock gold; pirate-owner; flags; random upgrade removal; villain quest creation; random special move; quest info; city detail/location flags                                   |
| Bounty/wealth rumor  | chosen nation, favour-derived amount, min-gold clamping for rich vessel, ship rumour/tip flags and speed zero                                                                                          |
| Recruits             | current crew, city base recruits, `g_curRecruitableMen`, `UpdateCrewAndCargoAllocation`, `g_tavernRecruitResult`                                                                                       |
| Treasure map         | map piece start/give operations, map quest coordinates/missing-piece flags, gold debit, `CF_TravelerSoldMap`                                                                                           |
| Special item         | item selection loop and random draws, price formula, log entry, gold debit, `uniqueItems++`, `specialItems[item]++`                                                                                    |
| News                 | `CF_DetailsKnown`, `ShowMap`, talk bit, animation branch                                                                                                                                               |
| Family news          | `CreateRaymondoQuest`, ship/mission/quest creation, event log, quest-info update, family-news gold debit                                                                                               |
| Randomized branches  | Every `rand()`/`rand1()` call count and order, including helper invocations and retries, must remain identical for the same state and seed                                                             |

**Do not change** conditions, mission state transitions, rewards, gold, item/map grants, option ordering, return indices, side-effect call ordering, or `ShowTavernBox`/`ShowMap`/route/summary sequence as part of this formatter migration.

## **8. Блокирующие вопросы перед реализацией**

| ID  | Вопрос                                                                                                                                   | Почему блокирует / необходимое решение                                                                                                    |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| B1  | Происхождение и смысл `DeliveryMission::ship` для `MT_NationAttacksTown`? | Открыто: текущий baseline не устанавливает writer активной `g_deliveryMissions` записи этого типа; сохранённые данные могут иметь исторический контракт. OOB не подтверждён. Нужны legacy producer/source или provenance-confirmed save и проверка `SF_Rumoured` postlude. |
| B2  | Должен ли Package 3D менять helper APIs (`DescribeNearbyDeliveryMission`, `CommentAbout...`, `DescribeLogEvent`, `CreateRaymondoQuest`)? | Существующие helpers мутируют global buffer; безопасный UTF-8 chain требует typed return/append interface или общего chain context        |
| B3  | Как обрабатывать helper, который одновременно форматирует и мутирует game state?                                                         | Нужно гарантировать однократное выполнение side effects и возможность whole-chain legacy fallback без повторного RNG/ship/quest mutations |
| B4  | Какой authoritative UTF-8 source использовать для каждой `NameRecord` категории?                                                         | Player/city/player fleet have UTF-8 store; other name tables require legacy codepage conversion; API/metadata pairing must be specified   |
| B5  | Подтверждены ли границы `NATION`, `RANK`, `RELATIVE`, `ORDINAL`, `SHIPTYPE` для всех состояний?                                          | Typed formatter требует явный bound; source casts/truncations can hide invalid upstream values                                            |
| B6  | Как обрабатывать невозможность представить CP1251 name in UTF-8 typed conversion?                                                        | Whole chain fallback нужен; не допускается legacy prefix + UTF-8 suffix                                                                   |
| B7  | Как сохранить legacy `OnTextFormatted` side effects для нерусских языков?                                                                | В `FormatUtf8`/`FormatUtf8Literal` нет legacy hook; Russian-only Modern route должен быть explicit, other language must stay legacy       |
| B8  | Как именно публиковать `Utf8Text` в старые consumer APIs?                                                                                | `WordWrap`, ShowTavernBox and route consumers read/mutate legacy buffer; required bridge and lifetime must be explicit                    |
| B9  | Поддерживает ли `ShowShipRouteOnMap` синхронное копирование label?                                                                       | Если нет, UTF-8 string must live for full route UI, not local temporary                                                                   |
| B10 | Условия `g_logEventCount > 0` на входе подтверждены?                                                                                     | `eventIndex` проверяется после чтения `g_eventLog[eventIndex]`; не менять поведение в migration, but fixture must enforce invariant       |

## **9. Production-linked test matrix**

Тесты должны компилировать и исполнять **production&#x20;**`Tavern.cpp`, production `TextFormatter`, реальные `text.ini` и `strings.tsv` для русского языка, а не имитировать алгоритм цепочек в test-only reimplementation. Test fixture должна управлять игровыми данными и RNG, но не подменять код, который проверяется.

| ID    | Категория                              | Fixture / production path                                                                          | Критерий приёмки                                                                                                                                                 |
| ----- | -------------------------------------- | -------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 3D-01 | Полная карта 84 операций               | Compile production `Tavern.cpp`; deterministic branch fixtures for all 84 call sites               | Coverage report maps every source call site to at least one test path; no site silently omitted                                                                  |
| 3D-02 | Intro dynamic `format`                 | Four combinations: English/non-English × playerEvent/non-playerEvent; real event-log helper        | Exact output tokens, punctuation, newline, city name, choice suffix and branch parity                                                                            |
| 3D-03 | `DescribeLogEvent` append              | Representative event types plus dashed/non-dashed log setting                                      | Helper appends to current typed chain, including raw separators; no legacy/UTF-8 mixing                                                                          |
| 3D-04 | `remark` producer                      | All five city-state branches from bartender fallback                                               | Correct remark chosen once; token-free UTF-8 append; no token expansion                                                                                          |
| 3D-05 | Pirate-hunter static literal           | Modern hostile haven relation gate true/false                                                      | Early refusal path wraps/shows/cleans/returns; non-triggered path enters main loop                                                                               |
| 3D-06 | Villain name alternatives              | Evil, criminal, top-pirate cases in all bartender locations                                        | `EVILNAME/NPCNAME/TOP10` typed Name semantics, criminal adjective and letter positions; output and picture/choice parity                                         |
| 3D-07 | Criminal letter                        | mission values across `0..25` and boundary after modulo                                            | `CHAR` receives exactly A–Z; never cast to ListIndex/string                                                                                                      |
| 3D-08 | Quest type / reward matrix             | `MT_ApprehendCriminal`, Raymondo, Montalban paths; item absent/present/advanced                    | Correct `text1` chain, reward, rare-property branch and option order; `DuelOptions` owns output                                                                  |
| 3D-09 | Reward currency marker                 | `@NUM` + `\x01` in all reward paths                                                                | Numeric value preserved; control byte and punctuation byte-exact                                                                                                 |
| 3D-10 | Daughter and prison result             | Win Mendoza, lose villain path                                                                     | Correct ranks/names/city; wrap width; state transition ordering unchanged                                                                                        |
| 3D-11 | Delivery mission matrix                | Every `DescribeNearbyDeliveryMission` `delivery.type` case                                         | Correct token/argument signature and append position; mark rumoured/ship creation effects retained                                                               |
| 3D-12 | Delivery ship spawn                    | `ship == -1` immigrant/amnesty/troops delivery cases                                               | `LaunchDeliveryShip` called once, mission/ship/nation updated once, name scratch captured once, no RNG delta                                                     |
| 3D-13 | `MT_NationAttacksTown` persisted-record contract | Authentic baseline-compatible save with `g_deliveryMissions[i].type == MT_NationAttacksTown`; record provenance/version and preserve original 12 bytes. Do not build it through `SpawnDeliveryMission()`, `AddMission()` or `MarkDeliveryMissionShip()`. | Exercise real `DescribeNearbyDeliveryMission()`; capture legacy output and raw NATIONALITY argument; probe token bounds only through a safe capture seam; separately test shared `shipIndex > 0` postlude without unchecked array access. If no authentic save can be found, test remains blocked on provenance; no field contract is invented. |
| 3D-14 | Gossip helper replacement              | Goods / upgrade / daughter variants; helper called once or twice as source dictates                | Goods/daughter SetText replaces bartender prefix; upgrade chain self-contained; trailing newline parity                                                          |
| 3D-15 | Gossip producer fallback               | Both gossip helper calls return false                                                              | `remark` appended to prefix exactly once; no helper retry on formatting failure                                                                                  |
| 3D-16 | Villain travel reports                 | En-route / left starting city / nearby undocked / docked × evil/criminal/top                       | Correct dynamic template, token order, acknowledgment and intermediate box timing                                                                                |
| 3D-17 | Captain / guard choice mapping         | Apologise vs challenge, win/loss                                                                   | Choice 0/1 unchanged; lose branch to leave; win clears flag and grants recruits only after correct path                                                          |
| 3D-18 | Barmaid rumour matrix                  | Promotion, specialist, notoriety, treasure fleet, top pirate, bounty, quiet, rich ship             | All conditions, RNG draws, event logs, flags, pictures, ship mutations and output exact                                                                          |
| 3D-19 | Empty-rumour retry loop                | Cases where selected rumour has no message; eventual message branch                                | Buffer clear occurs per iteration; retry order/number matches; no stale UTF-8 text leaks to next attempt                                                         |
| 3D-20 | Route title is already formatted       | Specialist/rich ship route branch                                                                  | `ShowShipRouteOnMap` receives final text without second token expansion; name is alive for route UI lifetime                                                     |
| 3D-21 | Recruit offer bands                    | All four wealth-band branches, minimum threshold 2/3/4                                             | Proper city/no-city token signature, two numbers, same UI line order; choice 0 hires and other choice declines                                                   |
| 3D-22 | Map-piece offers                       | initial map, additional map, rank discount, missing-piece rollback, insufficient cash              | Price and conditions unchanged; choice 0 purchase; flags/coordinates/gold identical                                                                              |
| 3D-23 | Item offer formats                     | APROP1 vs APROP2; all 17 items; affordable and unaffordable                                        | Linked `APROP/PROP3` indices within range; no choices in insufficient branch; buy/decline indices unchanged                                                      |
| 3D-24 | Item purchase effects                  | Buy and decline                                                                                    | `AddLogEvent`, gold, uniqueItems, specialItems and talk flag unchanged                                                                                           |
| 3D-25 | News offer                             | All eligible city selection boundaries and accept/decline                                          | `CITYNAME` output correct; acceptance sets `CF_DetailsKnown` before map; rejection does not reveal city                                                          |
| 3D-26 | Family news / quest helper             | Family offer declined/accepted; relatives 0..3; Raymondo ship docked/en route                      | Initial offer and helper output are separate messages; helper replaces text; `ARELATIVE`, `CITYNAME`, `SHIPNAME` valid; quest/event log and gold order unchanged |
| 3D-27 | Append-chain atomicity                 | Inject invalid UTF-8 / invalid name metadata / list bounds / missing arg at each chain stage       | Failed chain publishes no partial UTF-8 prefix; fallback renders complete legacy chain only                                                                      |
| 3D-28 | Double expansion                       | Pass completed gossip/event/quest/route output through consumer                                    | No output fragment re-enters token expansion; literal `@` or placeholder-like text not reinterpreted                                                             |
| 3D-29 | Buffer publication                     | Every WordWrap/ShowTavernBox/ShowMessageBox/route consumer                                         | Exact complete output published at the same point as legacy; `g_strBuffer` clear semantics preserved                                                             |
| 3D-30 | Window boundaries                      | Branches with ShowTavernBox then quest summary/map/wait box                                        | Consumer sees the same prefix at the same time; no delayed append; window order unchanged                                                                        |
| 3D-31 | Duel text ownership                    | `DuelOptions.text0/text1/text2` copy scenarios                                                     | Owning copy remains unchanged when `g_strBuffer` changes or is cleared                                                                                           |
| 3D-32 | Token types and real Russian resources | Real `text.ini`, real `strings.tsv`, real typed args for all used tokens and linked lists          | Correct `__NUM/__CHAR/__VAR/__PER/__MALE`; bounds validated; translations resolve with correct placeholder reordering                                            |
| 3D-33 | Name-codepage matrix                   | Full UTF-8 player/city/player-ship store plus NPC NameRecord conversion, invalid byte and metadata | Correct Russian UTF-8 output; preserve gender/plural; conversion failure triggers whole-chain legacy fallback                                                    |
| 3D-34 | Non-Russian compatibility              | English US/UK/Canada and at least one translated non-Russian locale                                | Keep legacy path unless `OnTextFormatted` behavior explicitly reproduced; no hook difference introduced by RU-only migration                                     |
| 3D-35 | Gameplay state snapshot                | Before/after snapshots of missions, ships, logs, flags, items, gold, maps, city stats, crew        | Only text buffers differ; all game-state deltas match legacy for the same seed/input                                                                             |
| 3D-36 | RNG parity                             | Deterministic seed; record call count/order before/after each helper and whole flow                | Same random draws and game outcomes across all tested branches                                                                                                   |
| 3D-37 | Wrapping and visual parity             | Production `WordWrap`, scene capture and UI dimensions used by game                                | Same line count/box choice positions; Russian glyphs and currency marker render correctly; visual sign-off attached                                              |

### **9.1 Интеграционный harness contract**

- Link real `src/town/Tavern.cpp`, `src/core/TextFormat.cpp`, real string-table implementation, and exact helper translation units or stable production seams.
- Use real loose Russian resources from the checkout: `localization/ru/text.ini`, `localization/ru/strings.tsv`, and dynamic table when present.
- Make event log, city stats, missions, ships, map quests and sound/scene interfaces deterministic test fixtures.
- Intercept UI at the consumer boundary, capturing message bytes, option index, wrap result, order and lifetime. Do not replace `VisitTavern` or formatter methods with mock logic.
- Test real `Utf8Text`/`Utf8FormatArgument` validation and output publication. A test stub that accepts arbitrary string/args does not count as typed formatter coverage.
- Provide an RNG seam or deterministic seeded path that observes exactly the same random call sequence; do not make test-only branch changes to production code.
- For fallback tests, deliberately fail an operation after earlier fragments have already been computed. Verify no partial UTF-8 prefix reaches `g_strBuffer`, the complete legacy path is used, and helpers with side effects are not executed a second time.

## **10. Статус реализации**

Implementation assignment intentionally omitted. This audit is an accepted read-only analysis record, not approval to implement Package 3D. The project-wide analytical gate remains open until Package 3E, the separately scoped residuals, cross-package dependencies and consolidated test/evidence plan are reviewed and explicitly accepted by the project owner.

B1 remains an unresolved persisted-data dependency. Do not assign a Package 3D implementation task or modify source/tests to guess the historical contract. Proposed scenarios in §9 remain test-design proposals; none has been executed as part of this audit.


## **11. Source reference index**

Все номера строк относятся к baseline `e5c2cc66c9fa67a8c6df719efb137b207a1d45a5`.

| File                                    | Relevant lines                         | Audit use                                                                                                                                             |
| --------------------------------------- | -------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `src/town/Tavern.cpp`                   | 230–338                                | Visit entry, early gate, intro and command loop                                                                                                       |
| `src/town/Tavern.cpp`                   | 339–603                                | Bartender greeting, villain confrontation, reward texts and outcomes                                                                                  |
| `src/town/Tavern.cpp`                   | 607–814                                | Villain travel reports, route/quest UI, bartender cleanup                                                                                             |
| `src/town/Tavern.cpp`                   | 815–1155                               | Barmaid guard, promotion, all rumour branches, route label                                                                                            |
| `src/town/Tavern.cpp`                   | 1156–1219                              | Recruit offer and acceptance/rejection                                                                                                                |
| `src/town/Tavern.cpp`                   | 1220–1404                              | Traveler map/item/news/family paths and cleanup                                                                                                       |
| `src/town/Tavern.cpp`                   | 1405–1428                              | Leave and final scene cleanup                                                                                                                         |
| `src/quest/Missions.cpp`                | 154–193                                | `CreateRaymondoQuest` producer and quest side effects                                                                                                 |
| `src/quest/Missions.cpp`                | 248–347                                | `DescribeNearbyDeliveryMission` append helper                                                                                                         |
| `src/quest/Missions.cpp`                | 428–442                                | `AddMission` stores ship slot in mission record                                                                                                       |
| `src/town/TownGossip.cpp`               | 188–309                                | Replace/append gossip helper branches                                                                                                                 |
| `src/game/EventLog.cpp`                 | 76–347                                 | Event intro append producer and raw separators                                                                                                        |
| `src/game/DeliveryMissions.cpp`         | 67–145                                 | Delivery ship creation and mission type behavior                                                                                                      |
| `src/game/ShipSpawn.cpp`                | 55–63, 109–                            | Ship-slot range and `GetShipName` scratch producer                                                                                                    |
| `src/game/MonthlyUpdate.cpp`            | 77–145                                 | Monthly event creates/updates a `Mission` for nation attack; this is not a `g_deliveryMissions` record                                                                                              |
| `src/game/GameTypes.h`                  | 213–223, 581–592, 1117–1124, 1153–1161 | Nation/list sizes, NameRecord and DeliveryMission field semantics                                                                                     |
| `src/game/GameGlobals.cpp`              | 351–360                                | Global `g_deliveryMissions` array declaration/storage                                                                                                 |
| `src/game/NameTables.cpp`               | 80–95, 194–247, 284–                   | UTF-8 name file loading and NameRecord publication                                                                                                    |
| `src/game/Utf8Names.h/.cpp`             | 7–22, 80–92                            | Authoritative UTF-8 name-store API                                                                                                                    |
| `src/core/Utf8NamesCodec.h`             | `Names` struct                         | Player, 128 city, 8 player-ship UTF-8 fields                                                                                                          |
| `src/core/Utf8FormatName.h/.cpp`        | 7–13, 42–                              | NameRecord typed UTF-8 conversion contract                                                                                                            |
| `src/core/TextFormat.h`                 | 39–63, 65–129, 184–190                 | Legacy token kinds and typed UTF-8 argument constructors                                                                                              |
| `src/core/TextFormat.cpp`               | 363–415, 420–, 507–877, 1175–          | Legacy output mirroring, atomic UTF-8 APIs, OnTextFormatted hook                                                                                      |
| `src/duel/Duel.h`                       | 115–140                                | Owning String fields and choice/result data in DuelOptions                                                                                            |
| `src/game/Challenge.cpp/.h`             | 38, 193                                | Static pirate-hunter string definition/declaration                                                                                                    |
| `docs/formatter-package-3-inventory.md` | §§1–3, 6, 9                            | Original source inventory, limitations, lexical chain groups and general test recommendations; its recorded baseline differs from this audit baseline |
| `src/game/GameGlobals.h` | 135–148 | Declaration of `g_deliveryMissions`, distinct from `g_missions`. |
| `src/game/GameState.cpp` | 178–184 | `InitializeGameData()` reaches `ResetPlayer(true, RST_LoseEverything)` during new-game initialization. |
| `src/game/SaveGame.cpp` | 262–270 | Reset fills `g_missions` and `g_deliveryMissions` with `0xFF`; inactive new-game state. |
| `src/game/SaveGame.cpp` | 362–398 | `LoadOrSaveGameCore()` reads/writes the whole array, including `SV_LoadOld`. |
| `src/game/MonthlyUpdate.cpp` | 31–36, 75–90 | `MarkDeliveryMissionShip()` and invasion `SpawnDeliveryMissionsNearPlayer()` operate on `Mission`, not `g_deliveryMissions`. |
| `src/game/MonthlyUpdate.cpp` | 281–307 | Reads existing delivery records, applies selected outcomes and deactivates them; no active record creation is shown. |
| `localization/ru/text.ini`              | Token sections in §6                   | Real token kinds, list lengths and linked variables                                                                                                   |

## **12. Финальное заключение**

Package 3D — принятый read-only аудит 84 прямых операций `VisitTavern`, а не механическая замена 84 вызовов. Основные риски и цепочки зафиксированы: bartender prefix с append/replacement helper-ами; villain-report сообщения с окнами и quest/map consumers; ownership `DuelOptions`; barmaid rumour loop с RNG и ship mutations; traveler branches с повторным использованием буфера и gameplay side effects.

B1 скорректирован: текущий baseline не устанавливает происхождение активных `g_deliveryMissions` записей и не доказывает контракт `ship` для сохранённой записи `MT_NationAttacksTown`. Аргумент одновременно попадает в `@NATIONALITY` и общий `SF_Rumoured` postlude; OOB не подтверждён. До появления исторического producer/source или provenance-confirmed save этот узкий контракт остаётся unresolved.

Аудит принят аналитически, но Package 3D **не готов к реализации**. Раздел 10 не содержит implementation assignment. Все 37 сценариев §9 — предлагаемый production-linked test plan; они не запускались. Общий аналитический gate проекта остаётся открытым до завершения Package 3E, disposition 35 residual operations, согласования межпакетных зависимостей и явного одобрения консолидированного плана владельцем.

**Результат:** read-only аудит принят; source/tests/assets/runtime не изменялись. B1 остаётся открытой зависимостью; implementation не авторизована.
