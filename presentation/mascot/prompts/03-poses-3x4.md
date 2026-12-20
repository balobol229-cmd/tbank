# 03 — POSES 3×4: лист поз в полный рост для слайдов (основной набор)

К промту приложить hero из `00` как референс. Один вызов = 12 поз; риск дрейфа между
ячейками выше, чем у одиночных (`04`), зато быстро. Если лист не сошёлся — перегенерировать
позы по одной из `04`. Нарезка на отдельные PNG с transparent-полями — после генерации
(скриптом/вручную), файлы: `presentation/mascot/assets/barsik-pose-NN-<slug>.png`.

```text
The attached image is a single chibi cat character. Produce a 3 columns by 4 rows sprite sheet of TWELVE FULL-BODY POSES of that same character. The character is a cute chibi warm brown tabby cat with soft chocolate-brown fur, a cream muzzle and chest, darker brown stripes on the forehead and tail, a small pink nose, big amber eyes with bright white catchlights, and a bright yellow bandana tied around the neck with a small yellow shield-shaped pendant hanging at the knot, bearing a single bold black capital letter T. Copy the character from the attached image exactly: same colours, same markings, same line weight, same big-head chibi proportions in every cell. Do not restyle, simplify or redraw it.

Cute storybook sticker art: clean bold black outlines with some weight variation, big expressive eyes each with a bright white catchlight, soft pink cheek blush, and warm saturated colours. Several tones per colour, textured tufted fur silhouette, not a smooth blob. Charming and playful. Not flat, not plain, not minimal. No photorealism, no heavy 3D gloss, no airbrushed gradients.

LAYOUT: 3 columns by 4 rows, evenly spaced, fully transparent background. In every cell the cat is FULL BODY (head, body, paws, tail), centred, the same size in all twelve cells, sitting ENTIRELY INSIDE its own cell with a wide empty gap on all four sides. Nothing may touch or cross a cell boundary; the tail stays inside the cell. Shrink equally in every cell if needed.

THE TWELVE POSES, left to right, top to bottom:
Row 1:
1. Standing facing the viewer, one front paw raised high in a hello wave, big friendly smile.
2. Sitting upright, one paw raised hopefully, ears up, hopeful pleading eyes looking up.
3. Standing, body turned three-quarters, walking toward the viewer with a determined happy face.
4. Curled up asleep on its side, eyes closed, peaceful, a small blue "z z z" above the head.
Row 2:
5. Crouched low with ears flattened, sad worried face, hugging its own tail, small and shy.
6. Sitting, reaching one front paw forward toward the viewer, warm inviting expression.
7. Sitting next to nothing, both paws raised up above the head in celebration, joyful grin.
8. Sitting alert, head slightly tilted, ears perked, curious thinking expression, looking up-left.
Row 3:
9. Standing proud with chest out, chin up, confident heroic pose, tail high.
10. Lying relaxed on its belly, front paws stretched forward, calm content face, slow blink.
11. Jumping in the air with all four paws spread, huge happy grin, ears flying.
12. Sitting, one paw raised in a goodbye wave, gentle closed-eye smile.

No held props in any cell, no floating symbols except the "z z z" in pose 4. No text, no labels, no borders between cells, no drop shadows, no background colour.
Square image, at least 1536x1536, PNG WITH A REAL ALPHA CHANNEL. The background must be genuinely transparent, not white.
```

## Карта поз → слайды (см. `../../00_plan_contracts_and_speech.md`)

| № | Поза | Слайд |
|---|---|---|
| 1 | wave hello | 01 титул |
| 5 | crouched shy | 02 проблема |
| 4 | asleep | 02 проблема (долгое ожидание) |
| 3 | walking | 03 цикл решения |
| 6 | paw forward | 04 живое демо («Забрать в семью») |
| 8 | thinking tilt | 05 Fair-AI |
| 9 | proud | 07 метрики/доказательства |
| 7 | celebration | 06 отчёт (собрали!) |
| 11 | jumping happy | 08 финал |
| 2, 10, 12 | hopeful / relaxed / goodbye | запасные, 08/титул |
