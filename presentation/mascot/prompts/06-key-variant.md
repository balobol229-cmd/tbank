# 06 — Вариант без прозрачности (зелёный ключ вместо alpha)

Применять, если image-инструмент НЕ умеет возвращать прозрачный фон.
Правило page-mascot: **убрать каждое упоминание прозрачности из промта**, иначе модель
нарисует серо-белую шахматку. Два варианта не смешивать, оба листа/все картинки одного
персонажа — одним способом.

## Две замены в любом промте из 00–05

1. `fully transparent background` →
   `a solid flat pure bright green (#00FF00) background filling the whole frame`
2. Заключительные строки про прозрачность →

```text
No text, no labels, no borders, no drop shadows. The background is one flat uniform pure bright green (#00FF00) covering the entire canvas edge to edge, with no gradient, texture, pattern or checkerboard, and nothing else on it. Square image, at least 1024x1024.
```

Для промтов с референсом (+`01`/`02`/`03`/`04`) добавить после описания персонажа:
`Draw it on the same solid pure bright green (#00FF00) background described below.`

## После генерации: вырезать зелёный и проверить

```bash
SKILL=~/.gemini/config/skills/page-mascot
python3 $SKILL/scripts/key.py presentation/mascot/characters/barsik/directions.png --in-place
python3 $SKILL/scripts/screen.py presentation/mascot/characters/barsik/directions.png presentation/mascot/characters/barsik/reactions.png
# для одиночных поз/игрушек — key.py по каждому файлу в presentation/mascot/assets/
```

`screen.py` напечатает диагноз: `alpha: ok` / `solid #02F902 background — key.py can
remove it` / `painted checkerboard — redraw` / `opaque background — redraw`.
Последние два чинить нельзя — перегенерация с правильным вариантом промта.

## Строгий формат (только если делаем 01+02): сборка и проверка

```bash
SKILL=~/.gemini/config/skills/page-mascot
cd presentation/mascot   # scripts читают characters/<name>/ от текущей папки... 
python3 $SKILL/scripts/mascot.py barsik --skip-generate --dest ../public/mascots
```

> Уточнение: `mascot.py/build.py` берут путь из текущей рабочей папки (`characters/`,
> `public/mascots/`). Запуск из корня репозитория положит сорцы в `characters/barsik/` —
> тогда при сохранении генераций класть туда. Один из двух вариантов зафиксировать
> перед генерацией, не смешивать.

Глазами (обязательно, метрики это не ловят): кропнуть ячейки `left`/`right` листа
directions — левая должна смотреть влево зрителя. Если лист зеркальный — не перегенерировать,
а свапнуть внешние колонки (код — в `page-mascot/reference/design-rules.md`).
