# Formatter Package 3F — принятый аудит

**Статус:** read-only анализ принят; не реализовано и не разрешено к реализации.  
**Baseline:** e5c2cc66c9fa67a8c6df719efb137b207a1d45a5.  
**Полный отчёт:** [docs/formatter-package-3f-exceptional-dialogues-audit.md](../../docs/formatter-package-3f-exceptional-dialogues-audit.md).

## Объём

33 прямых formatter operations:
- TownMenu::VisitMerchant — 3 SetText, шесть статических refusal strings.
- TownMenu::DivideLoot — 20 operations (6 SetText + 14 AppendText), включая распределение добычи, мораль, возраст, карьерные choices и месячные сообщения.
- TradeScreen prize-ship panel — 10 operations (7 SetText + 3 AppendText).

Оставшиеся отдельно стоящие residuals: TradeScreen «Your fleet is full» (1) и Shipwright refusal (1). Их Package 3F не охватывал.

## Принятые выводы

- VisitMerchant: шесть конкретных отказов выбираются по Indian / Pirate Haven / European enemy relations; общий NATIONALITY fallback использует allegiance игрока. g_textIndianNoRisk относится к TownLeaders, а не к VisitMerchant. Для выбранного отказа fallback обязан повторить тот же refusal.
- DivideLoot: перевод и lookup должны оставаться fragment-level; share calculation, \x01, special TTK_NUMBER=1, career choice indices, GetAgeLevel, FIX_DivideLootMorale и repeated RNG condition — часть совместимого поведения. Никакие игровые side effects не должны повторяться из-за formatting fallback.
- Prize panel: prize index = fleetSize - 1 опирается на подтверждённый префиксный инвариант [0,nShips). Инициализация, CaptureShip, удаление, MakeFlagship и NPC slot split сохраняют его в штатном игровом процессе. Загрузка повреждённого сохранения инвариант не валидирует и не нормализует.
- Prize crew calculation считает все слоты до prize, а prize учитывается отдельно. Keep/Sink и Close имеют игровые side effects.
- Ручные hash расчёты не являются runtime lookup проверками. Точная строка «Sail Damage: 1%» имеет bytes 53 61 69 6C 20 44 61 6D 61 67 65 3A 20 31 25 и hash 3410C5D8; ошибочная запись «Daile» удалена.

## Доказательства и ограничения

Исходники и русские таблицы статически проверены на baseline. Существующая test configuration исключает реальные VisitMerchant/DivideLoot через test stub; требуется production-linked coverage. Предложенные тестовые сценарии не запускались. Нет runtime formatter проверки, запуска игры или visual parity.

Package 3F принят аналитически, но implementation gate остаётся закрытым до Package 3E, disposition двух остаточных операций и явного согласования владельца.
