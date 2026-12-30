> **Запись в проект — 2026-12-29.** Отчёт прочитан и сверен с материалами второго аудита и текущим состоянием GitHub. Канонический baseline отчёта остаётся `ebd8bb9767d6d44934faae91ae3205a4ab5ef91b`; заявленный blob `b2ae561778c0acc622f5ee2c9941f1ed5a429714` и исходный инвентарь не переписываются.
>
> **Перекрёстная сверка.** Неопределённость о привязке `m_output` снимается вторым аудитом на том же baseline: `InitEngine` после `SelectDefaultLanguage(true)` и `LoadTokens("text.ini")` задаёт `m_output = g_strBuffer` и `m_outputSize = sizeof(g_strBuffer)`. Для R1 точный внешний префикс обнаружен в открытом PR #179: `You have rescued your long lost @RELATIVE! `; PR #179 на момент записи ещё не входит в `main`, поэтому совместимость должна быть проверена на обеих ветках — UTF-8 success и legacy fallback. Никакого предположения о том, что PR уже слит, нет.
>
> **Терминология цепей.** Четыре форматтерных AppendText-вызова FoundPerson — это строки 1008, 1013, 1016 и 1020. Обозначение R4 в схеме относится к отдельному пути `GiveMontalbanMission(1)` с последующим wrap уже накопленного текста, а не к пятому formatter-вызову.
>
> **Статус ревизии 2.** Текущий main 40bdef0aa5447ada927070a808b34df5954dbf8b повторно проверен; blob исходника совпадает с историческим. Provenance g_cityNames, домен specialItems, факты по R1-префиксу/вызывающему и счётчики R1–R4 закрыты. Каталоговый метод и ключи вычислены, но построчное членство Maroon-ключей в strings.tsv не наблюдалось. Контракт whole-chain fallback R1 при открытом PR #179 остаётся обязательным. Реализация и предложенные тесты не авторизованы/не исполнены. Подробности — в разделе Revision 2 ниже.

---

# Аудит UTF‑8‑миграции `src/scene/MaroonAndPrison.cpp` (read‑only)

**Репозиторий:** `knightofflamingsword-beep/pirates-archlinux`
**Baseline:** `ebd8bb9767d6d44934faae91ae3205a4ab5ef91b`
**Файл:** `src/scene/MaroonAndPrison.cpp` — 1149 строк, 48 659 байт.
**Контроль целостности:** SHA‑1 git‑blob, пересчитанный по полученному содержимому, = `b2ae561778c0acc622f5ee2c9941f1ed5a429714` — **совпадает с заданным blob**. Номера строк ниже канонические для этого blob.
**Инвентарь:** ровно **27** вызовов форматтера = **13 `SetText` + 14 `AppendText`** (подтверждено подсчётом).

Ничего не изменялось: исходники, тесты, документация, ресурсы, ветки, коммиты и PR не тронуты. Отчёт предназначен для ревью владельцем до начала реализации.

**Маркеры достоверности:** **[П]** — проверено по коду/документу репозитория; **[В]** — вывод из проверенных фактов; **[Н]** — не проверено, требует подтверждения.
*Методологическая оговорка:* `TextFormat.cpp` получен веб‑извлечением, которое местами убрало списки параметров лямбд; управляющий поток и контракты читаемы полностью, но точные номера строк `TextFormat.cpp` не цитируются. Номера строк приводятся только для blob‑верифицированного `MaroonAndPrison.cpp`. Базовый английский `text.ini` (resources submodule) не запрашивался; типы токенов подтверждены по `localization/ru/text.ini` [П], базовый набор считается зеркальным [В].

---

## 1. Полный инвентарь операций (27)

Обозначения путей: **N** = `SpendTimeInPrison` (обычный), **I** = `ServePrison` (Ironman, `PIRATES_MODERN`). Строки даны для обоих сайтов.

| # | Строка(и) | Функц. | Вид | Точный текст (с `\n` и хвостовыми пробелами) | Аргументы | Цепь |
|---|---|---|---|---|---|---|
| 1 | 218 | Maroon | Set | `You are marooned on a deserted island. ` | — | M1 |
| 2 | 220 | Maroon | App | `With the help of your handy @PROP1, you quickly signal a passing vessel and are rescued!\n` | `IT_ShipSignal` | M1 (level==1) |
| 3 | 225 | Maroon | App | `...@PROP2...rescued!\n` | `IT_ShipSignal` | M1 (level==2) |
| 4 | 418 | Maroon | Set | `@MONTH @NUM\n` | `g_elapsedGameTicks/TICKS_PER_MONTH%12`, `g_elapsedYears+g_eraStartYear` | M2 |
| 5 | 610 | PassPrisonMonth | Set | `@MONTH @NUM\n` | те же | P0 |
| 6 | 655 / 810 | I / N | Set | `A greedy guard offers to let you escape in exchange for a bribe of @NUM gold pieces.\n I'll pay.\n I'll stay.\n` | `bribe` | PB |
| 7 | 668 / 822 | I / N | Set | `As soon as the guard falls asleep you pick the lock of your cell with your handy @PROP1. ` | `IT_Lockpicks` | PL (level==1) |
| 8 | 673 / 827 | I / N | Set | `...@PROP2. ` | `IT_Lockpicks` | PL (level==2) |
| 9 | 677 / 831 | I / N | App | `Quietly avoiding the town guards, you attempt to sneak out of town!\n` | — | PL |
| 10 | 705 / 848 | I / N | Set | `The months pass slowly in @CITYNAME prison. ` | `g_cityNames[cityIndex]` | PW |
| 11 | 706 / 849 | I / N | App | `Late one night you manage to pry loose the bars of your prison window. ` | — | PW |
| 12 | 707 / 850 | I / N | App | `By avoiding the town guards, you may be able to sneak out of town!\n Sounds dangerous.\n I'll try it.\n` | — | PW |
| 13 | 732 / 873 | I / N | Set | `The months pass even more slowly in @CITYNAME prison, but finally your sentence is completed. ` | `g_cityNames[cityIndex]` | PR |
| 14 | 735 / 876 | I / N | App | `Many of your old crew are still in town and you head off for further adventures!\n` | — | PR |
| 15 | 1008 | FoundPerson | App | `(nRelativesFound&1) ? "'I have an amazing story to tell you.' he says. " : "...she says. "` | тернарник по чётности | R1 |
| 16 | 1013 | FoundPerson | App | `'While held captive I managed to obtain this piece of a map to the legendary lost city of the @LOSTCITY! ` | `g_player.nLostCitiesFound` | R2 |
| 17 | 1016 | FoundPerson | App | `I will trust this map to you for safekeeping.'\n` | — | R2 |
| 18 | 1020 | FoundPerson | App | `'Well, maybe some other time.'\n` | — | R3 |

*(Строки 6–14 продублированы в двух путях → 9+9=18 вызовов; плюс M1=3, M2=1, P0=1, R1–R3=4 → 27.)* [П]

### Обёртки и потребители (точные параметры)

| Цепь | Wrap | Строка(и) | Потребитель / бокс |
|---|---|---|---|
| M1 | `WordWrapToThreeLines(36)` | 229 | снимок `caption=g_strBuffer` (255–258) → `DrawLetterboxCaption(caption)` (389) после 4000 мс; `g_hudTextSize=100` (388) |
| M2 | — | — | **не отображается** (задокументированная oddity, `checks/lanes/scene.md` u035: «the island formats "@MONTH @NUM" … but never shows it») [П‑док] |
| P0 | — | — | `ShowMessageBox(g_hudWidth/16, g_hudHeight/16, "", 0, 1000мс, DrawPrisonScene, NULL, -1, 0, 0)` (612); колокол **до** SetText (609) |
| PB | `WordWrap(32,0)` | 658/813 | `ShowPrisonMessage()` (659/814) → выбор |
| PL | `WordWrap(32,0)` | 678/832 | бокс 679/833 (Continue); **повторный** бокс 689/840 после поимки — тот же буфер |
| PW | `WordWrap(32,0)` | 709/852 | бокс 710/855 → выбор; повторный бокс 720/863 после неудачного побега — тот же буфер |
| PR | `WordWrap(44,0)` | 736/877 | бокс 737/878 (Continue) |
| R1 | — | — | аппенд к **префиксу вызывающего** |
| R2 | `WordWrapToThreeLines(36)` | 1017 | бокс 1030 |
| R3 | **нет wrap** | — | бокс 1030 (текст не переносится — quirk) [П] |
| R4 | `WordWrapToThreeLines(36)` | 1024 | только `GiveMontalbanMission(1)` (1023) + wrap R1 |

`ShowPrisonMessage()` (599–603) = `ShowMessageBox(32, 32, "", 0, MESSAGE_BOX_NO_TIMEOUT, DrawPrisonScene, NULL, -1, 0, 0)`. Бокс воссоединения (1030) = `ShowMessageBox(g_hudWidth/16, g_hudHeight/8, "SNAP", 0, MESSAGE_BOX_NO_TIMEOUT, NULL, NULL, -1, 0, 0)`. Все y чётные → рамка диалога не рисуется. [П]

---

## 2. Логическая группировка и карта зависимостей

**Владение буфером.** `g_strBuffer[4096]`, `g_savedStrBuffer[4096]` — глобальные (`GameGlobals.h`) [П]. Форматтер пишет в `m_output` (в production == `g_strBuffer`, размер 4096 [В]; точка инициализации `m_output` не найдена в этом аудите [Н] — проверить `platform/WinMain.cpp`). `ShowMessageBox` читает `g_strBuffer`, сохраняет/восстанавливает его при закрытии и вокруг `drawScene` (`checks/lanes/messagebox.md` + `MessageBox.cpp`) [П]. `WordWrap*` правят `g_strBuffer` на месте. `DrawContinueButton` временно перезаписывает буфер с сохранением в `g_savedStrBuffer` [П].

**Границы цепей.** Legacy `AppendText` форматирует **отдельный фрагмент** и дописывает его в `m_output` с усечением по байтам (`FormatV`: `available = capacity-used-1`) [П]. Трансляция и `OnTextFormatted` выполняются **пофрагментно**, а не на целом сообщении. Следовательно ключи русского каталога — пофрагментные.

```
M1: Set(218) → [App(220)|App(225)] → WrapTo3(229) → snapshot caption(257) → DrawLetterboxCaption(389)
M2: loop{ ticks+=month; OnNewMonth(); Set(418) }           (буфер никем не читается)
P0: ticks+=month; OnNewMonth(); bell; Set(610); timedBox(612)
PB: Set(655/810) → Wrap(658/813) → box → choice0: gold-=bribe, EndPrisonScene, return
PL: [Set(668/822)|Set(673/827)] → App(677/831) → Wrap → box → EndPrisonScene → Sneak
        success: g_bOutOfPrison=1, return | fail: BeginPrisonScene → box(689/840, тот же буфер)
PW: Set(705/848) → App(706/849) → App(707/850) → Wrap → box → choice1: Sneak
        success: goto out | fail: BeginPrisonScene → DressInRags → box(720/863, тот же буфер)
        choice0: DressInRags
PR: Set(732/873) → App(735/876) → Wrap(44) → box → desertion rand → out: crew≥40, UpdateCrewAndCargoAllocation(0,1), EndPrisonScene, g_framesToSkip=1
R1: App(1008, префикс вызывающего) → ветвление:
   Montalban defeated/mission & cities<4: R2 App(1013)+App(1016)+WrapTo3(1017), giveMap=true
   Montalban defeated/mission & cities≥4: R3 App(1020)            (без wrap)
   иначе: GiveMontalbanMission(1)+WrapTo3(1024)
   → cancel Raymondo(1026–1029) → SNAP box(1030) → AddLogEvent(1031) → nRelativesFound++(1032) → GiveMapPiece(1034)
```

**Ключевые зависимости между цепями:**
- PL и PW используют **один и тот же буфер дважды** (бокс до побега и бокс после поимки). Миграция обязана сохранить это повторное потребление без переформатирования.
- R1 зависит от **внешнего префикса** `g_strBuffer`, установленного вызывающим (по `scene.md` u041 → `sailing/LandingParty`) [П‑док]; точная строка префикса [Н].
- M1 snapshot отделён от последующей перезаписи буфером M2.

---

## 3. Таблица токенов / типов аргументов

Типы из `localization/ru/text.ini` (CP1251) [П]:

| Токен | Type в ini | Kind | Аргумент в коде | Ожидаемый typed‑вид | Примечания |
|---|---|---|---|---|---|
| `@NUM` | `__NUM` | `TTK_NUMBER` | год `g_elapsedYears+g_eraStartYear`; `bribe` | `Utf8FormatArgument::Number(int)` | legacy‑случай `==1` остаётся литералом в ключе; здесь год≥1600, bribe≥100 → не срабатывает [В] |
| `@MONTH` | `__VAR` (12 значений) | `TTK_LIST` | `g_elapsedGameTicks/TICKS_PER_MONTH%12` | `ListIndex(std::size_t)` | значения CP1251, `valuesAreUtf8=false` → декодируются `Cp1251` в `FormatUtf8` |
| `@PROP1`/`@PROP2` | `__VAR` (17 значений, Link‑группа) | `TTK_LIST` | `IT_ShipSignal` / `IT_Lockpicks` (enum id предмета) | `ListIndex` | аргумент — **id предмета**, не уровень; уровень выбирает токен в исходнике. 17 = `SPECIAL_ITEM_COUNT` |
| `@CITYNAME` | `__PER` | `TTK_PERSON` | `g_cityNames[cityIndex]` (`NameRecord`) | `Name` через `Utf8FormatName::TryCreate(record)` | суффикс плейсхолдера `__MALE0`/`__FEMALE0` по полу записи; `nullopt` → fallback |
| `@LOSTCITY` | `__VAR` (4 значения) | `TTK_LIST` | `g_player.nLostCitiesFound` (0..3) | `ListIndex` | индекс города, который будет найден следующим |

`Character`/`__CHAR` и `__STR` в этих 27 операциях **не используются** — отдельный typed‑вид `Character` не требуется [П]. `NameRecord` передаётся по адресу Linux‑шаблоном `PassTextArgument` (`TextFormat.h`); тестовые таргеты защищают это `-Werror=non-pod-varargs` [П].

---

## 4. Анализ переходов состояния и RNG

### Сайты `rand()` (15) [П]
414 (граница месяцев острова, **перерисовывается каждую итерацию**), 455 (задержка крысы при `BeginPrisonScene`), 569/576/583 (анимация крысы в `DrawPrisonScene`), 666/820 (lockpick `rand()%2 < level`), 695/844 (первые месяцы `rand()%3+3`, **каждую итерацию**), 702/854 (дезертирство перед/после окна), 728/869 (месяцы приговора `rand()%6+6`, **каждую итерацию**), 739/880 (дезертирство после приговора).

### Критические факты
1. **Границы циклов месяцев рандомизируются на каждой итерации**, а не один раз при входе. Длина пребывания — не фиксированное значение; тесты с seeded RNG обязаны воспроизводить именно это. [П]
2. **Форматирование не потребляет RNG.** `FormatV/ExpandTokens/Translate/ResolvePlaceholders/OnTextFormatted` используют хэш (`hash*33+byte`), не `rand()`; пиратские вставки выбираются `hash%7`/`hash&3`. [П]
3. **`DrawPrisonScene` — источник RNG во время боксов.** Он передан как `drawScene` во все тюремные боксы (601, 612) и вызывает `rand()` крысы (569/576/583) пока бокс открыт. Число вытягиваний зависит от кадров/тайминга → в headless‑харнессе `DrawPrisonScene` должен быть детерминированным швом. Бокс воссоединения (1030) имеет `drawScene=NULL` → крысиного RNG нет. [П]
4. **Различие порядка RNG/состояния между путями** (намеренное, прокомментировано в 699–700):
   - **N:** PW форматируется и оборачивается (848–852), **затем** дезертирство `rand` (853–854), затем бокс (855).
   - **I:** дезертирство `rand` (701–702) **до** `SaveIronManPrison(WINDOW)` (703) и **до** форматирования PW (705).
   Поток RNG при одинаковых выборах совпадает, но состояние на момент сохранения отличается. Тесты должны проверять **порядок по каждому пути**, а не только суммы. [П]
5. **Ironman‑сохранения**穿插: `SaveIronManPrison` на стадиях BRIBE(644)/LOCKPICK_SNEAK(681)/MONTHS(693)/WINDOW(703)/WINDOW_SNEAK(712)/SENTENCE(724); `EndIronManPrison` (662/685/747). `ResumeIronManPrison` (750): стадии побега → `SetIronManForcedLoss` (sneak проигрывается сразу); SENTENCE → `DressPrisonerInRags`. Резюме на WINDOW переформатирует PW (метка перед SetText); резюме на LOCKPICK_SNEAK/WINDOW_SNEAK **не переформатирует** цепь (метки после цепей) → бокс после неудачи показывает устаревший буфер. Это существующее поведение — сохранить. [П]
6. **Отмена == «остаться».** `defaultOption=-1`, `noEscape=0`; Escape даёт `MBR_CANCELLED=-1`, что `!= BRIBE_CHOICE_PAY(0)` и `!= WINDOW_CHOICE_ESCAPE(1)` → ветка «остаться». [П]
7. Прочие побочные эффекты в точном порядке: `AddLogEvent(LE_PlayerMaroonedOrImprisoned, -1|cityIndex)`; `PassTime(TICKS_PER_MONTH/4)`; `ResetPlayer(false, RST_LoseEverything)` после сохранения позиции флагмана; `ReturnToMapAtCity`; `g_bOutOfPrison=1`; `UpdateCrewAndCargoAllocation(0,1)`; нижний порог экипажа 40; `g_framesToSkip=1`; `GiveMontalbanMission(1)`; `HandleMissionOutcome(raymondo, MS_Canceled)`; `AddLogEvent(LE_PlayerRescuedRelative, nRelativesFound)` **до** инкремента; `GiveMapPiece(MQ_LostCity, g_mapQuests[MQ_LostRelative].xPosLo/yPosLo, 1, 0)` — координаты карты родственника с типом MQ_LostCity (задокументированный quirk, сохранить). [П]

---

## 5. Контракт локали и fallback

**Legacy‑конвейер (пофрагментно)** [П]: `ExpandTokens` (LIST подставляется литерально; NUM/STR/CHAR/имена → плейсхолдеры при трансляции; `==1` литерал) → `Translate` (`hash*33+byte` по **signed char** расширенных узких байтов; промах → оставить расширенное) → `ResolvePlaceholders` (legacy‑резолвер берёт **одноцифровой** индекс `text[5]-'0'`; здесь ≤1 аргумента на фрагмент → безопасно) → `OnTextFormatted` (Pirate Day / Canadian) → ограниченная копия/аппенд в `m_output`.

**Typed UTF‑8 конвейер** (`FormatUtf8`/`FormatUtf8Literal` + `Utf8FormatBuffer.h`) [П]: валидация UTF‑8 источника; типизированная подстановка; legacy‑ключ ре‑кодируется в CP1251 (или 1252) для хэша; `LookupUtf8`; резолв плейсхолдеров с многозначными индексами и гибким gender‑суффиксом; **атомарные** `CopyUtf8TextToBuffer`/`AppendUtf8TextToBuffer` (при неудаче назначение не меняется; Append валидирует, что существующий префикс — валидный UTF‑8).

**Гейты, установленные принятыми миграциями** (TreasureMaps / Tavern / TownMenu / Governor / Shipwright) [П]:
`m_language==LANGUAGE_RUSSIAN` && `!g_bTalkLikeAPirateDay` && `m_output==destination` && `capacity==m_outputSize` && `m_stringTable==g_pStringTable` && `IsUtf8Catalogue()`. Любой отказ → **вся цепь** legacy. Флаг готовности на цепь; fallbackwhole‑chain, не пофрагментный (исключает смешение кодировок). Паттерн TownMenu: staging → `WrapTownUtf8Buffer` → `PublishTownUtf8Buffer` атомарно.

**Pirate Day / Canadian.** `g_bTalkLikeAPirateDay` ставится только для английских локалей 19 сентября (`SelectDefaultLanguage`); русский никогда не pirate‑day; Canadian `, eh?` — только английский. Гейт всё равно обязан проверять флаг (принятый паттерн). `OnTextFormatted` применяется к каждому фрагменту отдельно — UTF‑8‑путь не должен перехватывать pirate‑day. [П]

**Требования к fallback.** При любом отказе формата/копии/аппенда или гейта — повторно выполнить **точную** legacy‑цепь `SetText/AppendText` в `g_strBuffer`, сохранив порядок побочных эффектов; никакой частичной UTF‑8 публикации.

**Риск смешанного префикса (R1).** `AppendText(1008)` дописывает к буферу вызывающего. `AppendUtf8TextToBuffer` отвергнет CP1251‑префикс → вся цепь воссоединения должна уйти в legacy. Статус миграции вызывающего (`sailing/LandingParty`; открытый PR #179 трогает этот файл) определяет кодировку префикса — координировать. [П/Н]

---

## 6. Матрица тестового покрытия и headless‑ограничения

**Инфраструктура** [П]: `linux/tests/CMakeLists.txt` + харнессы `linux/tests/*.cpp` + `tests/*.py` (source‑contract и production‑linked, компилируют извлечённые функции). CTest‑имена `game.formatter_package_*`, `core.*`. Production‑linked таргеты компилируют **реальные** потребительские `.cpp` + реальный текстовый стек (`String/Utf8/Utf8Text/TextFormat/StringTable/Utf8FormatName/TextWrap/IniFile/TextFile`), узкие швы через `PIRATES_*_TESTING`, RU‑ресурсы через макросы `PIRATES_PACKAGE3A_RU_TEXT_INI/…STRINGS_TSV`, `PIRATES_LEGACY_CODEPAGE=1251`, `--gc-sections`, `-Werror=non-pod-varargs`.

**RNG‑швом подтверждён** [П]: `linux/compat/pirates_crt.h` — `#define rand PiratesRand`, `#define srand PiratesSrand`, `RAND_MAX 0x7fff`, per‑thread state от 1 (`linux/winshim/kernel.cpp`); `randcheck.cpp` фиксирует последовательность `srand(1)→41,18467,6334,26500,19169`. Прецедент детерминированного RNG — `-Wl,--wrap=PiratesRand` в package 3c. Применимо напрямую к `rand()` в `MaroonAndPrison.cpp`.

**Предлагаемый таргет** `maroon_prison_utf8_check`: реальные `MaroonAndPrison.cpp` + текстовый стек + `TextWrap.cpp` (+ опционально реальные `EventLog/Missions/Challenge/GameState/CrewAllocation`); швы: `ShowMessageBox`‑потребитель (захват текста + скрипт выбора), `DrawPrisonScene` (детерминированный), `SneakAroundTown` (скрипт), `OnNewMonth/PassTime/ResetPlayer/ReturnToMapAtCity` (счётчики/хуки), `GiveMapPiece/GiveMontalbanMission/HandleMissionOutcome` (spy), `MeasureTextScaled` (шрифт‑заглушка). Макрос `PIRATES_MAROON_PRISON_TESTING`. Переиспользовать `formatter_package_3a_test_support` / `utf8_name_lifecycle_stubs`.

| Сценарий | Покрытие | Тип |
|---|---|---|
| Russian UTF‑8 success (каждая цепь M1/P0/PB/PL/PW/PR/R1–R4) | реальный `FormatUtf8`+каталог+атомарная публикация | **production‑linked** |
| Non‑Russian legacy | гейт языка → точная legacy‑цепь | production‑linked |
| Pirate Day legacy | гейт флага → legacy, пофрагментный `OnTextFormatted` | production‑linked |
| Formatter failure / capacity failure / append‑prefix‑legacy (R1) | whole‑chain fallback, буфер не тронут частично | production‑linked |
| Choice pay/stay/escape/stay + **cancel==stay** | порядок вычета золота, `g_bOutOfPrison`, переходы | production‑linked |
| Sneak success/fail + повторный бокс (тот же буфер) | сохранение буфера между боксами | production‑linked |
| Normal vs Ironman: стадии, resume, forced‑loss, устаревший буфер | порядок `SaveIronManPrison`/`EndIronManPrison` | production‑linked |
| RNG‑порядок по путям (дезертирство до/после PW; границы месяцев per‑iteration) | seeded `PiratesRand` / `--wrap` | production‑linked |
| Side‑effect order (log→PassTime→ResetPlayer; GiveMapPiece координаты; nRelativesFound++ после log) | spy‑порядок | production‑linked |
| Границы: signal/lockpick 0/1/2; cities 0..3/≥4; чётность родственников; Montalban defeated/mission/none; Raymondo cancel | ветвление | production‑linked |
| Заморозка 27 вызовов, ширины 36/32/44, параметры боксов, порядок фрагментов, типы токенов из `text.ini`, наличие ключей каталога (hash33) | текстуальные ассерты | **source‑contract (python)** |
| Реальный рендер глифов, FFont‑измерение, анимации SceneModel, аудио, реальный input‑цикл MessageBox, реальный `SneakAroundTown`/`OnNewMonth`, SNAP‑текстура, letterbox | вне_scope | **untested engine/render** |

**Headless‑ограничения.** (1) Крысиный RNG `DrawPrisonScene` внутри боксов обязан быть нейтрализован/детерминирован. (2) Реальный цикл `ShowMessageBox` не исполняется — шов захватывает текст и возвращает скриптовый выбор. (3) `WordWrapToThreeLines` зависит от `MeasureTextScaled` (заглушка): проверять прогрессию ширины/число wrap‑вызовов, не пиксели. (4) `OnNewMonth/PassTime/ResetPlayer` — заглушки: ассерты на счёт/порядок вызовов, не на мировую симуляцию. (5) Ёмкость `g_strBuffer` 4096; `PIRATES_BUGFIX`‑размеры `savedText/frameText`. (6) Визуальный паритет не устанавливается.

---

## 7. Риски миграции и нерешённые вопросы

1. **Префикс R1** зависит от кодировки буфера вызывающего (`sailing/LandingParty`); координировать с PR #179. [Н]
2. **Покрытие каталога:** `strings.tsv` должен содержать пофрагментные ключи — смешанные (английский шаблон + ru LIST‑значения) для PROP/MONTH/LOSTCITY и плейсхолдерные для CITYNAME/NUM. Проверить `hash33` наличие до реализации; промах → legacy (английский текст в ru) — допустимо, но флаг. [Н]
3. **M2 никогда не показывается** (документировано) — мигрировать для консистентности, бокс не добавлять. [П]
4. **R3 без wrap**, **MQ_LostRelative‑координаты с MQ_LostCity**, **устаревший буфер при Ironman‑resume** — сохранить как есть. [П]
5. **Дубликаты N/I:** строки/аргументы/ширины идентичны, но порядок побочных эффектов/RNG/сохранений различается. **Не дедуплицировать побочные эффекты.** Общий *чисто‑форматирующий* хелпер допустим только с per‑call‑site fallback и сохранением порядка; рекомендованы per‑path хелперы либо параметризованный хелпер с тестами обоих путей. [П]
6. **Пофрагментный `OnTextFormatted`** (pirate‑day) — гейт обязан отключать UTF‑8‑путь. [П]
7. Legacy `ResolvePlaceholders` одноцифровой vs typed многоцифровой — здесь ≤1 аргумента/фрагмент, расхождения нет; отметить. [П]
8. **[Н]:** точка инициализации `m_output`; содержимое `g_cityNames` под ru (Latin vs Cyrillic — по аналогии с TreasureMaps ожидается Latin [В]); точная строка префикса воссоединения; максимум уровня `specialItems`==2 [В]; базовый английский `text.ini`.
9. `WordWrap` UTF‑8‑путь уже production (`TextWrap.cpp`, кодовые точки) — переиспользовать, не переписывать. [П]

---

## 8. Рекомендуемые ограниченные батчи и зависимости

| Батч | Содержание | Зависит от |
|---|---|---|
| **0** (prep) | Python source‑contract: заморозка 27 операций, ширин, параметров боксов, порядка эффектов; проверка ключей каталога; подтвердить `m_output`, префикс R1, кодировку `g_cityNames`. Без правок production. | — |
| **1** (seam) | Харнесс `maroon_prison_utf8_check` + швы; green legacy‑паритет (non‑russian/pirate‑day) **до** миграции. | 0 |
| **2** | Остров M1 (3 оп.) + M2 (1 оп.): typed + гейты + whole‑chain fallback; signal 0/1/2, capacity, pirate‑day. | 1 |
| **3** | `PassPrisonMonth` P0 (1 оп.): колокол до текста, timed‑box, нейтрализованный крысиный RNG. | 1 |
| **4** | PB (2 сайта) + PL (6 оп.): выбор/sneak‑швы, порядок вычета золота, повторный бокс, Ironman‑save порядок. | 2,3 |
| **5** | PW (6 оп.) + PR (4 оп.): RNG дезертирства по путям, DressInRags, порог экипажа, стадии/resume Ironman. | 4 |
| **6** | Воссоединение R1–R4 (4 оп.): валидация префикса, чётность, индекс LOSTCITY, порядок миссий, SNAP‑бокс, координаты GiveMapPiece; координировать с LandingParty. | 5 |

Каждый батч независимо ревьюится. **Не переоткрывать принятые аудиты** (TreasureMaps, Tavern, TownMenu, Governor, Shipwright, Intro, EventLog). Открытые PR #177/#178/#179 (LandBattleSetup HUD, Governor duel label, LandingParty dig‑result) не пересекать; #179 затрагивает файл‑вызывающий воссоединения → синхронизировать R1.

---

**Итог:** 27 операций полностью инвентаризованы и blob‑верифицированы; цепи, потребители, типы токенов, порядок RNG/состояния и контракт локали/fallback установлены по коду. Production‑linked покрытие достижимо через существующий CTest‑паттерн с реальным `MaroonAndPrison.cpp` + текстовым стеком и узкими швами (`DrawPrisonScene`, `ShowMessageBox`, `SneakAroundTown`, `MeasureTextScaled`, seeded `PiratesRand`). Ключевые риски — внешний префикс R1, покрытие каталога и намеренные quirk‑и, которые нельзя «исправлять». Отчёт готов к ревью владельцем; реализация не начиналась.

---

## Revision 2 — analytic gate closeout and current-main revalidation (2026-12-29)

**Current-main revalidation:** commit 40bdef0aa5447ada927070a808b34df5954dbf8b was checked independently of the historical audit baseline. GitHub Contents API returned the same source blob as the original audit: b2ae561778c0acc622f5ee2c9941f1ed5a429714 (48,659 bytes; 1,149 source lines). The historical baseline and line inventory are preserved. The lexical inventory remains **27 calls: 13 SetText + 14 AppendText**. No source, test, CMake, asset, resource, save-format, branch or runtime change is part of this audit record.

### Gate disposition

| Gate | Revision 2 status | Accepted finding / remaining boundary |
|---|---|---|
| 1. Russian catalogue keys, hashes and placeholder order | **Partially closed** | Hash/expansion method is verified by exact catalogue anchors; Maroon keys are computed. Exact Maroon row membership is not observed because the available extractor exposes only the head window of strings.tsv. The production contract test must read raw text.ini (CP1251), especially for inline LIST values. |
| 2. g_cityNames[cityIndex] provenance and encoding | **Closed** | Modern Russian LoadCityNames loads CityNames_UTF8_ENU.txt first and falls back to CityNames_ENU.txt. NameTableText::DecodeUtf8Lines decodes UTF-8 input into the CP1251 legacy representation; PublishCityNames publishes that record, including gender/plural, to g_cityNames. Utf8FormatName::TryCreate(g_cityNames[city]) is therefore the correct bridge. The city portion of Utf8NamesStore supports synchronization/save reconciliation; these consumers still read the legacy mirror. The gender-dependent PW/PR token forms require male and female branches. |
| 3. specialItems domain for IT_ShipSignal / IT_Lockpicks | **Closed** | eItemLevel is {0,1,2} (IL_None, IL_Basic, IL_Advanced); SPECIAL_ITEM_COUNT=17, IT_Lockpicks=15 and IT_ShipSignal=16. Tavern purchase increments through 0→1→2 and excludes already-advanced items. Maroon's ==1 / ==2 branches cover every nonzero level; level 0 contributes no rescue fragment. @PROP1 / @PROP2 receive item IDs 15/16, not levels. |
| 4. R1 caller prefix and interaction with PR #179 | **Facts closed; integration contract remains binding** | LandingParty.cpp::MoveLandingParty calls SetText("You have rescued your long lost @RELATIVE! ", nRelativesFound) before the rescue animation. The Mendoza daughter path passes bOfferLostCityMap=false and does not enter R1–R4. PR #179 is still **open / not merged**, head 284765005de4a380b71dc10133b3533d9d372b42, base ebd8bb9767d6d44934faae91ae3205a4ab5ef91b; its migrated R1 prefix is not in current main. If caller formatting succeeds as UTF-8 but callee typed formatting later fails, a legacy AppendText would mix CP1251 bytes into the UTF-8 prefix. Whole-chain fallback must regenerate the known caller prefix in legacy form (using the literal and nRelativesFound) before replaying callee fragments, or move prefix ownership into the callee chain. Coordinate the choice with #179 before any R1 implementation. |
| 5. R1–R4 operation counts | **Closed** | R1 = 1 AppendText; R2 = 2 AppendText plus WordWrapToThreeLines(36); R3 = 1 AppendText with no wrap; R4 = 0 formatter operations and wraps the already-built R1 buffer after GiveMontalbanMission(1). Reunion total = four formatter operations. |
| 6. m_output initialization | **Previously closed; not re-investigated** | Same-baseline InitEngine evidence establishes the formatter output pointer/capacity. The current source was not re-audited for this item and does not contradict that evidence. |

### Hash method and catalogue evidence

The legacy route expands tokens before hashing. The hash is hash = hash * 33 + (signed char)byte over the expanded narrow bytes. Inline LIST values (@MONTH/@PROP1/@PROP2/@LOSTCITY, and the other inline-list families) are inserted as raw CP1251 bytes even during translation; @__NUM<n> is used when the number is not 1; @CITYNAME__MALE0/FEMALE0 depends on the gender of the name record. Placeholder indices follow source order, with independent name/number/string counters.

Four exact VQ anchors validate the method, encoding and placeholder ordering: VQ-27 Wanted Criminal = 14822E12; VQ-45 Next = 002C831F; VQ-48 Exit = 0027E29A; VQ-35 Home port: @CITYNAME__MALE0 = 142D1E8F. The following Maroon keys were computed with the validated method; **computed key does not prove a row exists**:

~~~text
M1-open                 88C98EC1
M1-PROP1[16]            D7C7EB1F
M1-PROP2[16]            1F59443D
MONTH[0..11]            D0AF8A62 BBDA1B1A 48147AD6 32AD80F3
                        1A34AF3D 5F70D1B7 54B76735 CDA8C7C3
                        D5F49F29 C9586CDE BFA17D6F A85BD9A8
PB                      CBF9ACEA
PL-PROP1[15]            62D2121F
PL-PROP2[15]            8E57AFC3
PL-append               6E8FB54A
PW-set MALE/FEMALE      2148FE02 / 36C5490D
PW-append-1/2           84440E16 / C2BFDDD3
PR-set MALE/FEMALE      9E372386 / 0F0839D1
PR-append               0BDE5CB8
R1 he/she               9834794C / 0998E13F
R2-LOST[0..3]           AC91D269 7D617541 B4FB0BD6 734A4DBA
R2-append               C4497341
R3                      ED5A7199
~~~

**Important inline-LIST correction:** reconstructing VQ-41 from the canonical catalogue.tsv value did not match observed hash 025B3FF1. The key consumes the raw Value bytes from text.ini, which may differ in case or form from the normalized catalogue representation. Therefore, both Maroon and VillainQuests catalogue-contract tests must read raw text.ini as CP1251; catalogue.tsv alone is not authoritative for inline-LIST key reconstruction.

### Preserved control-flow and test plan

The 27 calls retain the original chains: M1 island opener/append branches; non-displayed M2; monthly prison loop; bribery PB; lockpick PL; ship-window PW; desertion PR; and reunion R1–R4. Normal/Ironman duplicate sites are text/argument/width-identical but differ in side-effect, RNG and save ordering; they must not be deduplicated. Fifteen rand() sites are present. Month-loop random draws happen on every iteration; formatting itself consumes no RNG. DrawPrisonScene can consume RNG inside message boxes, so headless tests need a deterministic seam. Preserve normal-vs-Ironman desertion ordering, cancel-as-stay behavior, Ironman resume/forced-loss behavior and the stale buffer on resume.

Proposed production-linked target: maroon_prison_utf8_check using real MaroonAndPrison.cpp, the real text stack and TextWrap.cpp, with narrow seams for message boxes, prison scene, sneaking, month/time/player transitions, map/mission helpers and text measurement; seed/wrap PiratesRand. Proposed batches MP-0 through MP-6 are: source/catalogue contract; legacy parity seam; M1/M2; P0; PB/PL; PW/PR; R1–R4. MP-0 must assert all 27 call sites, widths 36/32/44, message-box parameters, side-effect order, raw text.ini key membership, R1 prefix and city-name encoding. **None of these proposed tests has been executed.**

### Remaining items / implementation boundary

1. Exact membership of all Maroon computed keys in strings.tsv remains unobserved; MP-0 must establish it.
2. R1 whole-chain fallback must be coordinated with open PR #179 as described above.
3. No new runtime reachability claims are made for the preserved quirks; the audit does not authorize implementation.

## Current-main integration update — 2026-12-30

PR #179, which migrates the two LandingParty dig-result messages, is now merged at 8dccee7635208d86653fe29d550c088ab89c1923. Its current caller implementation deliberately keeps the external R1 rescue-relative prefix as legacy g_textFormatter.SetText("You have rescued your long lost @RELATIVE! ", ...) until the Maroon R1–R4 chain is migrated together. This confirms the safe current integration state: no UTF-8 prefix is published ahead of the still-legacy Maroon appends.

The original Revision 2 statements that #179 was open are historical as of the audit snapshot and are superseded by this update. The Maroon 27-operation inventory is unchanged. Exact row membership for computed Russian keys remains unobserved; before implementation, the catalogue contract must read the raw CP1251 text.ini values for inline LIST expansion. No Maroon production-linked scenario has been executed by this documentation update, and this record does not authorize or claim that migration.
