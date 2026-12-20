# 05 — Игрушки и предметы (отдельные генерации, тот же стиль)

> Основной способ — ОДИН лист 3×4 со всеми игрушками сразу: `05b-toys-sprite-3x4.md`.
> Этот файл — запасной вариант для перегенерации отдельной игрушки, если она поплыла в листе.

Каждая игрушка — отдельный вызов, один объект по центру кадра (~70% высоты),
полностью на прозрачном фоне. Стиль тот же, что у кота (абзац ниже уже в промте).
Файлы: `presentation/mascot/assets/toy-<slug>.png`. Вставляются на слайды рядом
с котом или отдельно как декоративные пятна (пропорционально, без фикс-px — Зона 1).

## Шаблон

```text
A single <ОБЪЕКТ>, cute storybook sticker art: clean bold black outlines with some weight variation, warm saturated colours, several tones per colour, textured details, charming and playful, full of small appealing details. Not flat, not plain, not minimal. No photorealism, no heavy 3D gloss, no airbrushed gradients.

The object is centred, fills about 70% of the frame height, with a wide empty transparent margin on all four sides, nothing touches the image edge. Fully transparent background. No characters, no hands or paws holding it, no text, no labels, no borders, no drop shadows, no background colour. Square image, at least 1024x1024, PNG WITH A REAL ALPHA CHANNEL. The background must be genuinely transparent, not white.
```

## Готовые объекты (подставить вместо <ОБЪЕКТ>)

| Файл | Подстановка | Слайд |
|---|---|---|
| `toy-yarn` | `ball of bright yellow yarn with a loose yarn strand curling out of it` | 01, 08 |
| `toy-mouse` | `small grey plush toy mouse with pink ears and a long pink tail` | 02 |
| `toy-house` | `small cozy cat house with a warm yellow pitched roof, round doorway and a tiny heart-shaped window` | 03, 08 |
| `toy-collar` | `black collar with a small yellow shield-shaped tag bearing a single bold black capital letter T` | 04 |
| `toy-jar` | `glass donation jar filled with gold coins and a big red heart inside it` | 06 |
| `toy-receipt` | `paper receipt with a long printed list and a small green checkmark seal, no readable text` | 06 |
| `toy-paw` | `single cute paw print in warm brown with a smaller yellow heart in the pad` | 05, 08 |
| `toy-feather` | `feather wand toy with a wooden stick, string and a fluffy yellow feather` | запас |
| `toy-fish` | `small teal fish-shaped plush toy with a smiling face` | запас |
