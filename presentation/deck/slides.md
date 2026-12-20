---
theme: default
layout: default
addons:
  - slidev-addon-gsap
colorSchema: light
canvasWidth: 980
aspectRatio: 16/9
fonts: false
title: Дай Лапу — Пристройство животных и прозрачная помощь
---

<!-- ==================== SLIDE 01: TITLE (YELLOW) ==================== -->
<div class="t-slide t-slide--yellow">
  <div class="t-meta !justify-start gap-2.5">
    <span class="t-eyebrow">Хакатон Т-Банка · Минск</span>
    <span class="text-[12px] font-medium text-[#111111]/75">ASP.NET Core 10 · SQLite · Telegram-бот</span>
  </div>
  <div class="flex-1 min-h-0 flex items-center justify-between gap-8 mt-2">
    <div class="flex flex-col items-start justify-center flex-1 min-w-0">
      <div class="text-[80px] font-bold leading-[0.96] tracking-[-0.03em] text-[#111111] m-0">
        Дай Лапу
      </div>
      <div class="mt-5 px-5 py-3 rounded-[16px] bg-[#111111] text-[#FFDD2D] text-[18px] font-bold leading-[1.3] max-w-[510px]">
        Сервис пристройства животных и прозрачной благотворительности
      </div>
      <p class="mt-5 text-[15px] font-medium text-[#2A2A2D] max-w-[510px] leading-[1.5]">
        Веб-платформа, Fair-AI «Второй шанс» и Telegram-бот <strong>@Adome67bot</strong> —<br/>единый цикл от поиска питомца до честного отчёта.
      </p>
      <div class="mt-7">
        <div class="text-[11px] font-bold uppercase tracking-widest text-[#111111]/55 mb-2">Команда в Telegram</div>
        <div class="flex flex-nowrap gap-1.5">
          <a class="t-tg-chip !px-3 !py-1 !text-[12px]" href="https://t.me/rustyspy" target="_blank">@rustyspy</a>
          <a class="t-tg-chip !px-3 !py-1 !text-[12px]" href="https://t.me/xxatope" target="_blank">@xxatope</a>
          <a class="t-tg-chip !px-3 !py-1 !text-[12px]" href="https://t.me/GlaDOSvlaDOS" target="_blank">@GlaDOSvlaDOS</a>
          <a class="t-tg-chip !px-3 !py-1 !text-[12px]" href="https://t.me/Gray_Pikachu" target="_blank">@Gray_Pikachu</a>
          <a class="t-tg-chip !px-3 !py-1 !text-[12px]" href="https://t.me/yaszdlcv" target="_blank">@yaszdlcv</a>
        </div>
      </div>
    </div>
    <div class="w-[320px] h-[340px] shrink-0 flex items-center justify-center">
      <img src="/assets/mascot/barsik-wave.png" alt="Барсик — маскот Дай Лапу" class="w-full h-full object-contain" />
    </div>
  </div>
</div>

<!--
Тайминг: 0:00 – 0:20 (20 сек)
[На экране сразу] Титульный слайд со статичным Барсиком и 5 ссылками команды.
«Привет! Мы команда „Дай Лапу“. За 2 часа хакатона собрали платформу, которая помогает животным из приютов быстрее находить дом, а людям — помогать деньгами прозрачно, прямо в вебе и Telegram-боте @Adome67bot.»
-->

---

<!-- ==================== SLIDE 02: PROBLEM (WHITE) ==================== -->
<div class="t-slide t-slide--white">
  <div class="t-header">
    <div class="t-meta">
      <span class="t-eyebrow">02 · Проблема</span>
    </div>
    <h1 class="t-title">Почему питомцы застревают в приютах</h1>
    <p class="t-sub">Три барьера, из-за которых животные ждут хозяев месяцами, а сборы теряют доверие</p>
  </div>
  <div class="grid grid-cols-3 gap-4 flex-1 min-h-0 items-stretch">
    <div v-click="1" class="t-card--gray flex flex-col justify-between p-4">
      <div>
        <span class="t-step-num t-step-num--dark">1</span>
        <div class="text-[20px] font-bold text-[#111111] leading-tight mt-3 mb-2">
          Невидимые питомцы
        </div>
        <p class="text-[13px] text-[#585958] leading-[1.45]">
          Взрослые, особенные и животные с тёмным окрасом проводят в приюте значительно больше времени, чем щенки и котята.
        </p>
      </div>
      <div class="pt-2.5 border-t border-[#DCDDE2] flex items-baseline justify-between">
        <span class="text-[11px] font-bold uppercase tracking-wider text-[#585958]">PetFinder аудит</span>
        <span class="t-kpi-num text-[22px] text-[#111111]">14 993</span>
      </div>
    </div>
    <div v-click="2" class="t-card--yellow flex flex-col justify-between p-4">
      <div>
        <span class="t-step-num t-step-num--dark">2</span>
        <div class="text-[20px] font-bold text-[#111111] leading-tight mt-3 mb-2">
          Перекос CTR-алгоритмов
        </div>
        <p class="text-[13px] text-[#222224] leading-[1.45]">
          Обычная лента по кликам усиливает неравенство: верх топа забирают самые «кликабельные» анкеты, а остальные остаются без показов.
        </p>
      </div>
      <div class="pt-2.5 border-t border-[#111111]/15 flex items-baseline justify-between">
        <span class="text-[11px] font-bold uppercase tracking-wider text-[#111111]/75">Индекс перекоса</span>
        <span class="t-kpi-num text-[24px] text-[#111111]">0.856</span>
      </div>
    </div>
    <div v-click="3" class="t-card--gray flex flex-col justify-between p-4">
      <div>
        <span class="t-step-num t-step-num--dark">3</span>
        <div class="text-[20px] font-bold text-[#111111] leading-tight mt-3 mb-2">
          Дефицит доверия к сборам
        </div>
        <p class="text-[13px] text-[#585958] leading-[1.45]">
          Люди готовы помогать деньгами на корм и лечение, но отказываются переводить в «общий котёл» без понятной разбивки и чеков.
        </p>
      </div>
      <div class="pt-2.5 border-t border-[#DCDDE2] flex items-center justify-between">
        <span class="text-[11px] font-bold uppercase tracking-wider text-[#585958]">Нужно</span>
        <span class="text-[12.5px] font-bold text-[#111111]">Честный отчёт</span>
      </div>
    </div>
  </div>
  <div class="mt-3 shrink-0">
    <div class="t-card--gray py-2.5 px-5 rounded-full w-full flex items-center justify-center gap-2">
      <span class="text-[12.5px] font-bold text-[#111111]">Факт каталога:</span>
      <span class="text-[12.5px] text-[#585958]">в обычной ленте по кликам покрытие каталога падает до <strong class="text-[#111111]">21.0%</strong> — почти 4 из 5 животных никто не видит.</span>
    </div>
  </div>
</div>

<!--
Тайминг: 0:20 – 0:55 (35 сек)
[Клик 1] Карточка 1: взрослые, больные и тёмные животные.
[Клик 2] Карточка 2 (жёлтая): перекос ленты по кликам (Gini 0.856, покрытие 21%).
[Клик 3] Карточка 3: отсутствие доверия к сборам без отчёта.
«Проблема в трёх вещах. Первое: взрослые, больные и тёмные животные застревают в приютах надолго. Второе: обычная лента по кликам усиливает перекос и показывает только милых щенков. Третье: люди готовы донатить, но не верят сборам без прозрачного отчёта.»
-->

---

<script setup lang="ts">
import { onMounted } from 'vue'
import { usePos, useTwo, useTl } from 'slidev-addon-gsap'

const pos = usePos()
const two = useTwo()
const tl = useTl()

onMounted(() => {
  const opts = { stroke: '#111111', linewidth: 2.2, head: 'stealth', radius: 6 }
  const a1 = two.front.mkPath(opts).M(pos('.s3-b1@r')[0].add(2, 0)).L(pos('.s3-b2@l')[0].sub(2, 0))
  const a2 = two.front.mkPath(opts).M(pos('.s3-b2@r')[0].add(2, 0)).L(pos('.s3-b3@l')[0].sub(2, 0))
  const a3 = two.front.mkPath(opts).M(pos('.s3-b3@r')[0].add(2, 0)).L(pos('.s3-b4@l')[0].sub(2, 0))

  tl.step()
    .from(a1, { end: 0, duration: 0.35, ease: 'power2.out' })
    .step()
    .from(a2, { end: 0, duration: 0.35, ease: 'power2.out' })
    .step()
    .from(a3, { end: 0, duration: 0.35, ease: 'power2.out' })
    .step()
})
</script>

<!-- ==================== SLIDE 03: SOLUTION LOOP (WHITE) ==================== -->
<div class="t-slide t-slide--white">
  <div class="t-header">
    <div class="t-meta">
      <span class="t-eyebrow">03 · Решение · MVP</span>
    </div>
    <h1 class="t-title">Единый цикл из 4 обязательных функций ТЗ</h1>
    <p class="t-sub">Каждый шаг работает от интерфейса до SQLite и надёжно сохраняет данные</p>
  </div>
  <div class="flex-1 min-h-0 flex flex-col justify-center">
    <div class="grid grid-cols-4 gap-8 items-stretch">
      <div class="s3-b1">
        <div class="t-card--yellow h-full flex flex-col gap-2.5 p-4">
          <div class="flex items-center justify-between">
            <span class="t-step-num t-step-num--dark">1</span>
            <span class="text-[10.5px] font-bold uppercase tracking-wider text-[#111111]/70">Каталог</span>
          </div>
          <div class="text-[15.5px] font-bold text-[#111111] leading-tight">Каталог + форма</div>
          <p class="text-[12.5px] text-[#222224] leading-[1.4]">
            36 стартовых питомцев с фото в SQLite, фильтры, поиск и форма «Отдать питомца».
          </p>
          <span class="mt-auto text-[11px] font-bold text-[#111111]">Веб + свайпер + бот</span>
        </div>
      </div>
      <div class="s3-b2">
        <div v-click="1" class="t-card--gray h-full flex flex-col gap-2.5 p-4">
          <div class="flex items-center justify-between">
            <span class="t-step-num">2</span>
            <span class="text-[10.5px] font-bold uppercase tracking-wider text-[#585958]">Отклик</span>
          </div>
          <div class="text-[15.5px] font-bold text-[#111111] leading-tight">«Забрать в семью»</div>
          <p class="text-[12.5px] text-[#585958] leading-[1.4]">
            Полная карточка с галереей фото и мгновенной отправкой заявки приюту.
          </p>
          <span class="mt-auto text-[11px] font-bold text-[#111111]">Отклик → чат при мэтче</span>
        </div>
      </div>
      <div class="s3-b3">
        <div v-click="2" class="t-card--gray h-full flex flex-col gap-2.5 p-4">
          <div class="flex items-center justify-between">
            <span class="t-step-num">3</span>
            <span class="text-[10.5px] font-bold uppercase tracking-wider text-[#585958]">Донат</span>
          </div>
          <div class="text-[15.5px] font-bold text-[#111111] leading-tight">Пожертвование</div>
          <p class="text-[12.5px] text-[#585958] leading-[1.4]">
            Перевод на питомца или общий фонд с именем, категорией и комментарием.
          </p>
          <span class="mt-auto text-[11px] font-bold text-[#111111]">Мгновенный пересчёт</span>
        </div>
      </div>
      <div class="s3-b4">
        <div v-click="3" class="t-card--dark h-full flex flex-col gap-2.5 p-4">
          <div class="flex items-center justify-between">
            <span class="t-step-num">4</span>
            <span class="text-[10.5px] font-bold uppercase tracking-wider text-[#FFDD2D]">Отчёт</span>
          </div>
          <div class="text-[15.5px] font-bold text-[#FFFFFF] leading-tight">Честный отчёт</div>
          <p class="text-[12.5px] text-white/80 leading-[1.4]">
            Раздельные поступления и расходы с чеками по 4 статьям и графиками динамики.
          </p>
          <span class="mt-auto text-[11px] font-bold text-[#FFDD2D]">Открыто для всех</span>
        </div>
      </div>
    </div>
  </div>
  <div class="mt-3 flex items-center justify-center gap-3 shrink-0">
    <span class="t-pill t-pill--yellow">4 / 4 обязательные функции ТЗ</span>
    <span class="t-pill">ASP.NET Core 10 + SQLite</span>
    <span class="t-pill">Веб-сервис + Telegram-бот</span>
  </div>
</div>

<!--
Тайминг: 0:55 – 1:25 (30 сек)
[Сразу] Шаг 1 — Каталог и форма.
[Клик 1] Стрелка + Шаг 2 — Карточка «Забрать в семью».
[Клик 2] Стрелка + Шаг 3 — Пожертвование.
[Клик 3] Стрелка + Шаг 4 — Честный отчёт.
«Мы объединили все четыре обязательные функции ТЗ в один сквозной цикл: каталог с формой добавления, карточка питомца с кнопкой „Забрать в семью“, пожертвование на питомца или фонд — и сразу честный отчёт, куда ушли средства.»
-->

---

<!-- ==================== SLIDE 04: LIVE DEMO (DARK) ==================== -->
<div class="t-slide t-slide--dark">
  <div class="t-header">
    <div class="t-meta">
      <span class="t-eyebrow">04 · Живое демо</span>
    </div>
    <h1 class="t-title">Проверяем в точном порядке жюри</h1>
    <p class="t-sub">Сценарии, которые проверяем на живой демонстрации</p>
  </div>
  <div class="grid grid-cols-12 gap-4 flex-1 min-h-0">
    <!-- Left: screenshots (0px sharp corners, exact aspect ratios) -->
    <div class="col-span-8 flex gap-3 min-h-0 h-full">
      <div class="flex-1 min-w-0 flex flex-col gap-3 min-h-0 h-full">
        <div class="t-shot-frame bg-white w-full aspect-[16/10] shrink-0">
          <img src="/assets/ui/ui-catalog.png" alt="Каталог Дай Лапу" class="w-full h-full object-cover" />
        </div>
        <div class="t-card--dark-glass flex-1 min-h-0 p-4 flex flex-col justify-center">
          <div class="text-[14px] font-bold text-white leading-tight">Веб-каталог и свайпер · SQLite</div>
          <div class="text-[12px] text-white/75 leading-snug mt-1">36 питомцев с фильтрами, карточками и живым поиском</div>
        </div>
      </div>
      <div class="t-shot-frame w-[196px] shrink-0 h-full">
        <img src="/assets/ui/ui-swiper.png" alt="Полноэкранный мобильный свайпер Дай Лапу" class="t-shot-img" />
      </div>
    </div>
    <!-- Right: 4 symmetric jury checklist cards -->
    <div class="col-span-4 flex flex-col justify-between gap-2.5 min-h-0 h-full">
      <div class="t-card--dark-glass flex-1 flex items-center gap-3 p-3">
        <span class="t-step-num">1</span>
        <div class="min-w-0">
          <div class="text-[14px] font-bold text-white leading-tight">Посмотреть питомца</div>
          <div class="text-[11.5px] text-white/75 leading-snug mt-0.5">Каталог / свайпы → карточка → «Забрать в семью»</div>
        </div>
      </div>
      <div v-click="1" class="t-card--dark-glass flex-1 flex items-center gap-3 p-3">
        <span class="t-step-num">2</span>
        <div class="min-w-0">
          <div class="text-[14px] font-bold text-white leading-tight">Добавить питомца</div>
          <div class="text-[11.5px] text-white/75 leading-snug mt-0.5">«Отдать питомца» + AI-улучшение → сразу в каталоге</div>
        </div>
      </div>
      <div v-click="2" class="t-card--dark-glass flex-1 flex items-center gap-3 p-3">
        <span class="t-step-num">3</span>
        <div class="min-w-0">
          <div class="text-[14px] font-bold text-white leading-tight">Пожертвовать 13 BYN</div>
          <div class="text-[11.5px] text-white/75 leading-snug mt-0.5">Категория «Корм» → сумма в отчёте обновилась</div>
        </div>
      </div>
      <div v-click="3" class="t-card--yellow flex-1 flex items-center gap-3 p-3">
        <span class="t-step-num t-step-num--dark">4</span>
        <div class="min-w-0 flex-1">
          <div class="text-[14px] font-bold text-[#111111] leading-tight">Сохранность данных</div>
          <div class="text-[11.5px] text-[#222224] leading-snug mt-0.5">После обновления и перезапуска все анкеты и донаты на месте</div>
        </div>
      </div>
    </div>
  </div>
</div>

<!--
Тайминг: 1:25 – 3:45 (140 сек · живое демо!)
[На экране сразу] Реальные скриншоты каталога и мобильного свайпера + шаг 1.
[Клик 1] Шаг 2: добавить питомца.
[Клик 2] Шаг 3: пожертвовать и увидеть сумму.
[Клик 3] Шаг 4: сохранность данных после перезапуска.
«Идём строго по чек-листу жюри. Открываем каталог и карточку питомца, жмём „Забрать в семью“. Добавляем нового питомца — он сразу появляется в каталоге. Жертвуем 13 BYN на корм — сумма в отчёте обновилась. Обновляем страницу и перезапускаем сервер: все данные сохранились.»
-->

---

<!-- ==================== SLIDE 05: CHARITY REPORT (WHITE) ==================== -->
<div class="t-slide t-slide--white">
  <div class="t-header">
    <div class="t-meta">
      <span class="t-eyebrow">05 · Прозрачность</span>
    </div>
    <h1 class="t-title">Честный отчёт: каждый рубль на виду</h1>
    <p class="t-sub">Раздельный учёт поступлений и расходов с чеками — пересчёт в реальном времени из SQLite</p>
  </div>
  <div class="grid grid-cols-12 gap-4 flex-1 min-h-0">
    <!-- Left: seed KPI block -->
    <div class="col-span-5 flex flex-col gap-3 min-h-0">
      <div class="t-card--yellow p-4 flex flex-col gap-2">
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-bold uppercase tracking-wider text-[#111111]/75">Стартовые данные (демо)</span>
          <span class="t-pill t-pill--black text-[10px]">не реальные деньги</span>
        </div>
        <div class="grid grid-cols-2 gap-3 pt-0.5">
          <div>
            <div class="t-kpi-num text-[38px] text-[#111111]">470</div>
            <div class="text-[12px] font-medium text-[#222224]">BYN собрано · 5 переводов</div>
          </div>
          <div v-click="1">
            <div class="t-kpi-num text-[38px] text-[#111111]">375</div>
            <div class="text-[12px] font-medium text-[#222224]">BYN потрачено · 4 расхода</div>
          </div>
        </div>
        <div class="pt-2 border-t border-[#111111]/15 flex items-baseline justify-between">
          <span class="text-[12.5px] font-bold text-[#111111]">Остаток в фонде</span>
          <span class="t-kpi-num text-[24px] text-[#111111]">95 BYN</span>
        </div>
      </div>
      <div v-click="2" class="t-card--gray p-3.5 flex-1 flex flex-col justify-between gap-2 min-h-0">
        <div class="text-[12.5px] font-bold text-[#111111]">Фиксированные статьи расходов</div>
        <div class="grid grid-cols-2 gap-2">
          <div class="bg-white border border-[#E0E1E3] rounded-[12px] px-2.5 py-2 flex items-center justify-between">
            <span class="text-[12px] font-medium">Корм</span>
            <span class="t-kpi-num text-[15px] text-[#111111]">200 BYN</span>
          </div>
          <div class="bg-white border border-[#E0E1E3] rounded-[12px] px-2.5 py-2 flex items-center justify-between">
            <span class="text-[12px] font-medium">Стерилизация</span>
            <span class="t-kpi-num text-[15px] text-[#111111]">120 BYN</span>
          </div>
          <div class="bg-white border border-[#E0E1E3] rounded-[12px] px-2.5 py-2 flex items-center justify-between">
            <span class="text-[12px] font-medium">Лечение</span>
            <span class="t-kpi-num text-[15px] text-[#111111]">85 BYN</span>
          </div>
          <div class="bg-white border border-[#E0E1E3] rounded-[12px] px-2.5 py-2 flex items-center justify-between">
            <span class="text-[12px] font-medium">Передержка</span>
            <span class="t-kpi-num text-[15px] text-[#111111]">65 BYN</span>
          </div>
        </div>
        <div class="text-[11.5px] text-[#585958]">
          Любой новый донат с сайта или из Telegram-бота сразу обновляет итоги.
        </div>
      </div>
    </div>
    <!-- Right: clean charity report screenshot -->
    <div class="col-span-7 flex flex-col min-h-0 h-full">
      <div class="t-shot-frame w-full h-full bg-white">
        <img src="/assets/ui/ui-charity-report.png" alt="Прозрачный отчёт благотворительности" class="t-shot-img" />
      </div>
    </div>
  </div>
</div>

<!--
Тайминг: 3:45 – 4:15 (30 сек)
[Сразу] 470 BYN собрано (демо) + скриншот отчёта.
[Клик 1] 375 BYN потрачено с чеками.
[Клик 2] 4 фиксированные статьи расходов и пересчёт в реальном времени.
«Прозрачность — отдельный раздел, а не просто счётчик. Поступления и расходы с чеками разложены по категориям: Корм, Лечение, Передержка, Стерилизация. Цифры сейчас — стартовые демо-данные (470 собрано, 375 потрачено, 95 остаток); любой новый донат мгновенно пересчитывает итоги.»
-->

---

<script setup lang="ts">
import { onMounted } from 'vue'
import { usePos, useTwo, useTl } from 'slidev-addon-gsap'

const pos = usePos()
const two = useTwo()
const tl = useTl()

onMounted(() => {
  const opts = { stroke: '#111111', linewidth: 2.2, head: 'stealth', radius: 6 }
  const l1 = two.front.mkPath(opts).M(pos('.s6-l1@b')[0].add(0, 2)).L(pos('.s6-l2@t')[0].sub(0, 2))
  const l2 = two.front.mkPath(opts).M(pos('.s6-l2@b')[0].add(0, 2)).L(pos('.s6-l3@t')[0].sub(0, 2))

  tl.step()
    .from(l1, { end: 0, duration: 0.35, ease: 'power2.out' })
    .step()
    .from(l2, { end: 0, duration: 0.35, ease: 'power2.out' })
    .step()
})
</script>

<!-- ==================== SLIDE 06: FAIR-AI SECOND CHANCE (WHITE) ==================== -->
<div class="t-slide t-slide--white">
  <div class="t-header">
    <div class="t-meta">
      <span class="t-eyebrow">06 · Своя идея · Fair-AI</span>
    </div>
    <h1 class="t-title">«Второй шанс»: умное ранжирование без перекоса</h1>
    <p class="t-sub">Поднимаем взрослых, особенных и тёмных питомцев — но только тем, кому они реально подходят</p>
  </div>
  <div class="grid grid-cols-12 gap-4 flex-1 min-h-0">
    <!-- Left: 3-layer vertical funnel with static GSAP anchor wrappers -->
    <div class="col-span-5 flex flex-col justify-between gap-4 py-0.5 min-h-0">
      <div class="s6-l1">
        <div class="t-card--gray p-3.5 flex items-start gap-3">
          <span class="t-step-num t-step-num--dark">1</span>
          <div>
            <div class="text-[14px] font-bold text-[#111111]">Жёсткие фильтры безопасности</div>
            <div class="text-[11.5px] text-[#585958] leading-snug mt-0.5">
              Город, вид, дети, аллергия, жильё — неподходящие пары отсекаются сразу.
            </div>
          </div>
        </div>
      </div>
      <div class="s6-l2">
        <div v-click="1" class="t-card--gray p-3.5 flex items-start gap-3">
          <span class="t-step-num">2</span>
          <div>
            <div class="text-[14px] font-bold text-[#111111]">Совместимость + TF-IDF + Rocchio</div>
            <div class="text-[11.5px] text-[#585958] leading-snug mt-0.5">
              Учитываем анкету человека и адаптируем ленту по его свайпам в реальном времени.
            </div>
          </div>
        </div>
      </div>
      <div class="s6-l3">
        <div v-click="2" class="t-card--yellow p-3.5 flex items-start gap-3">
          <span class="t-step-num t-step-num--dark">3</span>
          <div>
            <div class="text-[14px] font-bold text-[#111111]">Underdog Boost × Openness</div>
            <div class="text-[11.5px] text-[#222224] leading-snug mt-0.5">
              Поднимаем питомцев с высоким риском долгого ожидания тем, кто готов им помочь.
            </div>
          </div>
        </div>
      </div>
      <div class="pt-0.5 shrink-0">
        <span class="t-pill w-full justify-center">Живой переключатель: Fair-AI / обычная лента по кликам</span>
      </div>
    </div>
    <!-- Right: clean ML Inspector screenshot -->
    <div class="col-span-7 flex flex-col min-h-0 h-full">
      <div class="t-shot-frame w-full h-full bg-white">
        <img src="/assets/ui/ui-ml-inspector.png" alt="Живой ML-инспектор Fair-AI в Дай Лапу" class="t-shot-img" />
      </div>
    </div>
  </div>
</div>

<!--
Тайминг: 4:15 – 4:50 (35 сек)
[Сразу] Слой 1 — жёсткие фильтры безопасности + скрин ML-инспектора.
[Клик 1] Слой 2 — совместимость и онлайн-подбор по свайпам.
[Клик 2] Слой 3 — приоритет «Второй шанс».
«Сверх обязательного минимума мы добавили Fair-AI „Второй шанс“. Сначала жёсткие фильтры: жильё, дети, город. Дальше совместимость по анкетам и свайпам. И только потом — мягкий буст уязвимым питомцам, взвешенный на открытость человека.»
-->

---

<!-- ==================== SLIDE 07: TELEGRAM BOT @Adome67bot (DARK) ==================== -->
<div class="t-slide t-slide--dark">
  <div class="t-header mb-2.5">
    <div class="t-meta">
      <div class="flex items-center gap-2">
        <span class="t-eyebrow">07 · Telegram-бот + Mini App</span>
        <a class="t-pill t-pill--yellow !no-underline" href="https://t.me/Adome67bot" target="_blank">@Adome67bot</a>
      </div>
    </div>
    <h1 class="t-title">Весь сценарий «Дай Лапу» прямо в Telegram</h1>
    <p class="t-sub">Работает поверх общего API и SQLite: поиск, отклики, донаты, отчёт и пуш-алерты</p>
  </div>
  <!-- Pixel-aligned 3-column bento matching natural aspect ratios of bot-01/02/03 -->
  <div class="flex-1 min-h-0" style="display:grid; grid-template-columns: 296px 246px 1fr; gap: 16px;">
    <div class="flex flex-col gap-3 min-h-0 h-full">
      <div class="t-shot-frame w-full shrink-0" style="height: 212px;">
        <img src="/assets/bot/bot-01-onboarding-menu.png" alt="Онбординг и меню @Adome67bot" class="w-full h-full object-cover" />
      </div>
      <div class="t-card--yellow flex-1 min-h-0 p-3.5 flex flex-col justify-between">
        <div class="text-[14px] font-bold text-[#111111] leading-tight">Онбординг, Mini App и пуши</div>
        <div class="text-[11.5px] leading-[1.4] text-[#222224] flex flex-col gap-1">
          <div>— Вид и город сохраняются в профиле</div>
          <div>— «Начать поиск» запускает Mini App</div>
          <div>— Пуш о новом питомце приходит за ~8 сек</div>
        </div>
      </div>
    </div>
    <div v-click="1" class="h-full min-h-0">
      <div class="t-shot-frame w-full h-full">
        <img src="/assets/bot/bot-02-pet-card.png" alt="Карточка питомца в @Adome67bot" class="w-full h-full object-contain" />
      </div>
    </div>
    <div v-click="2" class="flex flex-col gap-3 min-h-0 h-full">
      <div class="t-shot-frame w-full shrink-0" style="height: 290px;">
        <img src="/assets/bot/bot-03-charity-report.png" alt="Честный отчёт /report в @Adome67bot" class="w-full h-full object-cover" />
      </div>
      <div class="t-card--dark-glass flex-1 min-h-0 px-3.5 py-2.5 flex items-center justify-between gap-2">
        <div class="min-w-0">
          <div class="text-[13px] font-bold text-white leading-tight">Честный отчёт /report</div>
          <div class="text-[11px] text-white/75 leading-snug mt-0.5">Сборы, расходы и мэтчи онлайн</div>
        </div>
        <span class="t-pill t-pill--yellow !text-[10.5px] !px-2.5 !py-1 shrink-0">25 BYN в 1 тап</span>
      </div>
    </div>
  </div>
</div>

<!--
Тайминг: 4:50 – 5:30 (40 сек)
[Сразу] Функции @Adome67bot и скриншот 1 (онбординг + кнопка Mini App).
[Клик 1] Скриншот 2 (карточка Вальды, «Забрать в семью», «Помочь 25 BYN»).
[Клик 2] Скриншот 3 (живой отчёт /report и авто-уведомления о новых питомцах каждые 8 сек).
«Мы вынесли весь основной цикл в Telegram-бот @Adome67bot. Пользователь выбирает вид и город — предпочтения сохраняются в профиле и сразу передаются в Mini App „Начать поиск“. Прямо в чате можно листать карточки с фото, оставить заявку „Забрать в семью“, сделать донат 25 BYN, открыть отчёт /report и получать пуши о новых питомцах с сайта.»
-->

---

<!-- ==================== SLIDE 08: KAGGLE & A/B PROOF (WHITE) ==================== -->
<div class="t-slide t-slide--white">
  <div class="t-header">
    <div class="t-meta">
      <span class="t-eyebrow">08 · Доказательства · ML</span>
    </div>
    <h1 class="t-title">Измерили справедливость на 14 993 анкетах PetFinder</h1>
    <p class="t-sub">A/B-симуляция обычной ленты по кликам против Fair-AI «Второй шанс» при <strong class="text-[#111111]">α = 0.35</strong></p>
  </div>
  <div class="flex flex-col flex-1 min-h-0">
    <!-- Top: full-width A/B chart -->
    <div class="t-shot-frame bg-white w-full shrink-0" style="height: 236px;">
      <img src="/assets/charts/ab_fairness_comparison.png" alt="Сравнение обычной ленты и Fair-AI" class="w-full h-full object-contain" />
    </div>
    <!-- Bottom: 4 equal symmetric KPI tiles -->
    <div class="grid grid-cols-4 gap-3 flex-1 min-h-0 mt-3">
      <div class="t-card--yellow p-4 flex flex-col justify-between">
        <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#111111]/75">ROC-AUC модели</div>
        <div class="t-kpi-num text-[38px] text-[#111111]">0.728</div>
        <div class="text-[11.5px] text-[#222224]">Сложные анкеты: 0.787</div>
      </div>
      <div v-click="1" class="t-card--dark p-4 flex flex-col justify-between">
        <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#FFDD2D]">Покрытие каталога</div>
        <div class="t-kpi-num text-[38px] text-white">73.8%</div>
        <div class="text-[11.5px] text-white/75">Было 21.0% по кликам</div>
      </div>
      <div v-click="1" class="t-card--gray p-4 flex flex-col justify-between">
        <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#585958]">Снижение перекоса</div>
        <div class="t-kpi-num text-[38px] text-[#111111]">−35.4%</div>
        <div class="text-[11.5px] text-[#585958]">Gini: 0.856 → 0.553</div>
      </div>
      <div v-click="2" class="t-card--gray p-4 flex flex-col justify-between">
        <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#585958]">Уязвимые мэтчи</div>
        <div class="t-kpi-num text-[38px] text-[#111111]">+36.5%</div>
        <div class="text-[11.5px] text-[#585958]">1 507 → 2 057 (α = 0.35)</div>
      </div>
    </div>
  </div>
</div>

<!--
Тайминг: 5:30 – 6:05 (35 сек)
[Сразу] График A/B и ROC-AUC 0.728.
[Клик 1] Покрытие 21.0% -> 73.8% и снижение перекоса −35.4% (Gini 0.856 -> 0.553).
[Клик 2] Уязвимые мэтчи +36.5% (1 507 -> 2 057).
«Мы проверили модель на открытом датасете PetFinder — 14 993 анкеты: ROC-AUC 0,728 (для сложных анкет — 0,787). В A/B-симуляции неравенство показов снизилось на 35,4%, покрытие каталога выросло с 21% до 73,8%, а уязвимых мэтчей стало на 36,5% больше.»
-->

---

<!-- ==================== SLIDE 09: STACK & HONEST LIMITS (WHITE) ==================== -->
<div class="t-slide t-slide--white">
  <div class="t-header">
    <div class="t-meta">
      <span class="t-eyebrow">09 · Стек и честность</span>
    </div>
    <h1 class="t-title">Что готово на 100% и какие есть ограничения</h1>
    <p class="t-sub">Простая архитектура без лишних зависимостей и открытая позиция перед жюри</p>
  </div>
  <div class="grid grid-cols-2 gap-4 flex-1 min-h-0">
    <!-- Left: Pros / Implemented -->
    <div class="t-card--pros flex flex-col justify-between gap-2.5 p-5">
      <div>
        <div class="flex items-center justify-between">
          <span class="text-[16px] font-bold text-[#111111]">Реализовано и работает</span>
          <span class="px-2.5 py-0.5 rounded-full bg-[#DAECBD] text-[11px] font-bold text-[#1F4A12]">MVP + бонусы</span>
        </div>
        <ul class="text-[13.5px] text-[#2A2C27] leading-[1.45] space-y-2.5 list-none pl-0 mt-3.5">
          <li><strong>Платформа:</strong> ASP.NET Core (.NET 10), SQLite и адаптивный веб-интерфейс.</li>
          <li><strong>Быстрый старт:</strong> <strong>одна команда запуска</strong>, автосоздание схемы и 36 питомцев.</li>
          <li><strong>Бонусы:</strong> вход/роли, фильтры, галерея фото, админка приюта, аналитика и свайпер.</li>
          <li><strong>Telegram + деплой:</strong> бот <strong>@Adome67bot</strong> + Mini App, Docker и Cloudflare Tunnel.</li>
        </ul>
      </div>
      <div class="pt-2.5 border-t border-[#C6DF9E] text-[12px] font-medium text-[#1F4A12]">
        Готово к живой проверке на одном локальном порту
      </div>
    </div>
    <!-- Right: Cons / Honest limitations -->
    <div v-click="1" class="t-card--cons flex flex-col justify-between gap-2.5 p-5">
      <div>
        <div class="flex items-center justify-between">
          <span class="text-[16px] font-bold text-[#111111]">Ограничения (говорим честно)</span>
          <span class="px-2.5 py-0.5 rounded-full bg-[#FFBFA3] text-[11px] font-bold text-[#61230B]">План развития</span>
        </div>
        <ul class="text-[13.5px] text-[#3B261E] leading-[1.45] space-y-2.5 list-none pl-0 mt-3.5">
          <li><strong>Оплата:</strong> пожертвования симулируются (разрешено ТЗ); следующий шаг — ЕРИП / карты.</li>
          <li><strong>Авторизация:</strong> роли и токены демонстрационные; продакшн-права в плане.</li>
          <li><strong>Медиа:</strong> фото новых питомцев хранятся локально вместо облачного хранилища.</li>
          <li><strong>ML-рантайм:</strong> в сервисе работает калиброванная модель риска (веса Python — в репозитории).</li>
        </ul>
      </div>
      <div class="pt-2.5 border-t border-[#F3BC9F] text-[12px] font-medium text-[#61230B]">
        Никаких секретов и токенов в git-репозитории
      </div>
    </div>
  </div>
</div>

<!--
Тайминг: 6:05 – 6:40 (35 сек)
[Сразу] Левая колонка — стек и работающие бонусы.
[Клик 1] Правая колонка — честные ограничения и следующие шаги.
«По стеку всё просто и надёжно: ASP.NET Core .NET 10, SQLite и адаптивный интерфейс — запуск одной командой по README, плюс Docker, Cloudflare Tunnel и Telegram-бот @Adome67bot. Честно про ограничения: оплата симулируется по ТЗ, авторизация демонстрационная, фото новых питомцев хранятся локально, а в сервисе работает калиброванная модель риска.»
-->

---

<!-- ==================== SLIDE 10: FINALE & TEAM (DARK) ==================== -->
<div class="t-slide t-slide--dark">
  <div class="t-meta">
    <span class="t-eyebrow">10 · Команда и финал</span>
  </div>
  <div class="flex-1 min-h-0 flex items-center justify-between gap-8 mt-2">
    <div class="flex-1 min-w-0 flex flex-col items-start">
      <div class="inline-flex items-center mb-3">
        <span class="t-pill t-pill--yellow">Дай Лапу · Хакатон Т-Банка</span>
      </div>
      <div class="text-[54px] font-bold leading-[1.03] tracking-[-0.025em] text-white m-0">
        Спасибо!<br/>
        <span class="text-[#FFDD2D]">Готовы к вопросам</span>
      </div>
      <p class="mt-4 text-[15px] text-white/80 max-w-[500px] leading-[1.45]">
        Покажем любой сценарий вживую — как на веб-платформе, так и в Telegram-боте
        <a href="https://t.me/Adome67bot" target="_blank" class="text-[#FFDD2D] font-bold no-underline">@Adome67bot</a>.
      </p>
      <div class="mt-6">
        <div class="text-[11px] font-bold uppercase tracking-widest text-white/55 mb-2.5">Команда в Telegram</div>
        <div class="flex flex-nowrap gap-1.5">
          <a class="t-tg-chip !px-3 !py-1 !text-[12px]" href="https://t.me/rustyspy" target="_blank">@rustyspy</a>
          <a class="t-tg-chip !px-3 !py-1 !text-[12px]" href="https://t.me/xxatope" target="_blank">@xxatope</a>
          <a class="t-tg-chip !px-3 !py-1 !text-[12px]" href="https://t.me/GlaDOSvlaDOS" target="_blank">@GlaDOSvlaDOS</a>
          <a class="t-tg-chip !px-3 !py-1 !text-[12px]" href="https://t.me/Gray_Pikachu" target="_blank">@Gray_Pikachu</a>
          <a class="t-tg-chip !px-3 !py-1 !text-[12px]" href="https://t.me/yaszdlcv" target="_blank">@yaszdlcv</a>
        </div>
      </div>
    </div>
    <div class="w-[320px] h-[340px] shrink-0 flex items-center justify-center">
      <img src="/assets/mascot/barsik-wave.png" alt="Барсик — маскот Дай Лапу" class="w-full h-full object-contain" />
    </div>
  </div>
</div>

<!--
Тайминг: 6:40 – 7:00 (20 сек)
[На экране сразу] Финальный экран с 5 Telegram-ссылками команды и статичным Барсиком.
«Мы готовы к вашим вопросам и рады показать любой сценарий вживую — как на сайте, так и в @Adome67bot. Спасибо за внимание!»
-->
