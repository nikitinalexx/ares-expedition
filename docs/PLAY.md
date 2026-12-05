# PLAY - как запустить сегодняшнего чемпиона и поиграть против него в браузере

Короткая инструкция для владельца. Единственная точка правды о том, **кто** сегодня чемпион —
`D:/ares/CURRENT_CHAMPION.txt`; `tools/play_web.ps1` читает этот файл при старте, поэтому «сегодняшний игрок»
подставляется сам и вписывать пути руками не нужно.

## Что такое сложность «Test» в клиенте

Клиент при выборе **Test** отправляет `POST /game/new` с компьютером `AGENT_V2` (`newGame.component.ts`).
`AGENT_V2` играет **второй набор моделей** (`-Dares.agent.models2`, `valueModel2`, `phase2`, `mulligan2`), и
`play_web.ps1` указывает этот набор на текущего чемпиона. То есть **Test = чемпион** (тот же игрок, что играет
за `AGENT` в ячейках лиги).

## Запуск (два терминала)

Нужен PostgreSQL на `localhost:5455`, база `ares_db`, профиль `local`
(`src/main/resources/application-local.properties`). Если вы уже играли локально — он поднят, шаг 1 пропустить.

**Терминал 1 - бекенд:**

```powershell
cd C:\Users\user\IdeaProjects\ares-expedition
powershell -ExecutionPolicy Bypass -File tools/play_web.ps1
```

Скрипт печатает первой строкой, кого он обслуживает:

```
Serving: 2026-12-06_aligned (D:/ares/bundles/2026-12-06_aligned)
Policy:  .../models/policy
Value:   .../models/value_1,.../value_2,.../value_3
```

**Терминал 2 - клиент:**

```powershell
cd C:\Users\user\IdeaProjects\ares-expedition\frontend
npm ci          # только при первом запуске (или после смены package.json)
npx ng serve    # быстрый вариант: npm run ng -- serve
```

Открыть **http://localhost:4200**, выбрать сложность **Test**, создать игру.

## Проверки

- **Кто играет**: строка `Serving: ...` в терминале 1 или `py -3 ml/current_champion.py`.
- **Какой уровень**: у `AGENT` и у `Test` одна и та же модель, так что разницы быть не должно. Текущая запись:
  `2026-12-05_phase1` - **+3.1 [1.8, 4.5]** над `2026-12-04_planmix` (свап, 5 000 игр, L491) и
  **56.7 % [55.6, 57.8] против NETWORK** (8 000 игр, две выборки, L507). Линия против NETWORK на этом движке:
  41.8 -> 50.1 -> 51.5 -> 52.0 -> 53.9 -> **56.7**.
- **Вероятность в UI** считается отдельным «outcome»-критиком (`-Dares.agent.valueModel.display`), он **не**
  участвует в выборе хода — это только индикатор.

## Если что-то не так

| симптом | причина и что делать |
|---|---|
| `Serving:` печатает не того игрока | пойнтер не переведён: `py -3 ml/current_champion.py --set D:/ares/bundles/<новый>` |
| `Port 8080 was already in use` | старый бекенд жив: закрыть его (или `Get-Process java \| Stop-Process`) |
| бекенд падает на `Connection refused` | не поднят PostgreSQL на 5455 / нет базы `ares_db` |
| клиент не видит бекенд | `ng serve` должен быть запущен из `frontend/`; бекенд слушает 8080 |
| первый старт долгий | `mvn spring-boot:run` собирает классы; дальше запускается за секунды |

**Смена чемпиона требует перезапуска только бекенда** (модели грузятся один раз при старте). Клиент
перезапускать не нужно.

## Откуда берётся чемпион (для справки)

`D:/ares/bundles/<имя>/` содержит `RUN.json` (флаги), `models/` (policy, value_1..3, phase, mulligan),
`RECIPE.md` (из чего собран и чем измерен) и `NOTES.md` (что и почему менялось). Список измерений — `docs/LEDGER.md`.
