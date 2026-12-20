# 05b — ВСЕ игрушки ОДНИМ листом 3×4 (основной способ, одна генерация)

Кидается агенту **одним сообщением** (референс не нужен — стиль задан словами).
Результат: `presentation/mascot/assets/toys-sprite-3x4.png` — потом я разрежу его
на 12 отдельных PNG с прозрачными полями (`toy-<slug>.png`, имена — в карте ниже).
Отдельные вызовы по игрушке (`05-toys-and-props.md`) — только запасной вариант,
если в листе что-то поплыло.

```text
Generate a 3 columns by 4 rows sprite sheet of TWELVE cute cat toys and pet props, one object per cell, all in the same art style: cute storybook sticker art, clean bold black outlines with some weight variation, warm saturated colours, several tones per colour, textured details, charming and playful, full of small appealing details. Not flat, not plain, not minimal. No photorealism, no heavy 3D gloss, no airbrushed gradients.

LAYOUT: 3 columns by 4 rows, evenly spaced, fully transparent background. Each object is centred in its own cell, fills about 70% of the cell height, and sits ENTIRELY INSIDE its cell with a wide empty gap on all four sides. Nothing may touch or cross a cell boundary, and no object may bleed into the neighbouring cell. Same visual scale for all twelve objects. NO borders or lines between cells -- the grid is invisible, objects float on transparency.

THE TWELVE OBJECTS, left to right, top to bottom:
Row 1:
1. A ball of bright yellow yarn with a loose yarn strand curling out of it.
2. A small grey plush toy mouse with pink ears and a long pink tail.
3. A small teal fish-shaped plush toy with a simple smiling face.
4. A feather wand toy: wooden stick, string, and a fluffy yellow feather.
Row 2:
5. A small cozy cat house with a warm yellow pitched roof, a round doorway and a tiny heart-shaped window.
6. A black collar with a small yellow shield-shaped tag bearing a single bold black capital letter T.
7. A glass donation jar filled with gold coins and a big red heart inside it.
8. A paper receipt with wavy printed lines and a small green checkmark seal, no readable text.
Row 3:
9. A single cute paw print in warm brown with a smaller yellow heart in the pad.
10. A yellow food bowl filled with small heart-shaped brown treats.
11. A coral-red heart-shaped cushion pillow.
12. A small cat scratching post wrapped in sisal rope with a round yellow platform on top.

No characters, no animals, no hands or paws holding anything. No text (except the single letter T on object 6), no labels, no drop shadows, no background colour.
Square image, at least 1536x1536, PNG WITH A REAL ALPHA CHANNEL. The background must be genuinely transparent, not white.
```

## Карта ячеек → файлы и слайды (после нарезки)

| № | Объект | Файл | Слайд |
|---|---|---|---|
| 1 | клубок жёлтой пряжи | `toy-yarn.png` | 01, 08 |
| 2 | плюшевая мышь | `toy-mouse.png` | 02 |
| 3 | рыбка-плюш | `toy-fish.png` | запас |
| 4 | махало с пером | `toy-feather.png` | запас |
| 5 | домик с жёлтой крышей | `toy-house.png` | 03, 08 |
| 6 | ошейник со щитом-T | `toy-collar.png` | 04 |
| 7 | банка пожертвований | `toy-jar.png` | 06 |
| 8 | чек с галочкой | `toy-receipt.png` | 06 |
| 9 | лапка с сердечком | `toy-paw.png` | 05, 08 |
| 10 | миска с сердечками | `toy-bowl.png` | 03 |
| 11 | подушка-сердечко | `toy-heart-pillow.png` | запас |
| 12 | когтеточка | `toy-scratcher.png` | запас |

Проверка после генерации (твоя, 30 секунд): все 12 объектов на месте, ни один не
касается краёв своей ячейки и не залезает к соседу, буква T на ошейнике одна и читается.
Если инструмент без прозрачности — тот же текст с заменами из `06-key-variant.md`.
