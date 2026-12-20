const adomeId = new URLSearchParams(location.search).get("adome");
const mini = new URLSearchParams(location.search).get("mini") === "1";
const fromBot = !mini && /^tg_[a-f0-9]{32}$/.test(adomeId);
let USER_ID = fromBot ? adomeId : "demo_user";
let botProfile;

function currentUserId() {
  return state.authUser?.id || USER_ID;
}

const state = {
  mode: "fair",
  alpha: 0.35,
  beta: 0.14,
  queue: [],
  currentIndex: 0,
  opennessEffective: 0.72,
  sessionStats: {
    likes_count: 0,
    helps_count: 0,
    vulnerable_impressions_seen: 0,
  },
  uploadedPhotoDataUrl: null,
  uploadedGalleryUrls: [],
  authUser: null,
  authToken: null,
  simLoaded: false,
  isSwiping: false,
  tasteInsights: [],
  ownerFilter: "pending",
  activeChatId: null,
  chatSenderRole: "adopter",
  lastMatchedAppId: null,
  myImpact: null,
  charityCategories: [],
};

function accountFetch(url, options = {}) {
  const headers = new Headers(options.headers);
  if (state.authToken) headers.set("Authorization", "Bearer " + state.authToken);
  return fetch(url, { ...options, headers });
}

function switchTab(target) {
  document.querySelectorAll(".nav-tab").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === target);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${target}`);
  });
  document.body.classList.toggle("swiper-open", target === "feed");
  if (mini) {
    document.querySelectorAll(".mini-nav button").forEach(button => {
      if (button.dataset.tab === target) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    });
    window.scrollTo(0, 0);
  }
  if (target !== "feed") {
    closeInspectorDrawer();
  }
  if (target === "catalog") {
    loadCatalog();
  } else if (target === "charity") {
    loadCharitySummary();
  } else if (target === "owner") {
    loadOwnerApplications();
    loadAdminPets();
  } else if (target === "chats") {
    loadChats();
  } else if (target === "metrics" && !state.simLoaded) {
    runSimulation();
    loadKaggleReport();
  }
}

function openInspectorDrawer() {
  document.getElementById("fs-inspector-drawer")?.classList.add("open");
  document.getElementById("tab-feed")?.classList.add("ml-open");
  document.getElementById("fs-toggle-inspector-btn")?.classList.add("active");
}

function closeInspectorDrawer() {
  document.getElementById("fs-inspector-drawer")?.classList.remove("open");
  document.getElementById("tab-feed")?.classList.remove("ml-open");
  document.getElementById("fs-toggle-inspector-btn")?.classList.remove("active");
}

// ---------------- Navigation ----------------
document.querySelectorAll(".nav-tab").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

// ---------------- Helpers ----------------
function formatAge(months) {
  if (months < 12) return `${months} мес.`;
  const yrs = months / 12;
  const rounded = yrs >= 2 ? Math.round(yrs * 10) / 10 : Math.round(yrs * 10) / 10;
  const lastDigit = Math.floor(rounded) % 10;
  const lastTwo = Math.floor(rounded) % 100;
  let word = "лет";
  if (Number.isInteger(rounded)) {
    if (lastTwo < 11 || lastTwo > 14) {
      if (lastDigit === 1) word = "год";
      else if (lastDigit >= 2 && lastDigit <= 4) word = "года";
    }
  } else {
    word = "года";
  }
  return `${rounded} ${word}`;
}

function sizeLabel(sz) {
  return { small: "Небольшой", medium: "Средний", large: "Крупный" }[sz] || sz;
}

function buildPetSvgPortrait(pet) {
  const pal = pet.avatar_palette || {};
  const bg = pal.bg || "#eef4f0";
  const coat = pal.coat || (pet.is_dark_coat ? "#262930" : "#c9854b");
  const accent = pal.accent || "#1d8a7e";
  const trait = pal.trait || "none";
  const isCat = pet.species === "cat";
  const isSenior = pet.age_months >= 60;

  const ears = isCat
    ? `<polygon points="155,108 180,45 218,86" fill="${coat}"/>
       <polygon points="325,108 300,45 262,86" fill="${coat}"/>
       <polygon points="168,98 184,58 208,85" fill="#f2b5b5" opacity="0.75"/>
       <polygon points="312,98 296,58 272,85" fill="#f2b5b5" opacity="0.75"/>`
    : `<ellipse cx="156" cy="128" rx="28" ry="52" transform="rotate(14 156 128)" fill="${coat}"/>
       <ellipse cx="324" cy="128" rx="28" ry="52" transform="rotate(-14 324 128)" fill="${coat}"/>`;

  const muzzleColor = isSenior ? "#e7e4de" : "#f7efe5";
  const eyePatch = trait === "eye_patch"
    ? `<circle cx="272" cy="136" r="19" fill="${accent}" opacity="0.35"/>
       <path d="M261,136 Q272,129 283,136" stroke="#fff" stroke-width="3" fill="none" stroke-linecap="round"/>`
    : `<circle cx="272" cy="136" r="9" fill="#ffffff"/><circle cx="272" cy="136" r="5" fill="#171b21"/><circle cx="274" cy="133" r="1.8" fill="#fff"/>`;

  const neckAccessory = trait === "scarf"
    ? `<path d="M188,205 Q240,232 292,205 L286,232 Q240,252 194,232 Z" fill="${accent}"/>
       <path d="M265,222 L286,262 L254,262 Z" fill="${accent}" opacity="0.9"/>`
    : (trait === "collar" || trait === "three_legs" || trait === "senior"
      ? `<path d="M192,208 Q240,228 288,208" stroke="${accent}" stroke-width="11" fill="none" stroke-linecap="round"/>
         <circle cx="240" cy="224" r="8" fill="#f4c44e"/>`
      : "");

  const whiskers = isCat
    ? `<g stroke="#ffffff" stroke-opacity="0.7" stroke-width="2" stroke-linecap="round">
         <line x1="150" y1="154" x2="195" y2="160"/>
         <line x1="146" y1="168" x2="195" y2="168"/>
         <line x1="330" y1="154" x2="285" y2="160"/>
         <line x1="334" y1="168" x2="285" y2="168"/>
       </g>`
    : "";

  const seniorBrows = isSenior
    ? `<path d="M196,118 Q208,113 220,118" stroke="#e5e7eb" stroke-width="3.5" fill="none" stroke-linecap="round"/>
       <path d="M260,118 Q272,113 284,118" stroke="#e5e7eb" stroke-width="3.5" fill="none" stroke-linecap="round"/>`
    : "";

  return `
    <svg viewBox="0 0 480 270" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${pet.name}">
      <defs>
        <linearGradient id="bg-${pet.id}" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="${bg}"/>
          <stop offset="100%" stop-color="#ffffff"/>
        </linearGradient>
      </defs>
      <rect width="480" height="270" fill="url(#bg-${pet.id})"/>
      <circle cx="95" cy="220" r="70" fill="${accent}" opacity="0.08"/>
      <circle cx="400" cy="60" r="55" fill="${accent}" opacity="0.09"/>
      <!-- Туловище -->
      <ellipse cx="240" cy="255" rx="88" ry="62" fill="${coat}"/>
      <!-- Уши -->
      ${ears}
      <!-- Голова -->
      <ellipse cx="240" cy="144" rx="80" ry="70" fill="${coat}"/>
      <!-- Мордочка -->
      <ellipse cx="240" cy="168" rx="38" ry="28" fill="${muzzleColor}" opacity="0.92"/>
      <!-- Глаза -->
      <circle cx="208" cy="136" r="9" fill="#ffffff"/>
      <circle cx="208" cy="136" r="5" fill="#171b21"/>
      <circle cx="210" cy="133" r="1.8" fill="#fff"/>
      ${eyePatch}
      ${seniorBrows}
      <!-- Нос и улыбка -->
      <ellipse cx="240" cy="158" rx="10" ry="7" fill="#2b2d42"/>
      <path d="M227,172 Q240,183 253,172" stroke="#2b2d42" stroke-width="3" fill="none" stroke-linecap="round"/>
      ${whiskers}
      ${neckAccessory}
    </svg>
  `;
}

let toastTimer = null;
function showToast(msg) {
  const el = document.getElementById("toast");
  if (!el || !msg) return;
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 2600);
}

// ---------------- Feed & Swipes ----------------
async function loadRecommendations() {
  const url = `/api/recommendations?user_id=${encodeURIComponent(currentUserId())}&mode=${state.mode}&alpha=${state.alpha}&beta=${state.beta}&limit=12`;
  const res = await accountFetch(url);
  const data = await res.json();
  state.queue = data.items || [];
  if (fromBot && botProfile) {
    state.queue = state.queue.filter(({pet}) =>
      (botProfile.city === "Любой" || pet.city === botProfile.city) &&
      (botProfile.preferred_species === "any" || pet.species === botProfile.preferred_species)
    );
  }
  state.currentIndex = 0;
  state.opennessEffective = data.openness_effective;
  state.sessionStats = data.session_stats;
  state.tasteInsights = data.taste_insights || [];
  renderCurrentCard();
  renderSessionStats();
  await refreshMatches();
}

function escapeMiniText(value) {
  return String(value || "").replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
}

function buildCardInnerHtml(item, isActive) {
  const { pet, scores, reasons } = item;
  const heroMedia = pet.image_url
    ? `<img src="${pet.image_url}" alt="${pet.name}" draggable="false" />`
    : buildPetSvgPortrait(pet);

  const badgeMain = scores.is_vulnerable
    ? `<span class="hero-badge vulnerable">★ Второй шанс · ${pet.days_in_shelter} дн. в приюте</span>`
    : `<span class="hero-badge normal">${pet.species === "dog" ? "Собака" : "Кошка"} · ${pet.days_in_shelter} дн. в приюте</span>`;

  const healthNote = pet.health_status !== "healthy" && pet.special_needs_note
    ? `<div class="pet-health-alert">🩺 Особенность: ${pet.special_needs_note}</div>`
    : "";

  const reasonsHtml = reasons.map((r) => `<span class="reason-chip">✓ ${r}</span>`).join("");

  const stampsHtml = isActive
    ? `
      <div class="swipe-stamp like" id="stamp-like">ОТКЛИК</div>
      <div class="swipe-stamp dislike" id="stamp-dislike">ДАЛЬШЕ</div>
      <div class="swipe-stamp help" id="stamp-help">★ ПОМОЧЬ</div>
    `
    : "";

  const shelterPanel = mini ? `
    <div class="mini-shelter-panel">
      <span class="mini-shelter-icon" aria-hidden="true">⌂</span>
      <div><strong>${escapeMiniText(pet.shelter_name)}</strong><small>${escapeMiniText(pet.city)}</small></div>
      ${isActive ? '<button type="button" id="mini-pet-details" aria-label="Подробнее о питомце">ⓘ</button>' : ""}
    </div>` : "";

  return `
    <div class="pet-hero">
      ${shelterPanel}
      ${heroMedia}
      ${stampsHtml}
      <div class="hero-badges">
        ${badgeMain}
        <span class="hero-badge city">📍 ${pet.city}</span>
      </div>
    </div>
    <div class="pet-body">
      <div class="pet-title-row">
        <h2 class="pet-title">${pet.name}, ${formatAge(pet.age_months)}</h2>
        <span>${pet.gender === "male" ? "♂ мальчик" : "♀ девочка"}</span>
      </div>
      <div class="pet-meta">${pet.breed} · ${sizeLabel(pet.size)} · Окрас: ${pet.color}</div>
      ${healthNote}
      <p class="pet-desc">${pet.description}</p>
      <div class="reasons-box">
        <div class="reasons-title">Почему вы подходите:</div>
        <div class="tags-row">${reasonsHtml}</div>
      </div>
      <div class="pet-footer-meta">
        <span>🏠 ${pet.shelter_name}</span>
        <span>👀 Показов: ${item.impressions} · ♥ ${item.likes} · ★ ${item.helps}</span>
      </div>
    </div>
  `;
}

function renderCurrentCard() {
  const container = document.getElementById("pet-card-container");
  const nextCard = document.getElementById("pet-card-next");
  const actionsEl = document.getElementById("swipe-actions");
  const item = state.queue[state.currentIndex];
  const nextItem = state.queue[state.currentIndex + 1];

  container.style.transition = "";
  container.style.transform = "";
  container.style.opacity = "";
  container.className = "pet-card-container";

  if (!item) {
    container.innerHTML = `
      <div class="empty-state">
        <h3>Вы просмотрели все подходящие карточки!</h3>
        <p>Нажмите «↺ Сбросить демо» сверху или ослабьте фильтры в «Моя анкета».</p>
      </div>`;
    if (fromBot || mini) {
      container.querySelector("h3").textContent = "Новых карточек по этим условиям пока нет";
      container.querySelector("p").textContent = mini
        ? "Можно изменить условия в разделе «Моя анкета»."
        : "Вернись в чат и нажми «Изменить предпочтения».";
    }
    nextCard.classList.add("hidden");
    nextCard.innerHTML = "";
    actionsEl.style.opacity = "0.4";
    actionsEl.style.pointerEvents = "none";
    updateInspector(null);
    return;
  }

  actionsEl.style.opacity = "1";
  actionsEl.style.pointerEvents = "auto";
  container.innerHTML = buildCardInnerHtml(item, true);
  container.classList.add("card-enter");
  requestAnimationFrame(() => {
    requestAnimationFrame(() => container.classList.remove("card-enter"));
  });

  if (nextCard) {
    nextCard.classList.toggle("hidden", !mini || !nextItem);
    nextCard.innerHTML = mini && nextItem ? buildCardInnerHtml(nextItem, false) : "";
  }
  if (mini) {
    document.getElementById("mini-pet-details")?.addEventListener("click", () => openPetDetailModal(item.pet.id, item.pet));
  }

  // Предзагрузка фото следующих 2 карточек для мгновенного свайпа на 3G
  for (let lookahead = 1; lookahead <= 2; lookahead++) {
    const upcoming = state.queue[state.currentIndex + lookahead];
    if (upcoming?.pet?.image_url) {
      const preload = new Image();
      preload.src = upcoming.pet.image_url;
    }
  }

  updateInspector(item);
}

function updateInspector(item) {
  const slotBadge = document.getElementById("slot-badge");
  const modeExplainer = document.getElementById("mode-explainer");

  modeExplainer.textContent = state.mode === "fair"
    ? "Fair-AI подбирает питомца по образу жизни и точечно поднимает тех, кто давно ждёт в приюте."
    : "Обычный Tinder (CTR): ранжирует по кликам и визуальному байесу — щенки и котята вытесняют взрослых.";

  const onlineEl = document.getElementById("sc-online");
  const insightsEl = document.getElementById("taste-insights");
  if (insightsEl) {
    insightsEl.innerHTML = state.tasteInsights.length
      ? state.tasteInsights.map((t) => `<span class="reason-chip">${t}</span>`).join("")
      : `<span class="muted">Свайпайте карточки — модель подстроит ленту</span>`;
  }

  if (!item) {
    ["sc-rel", "sc-risk", "sc-open", "sc-exp", "sc-total"].forEach((id) => {
      document.getElementById(id).textContent = "—";
    });
    if (onlineEl) {
      onlineEl.textContent = "0%";
      onlineEl.className = "";
    }
    ["bar-rel", "bar-risk", "bar-open", "bar-exp"].forEach((id) => {
      document.getElementById(id).style.width = "0%";
    });
    slotBadge.textContent = "—";
    slotBadge.className = "slot-badge";
    document.getElementById("risk-factors-list").innerHTML = "<li>Нет активной карточки</li>";
    return;
  }

  const s = item.scores;
  document.getElementById("sc-rel").textContent = `${Math.round(s.relevance * 100)}%`;
  document.getElementById("bar-rel").style.width = `${Math.min(100, Math.round(s.relevance * 100))}%`;

  if (onlineEl) {
    const deltaPct = Math.round((s.online_delta || 0) * 100);
    if (deltaPct > 0) {
      onlineEl.textContent = `+${deltaPct}%`;
      onlineEl.className = "delta-pos";
    } else if (deltaPct < 0) {
      onlineEl.textContent = `${deltaPct}%`;
      onlineEl.className = "delta-neg";
    } else {
      onlineEl.textContent = "0%";
      onlineEl.className = "";
    }
  }

  document.getElementById("sc-risk").textContent = `${Math.round(s.risk_score * 100)}%`;
  document.getElementById("bar-risk").style.width = `${Math.min(100, Math.round(s.risk_score * 100))}%`;

  document.getElementById("sc-open").textContent = `+${s.openness_boost.toFixed(2)}`;
  document.getElementById("bar-open").style.width = `${Math.min(100, Math.round((s.openness_boost / 0.5) * 100))}%`;

  document.getElementById("sc-exp").textContent = `+${s.explore_boost.toFixed(2)}`;
  document.getElementById("bar-exp").style.width = `${Math.min(100, Math.round((s.explore_boost / 0.25) * 100))}%`;

  document.getElementById("sc-total").textContent = s.final_score.toFixed(3);

  if (state.mode === "baseline") {
    slotBadge.textContent = "По кликам (CTR Ranking)";
    slotBadge.className = "slot-badge";
  } else if (s.is_quota_slot) {
    slotBadge.textContent = "Квота «Второй шанс» (Fairness Quota)";
    slotBadge.className = "slot-badge quota";
  } else {
    slotBadge.textContent = "Умный топ (Fair-AI Top)";
    slotBadge.className = "slot-badge";
  }

  document.getElementById("risk-factors-list").innerHTML = item.risk_factors
    .map((f) => `<li>${f}</li>`)
    .join("");
}

function renderSessionStats() {
  const pending = state.sessionStats.pending_count || 0;
  const matched = state.sessionStats.matched_count || state.sessionStats.likes_count || 0;

  document.getElementById("st-pending").textContent = pending;
  document.getElementById("st-likes").textContent = matched;
  document.getElementById("st-helps").textContent = state.sessionStats.helps_count || 0;
  document.getElementById("st-openness").textContent = `${Math.round(state.opennessEffective * 100)}%`;

  const navPending = document.getElementById("nav-pending-badge");
  const navChat = document.getElementById("nav-chat-badge");
  if (navPending) {
    navPending.textContent = pending;
    navPending.classList.toggle("hidden", pending === 0);
  }
  if (navChat) {
    navChat.textContent = matched;
    navChat.classList.toggle("hidden", matched === 0);
  }
}

async function refreshMatches() {
  const res = await accountFetch(`/api/matches/${encodeURIComponent(currentUserId())}`);
  const data = await res.json();
  if (data.session_stats) {
    state.sessionStats = data.session_stats;
    renderSessionStats();
  }
  const container = document.getElementById("matches-list");
  const pills = [];
  (data.matched || []).forEach((m) => {
    const nm = m?.pet?.name || m?.name;
    if (!nm) return;
    pills.push(
      `<button type="button" class="match-tag clickable" data-goto-chat="${m.id || ""}">♥ ${nm} — мэтч! Открыть чат</button>`
    );
  });
  (data.pending || []).forEach((p) => {
    const nm = p?.pet?.name || p?.name;
    if (!nm) return;
    pills.push(
      `<button type="button" class="match-tag pending clickable" data-goto-owner="1">⏳ ${nm} — ждёт ответа хозяина</button>`
    );
  });
  (data.rejected || []).forEach((r) => {
    const nm = r?.pet?.name || r?.name;
    if (!nm) return;
    const reason = r.owner_feedback ? `: ${r.owner_feedback}` : "";
    pills.push(`<span class="match-tag rejected" title="${r.owner_feedback || ""}">✕ ${nm} — отказ${reason.slice(0, 32)}</span>`);
  });
  (data.helped || []).forEach((h) => {
    const nm = h?.pet?.name || h?.name;
    if (!nm) return;
    pills.push(`<span class="match-tag help">★ ${nm} (помощь)</span>`);
  });
  container.innerHTML = pills.length ? pills.join("") : "Пока пусто — свайпайте карточки!";

  container.querySelectorAll("[data-goto-owner]").forEach((el) => {
    el.addEventListener("click", () => switchTab("owner"));
  });
  container.querySelectorAll("[data-goto-chat]").forEach((el) => {
    el.addEventListener("click", () => {
      state.activeChatId = el.dataset.gotoChat;
      switchTab("chats");
    });
  });
}

function attachSwipeGestures() {
  const card = document.getElementById("pet-card-container");
  const nextCard = document.getElementById("pet-card-next");
  let dragging = false;
  let pointerId = null;
  let startX = 0;
  let startY = 0;
  let dx = 0;
  let dy = 0;

  function setStamps(x, y) {
    const likeEl = document.getElementById("stamp-like");
    const dislikeEl = document.getElementById("stamp-dislike");
    const helpEl = document.getElementById("stamp-help");
    if (!likeEl || !dislikeEl || !helpEl) return;

    const likeRatio = Math.min(1, Math.max(0, x / 105));
    const dislikeRatio = Math.min(1, Math.max(0, -x / 105));
    const helpRatio = Math.abs(y) > Math.abs(x) ? Math.min(1, Math.max(0, -y / 95)) : 0;

    likeEl.style.opacity = helpRatio > 0.35 ? "0" : String(likeRatio);
    dislikeEl.style.opacity = helpRatio > 0.35 ? "0" : String(dislikeRatio);
    helpEl.style.opacity = String(helpRatio);
  }

  card.addEventListener("pointerdown", (e) => {
    if (state.isSwiping || !state.queue[state.currentIndex]) return;
    if (e.button !== 0 && e.pointerType === "mouse") return;
    if (e.target.closest("button, a, input, textarea, select")) return;

    dragging = true;
    pointerId = e.pointerId;
    startX = e.clientX;
    startY = e.clientY;
    dx = 0;
    dy = 0;
    card.classList.add("dragging");
    card.setPointerCapture(pointerId);
  });

  card.addEventListener("pointermove", (e) => {
    if (!dragging || e.pointerId !== pointerId) return;
    dx = e.clientX - startX;
    dy = e.clientY - startY;
    const rot = dx * 0.045;
    card.style.transform = `translate3d(${dx}px, ${dy}px, 0) rotate(${rot}deg)`;
    setStamps(dx, dy);
  });

  function finishDrag(e) {
    if (!dragging || e.pointerId !== pointerId) return;
    dragging = false;
    card.classList.remove("dragging");
    if (card.hasPointerCapture(pointerId)) {
      card.releasePointerCapture(pointerId);
    }

    if (dx > 105) {
      performSwipe("like", true);
    } else if (dx < -105) {
      performSwipe("dislike", true);
    } else if (dy < -95 && Math.abs(dy) > Math.abs(dx)) {
      performSwipe("help", true);
    } else {
      card.style.transition = "transform 0.3s cubic-bezier(0.22, 1.2, 0.36, 1)";
      card.style.transform = "translate3d(0, 0, 0) rotate(0deg)";
      setStamps(0, 0);
    }
  }

  card.addEventListener("pointerup", finishDrag);
  card.addEventListener("pointercancel", () => {
    dragging = false;
    card.classList.remove("dragging");
    card.style.transform = "";
    setStamps(0, 0);
  });
}

async function performSwipe(action, fromDrag = false) {
  const item = state.queue[state.currentIndex];
  if (!item || state.isSwiping || (mini && !state.authUser)) return;
  state.isSwiping = true;

  const cardEl = document.getElementById("pet-card-container");
  const nextCard = document.getElementById("pet-card-next");
  const stampId = action === "like" ? "stamp-like" : (action === "dislike" ? "stamp-dislike" : "stamp-help");
  const stampEl = document.getElementById(stampId);
  if (stampEl) stampEl.style.opacity = "1";

  cardEl.style.transition = fromDrag
    ? "transform 0.24s ease-out, opacity 0.24s ease-out"
    : "transform 0.28s ease-out, opacity 0.24s ease-out";

  if (action === "like") {
    cardEl.style.transform = "translate3d(620px, 40px, 0) rotate(18deg)";
  } else if (action === "dislike") {
    cardEl.style.transform = "translate3d(-620px, 40px, 0) rotate(-18deg)";
  } else {
    cardEl.style.transform = "translate3d(0, -520px, 0) rotate(0deg)";
  }
  cardEl.style.opacity = "0";

  const swipePromise = accountFetch("/api/swipe", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      user_id: currentUserId(),
      pet_id: item.pet.id,
      action,
      mode: state.mode,
    }),
  });

  // Оптимистично показываем следующую карточку сразу после улёта текущей (без задержки сети!)
  await new Promise(resolve => setTimeout(resolve, 220));
  const hasLocalNext = state.currentIndex + 1 < state.queue.length;
  if (hasLocalNext) {
    state.currentIndex += 1;
    renderCurrentCard();
    state.isSwiping = false;
  }

  try {
    const response = await swipePromise;
    if (!response.ok) throw new Error("swipe");
    const data = await response.json();
    state.opennessEffective = data.openness_effective;
    state.sessionStats = data.session_stats;
    state.tasteInsights = data.taste_insights || [];
    renderSessionStats();

    if (action === "like") {
      showToast(`⏳ Отклик отправлен хозяину ${item.pet.name}!`);
    } else if (action === "help") {
      showToast(data.match_message || `Помощь для ${item.pet.name} учтена!`);
    }

    // Догружаем очередь в фоне, только когда осталось ≤ 2 карточек
    if (!hasLocalNext || (state.queue.length - state.currentIndex) <= 2) {
      await loadRecommendations();
    }
  } catch {
    if (!hasLocalNext) renderCurrentCard();
    showToast("Не удалось обновить ленту. Проверь соединение.");
  } finally {
    state.isSwiping = false;
  }
}

attachSwipeGestures();

function showMatchModal(appItem) {
  state.lastMatchedAppId = appItem.id;
  document.getElementById("match-title").textContent = `Взаимный мэтч с ${appItem.pet.name}!`;
  document.getElementById("match-text").textContent =
    `Хозяин/куратор (${appItem.pet.shelter_name}, ${appItem.pet.curator_contact}) выбрал вашу анкету! ` +
    `Чат открыт: «${appItem.owner_feedback || "Анкета отлично подходит!"}»`;
  document.getElementById("match-checklist").innerHTML = (appItem.adaptation_checklist || [])
    .map((tip) => `<li>${tip}</li>`)
    .join("");
  document.getElementById("match-modal").classList.remove("hidden");
}

document.getElementById("close-modal-btn").addEventListener("click", () => {
  document.getElementById("match-modal").classList.add("hidden");
});
document.getElementById("modal-continue-btn").addEventListener("click", () => {
  document.getElementById("match-modal").classList.add("hidden");
});
document.getElementById("modal-open-chat-btn").addEventListener("click", () => {
  document.getElementById("match-modal").classList.add("hidden");
  if (state.lastMatchedAppId) {
    state.activeChatId = state.lastMatchedAppId;
  }
  switchTab("chats");
});

document.getElementById("btn-dislike")?.addEventListener("click", () => performSwipe("dislike"));
document.getElementById("btn-help")?.addEventListener("click", () => performSwipe("help"));
document.getElementById("btn-like")?.addEventListener("click", () => performSwipe("like"));

document.addEventListener("keydown", (e) => {
  const feedActive = document.getElementById("tab-feed").classList.contains("active");
  const modalOpen = !document.getElementById("match-modal").classList.contains("hidden");
  if (!feedActive || modalOpen) return;
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
  if (e.key === "ArrowLeft") performSwipe("dislike");
  if (e.key === "ArrowRight") performSwipe("like");
  if (e.key === "ArrowUp") {
    e.preventDefault();
    performSwipe("help");
  }
});

// Mode switch & sliders
document.querySelectorAll(".mode-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".mode-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.mode = btn.dataset.mode;
    document.getElementById("alpha-wrap").style.opacity = state.mode === "fair" ? "1" : "0.4";
    loadRecommendations();
  });
});

document.getElementById("alpha-slider").addEventListener("input", (e) => {
  state.alpha = parseFloat(e.target.value);
  document.getElementById("alpha-value").textContent = state.alpha.toFixed(2);
});
document.getElementById("alpha-slider").addEventListener("change", () => loadRecommendations());

async function resetUserStats() {
  const res = await accountFetch(`/api/session/reset?user_id=${encodeURIComponent(currentUserId())}`, { method: "POST" });
  if (!res.ok) {
    showToast("Не удалось сбросить статистику");
    return;
  }
  state.activeChatId = null;
  state.lastMatchedAppId = null;
  state.tasteInsights = [];
  await Promise.all([
    loadRecommendations(),
    loadOwnerApplications(),
    loadChats(),
    loadCatalog(),
  ]);
  showToast("↺ Статистика и свайпы сброшены — можно начинать заново!");
}

document.getElementById("reset-demo-btn")?.addEventListener("click", resetUserStats);
document.querySelectorAll(".js-reset-stats").forEach((btn) => {
  btn.addEventListener("click", resetUserStats);
});

// ---------------- Profile Tab ----------------
async function loadProfile() {
  const res = await accountFetch(`/api/profile/${encodeURIComponent(currentUserId())}`);
  const p = await res.json();
  if (fromBot) botProfile = p;
  document.getElementById("prof-city").value = p.city;
  document.getElementById("prof-species").value = p.preferred_species;
  document.getElementById("prof-housing").value = p.housing;
  document.getElementById("prof-hours").value = p.hours_away;
  document.getElementById("prof-hours-val").textContent = `${p.hours_away} ч`;
  document.getElementById("prof-activity").value = p.activity_level;
  document.getElementById("prof-activity-val").textContent = String(p.activity_level);
  document.getElementById("prof-exp").value = String(p.experience_level);
  const openPct = Math.round(p.openness * 100);
  document.getElementById("prof-openness").value = String(openPct);
  document.getElementById("prof-openness-val").textContent = `${openPct}%`;
  document.getElementById("prof-kids").checked = p.has_kids;
  document.getElementById("prof-other-pets").checked = p.has_other_pets;
  document.getElementById("prof-bio").value = p.bio;
}

document.getElementById("prof-hours").addEventListener("input", (e) => {
  document.getElementById("prof-hours-val").textContent = `${e.target.value} ч`;
});
document.getElementById("prof-activity").addEventListener("input", (e) => {
  document.getElementById("prof-activity-val").textContent = e.target.value;
});
document.getElementById("prof-openness").addEventListener("input", (e) => {
  document.getElementById("prof-openness-val").textContent = `${e.target.value}%`;
});

document.getElementById("profile-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    user_id: currentUserId(),
    city: document.getElementById("prof-city").value,
    preferred_species: document.getElementById("prof-species").value,
    housing: document.getElementById("prof-housing").value,
    hours_away: parseInt(document.getElementById("prof-hours").value, 10),
    activity_level: parseInt(document.getElementById("prof-activity").value, 10),
    experience_level: parseInt(document.getElementById("prof-exp").value, 10),
    openness: parseInt(document.getElementById("prof-openness").value, 10) / 100.0,
    has_kids: document.getElementById("prof-kids").checked,
    has_other_pets: document.getElementById("prof-other-pets").checked,
    bio: document.getElementById("prof-bio").value,
  };
  await accountFetch(`/api/profile/${encodeURIComponent(currentUserId())}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (fromBot) await loadProfile();
  document.getElementById("profile-save-msg").textContent = "✓ Анкета сохранена! Лента пересчитана.";
  await loadRecommendations();
  setTimeout(() => {
    document.getElementById("profile-save-msg").textContent = "";
  }, 3000);
});

// ---------------- Shelter Tab ----------------
document.getElementById("np-photo").addEventListener("change", (e) => {
  const files = Array.from(e.target.files || []).slice(0, 4);
  if (!files.length) {
    state.uploadedPhotoDataUrl = null;
    state.uploadedGalleryUrls = [];
    return;
  }
  state.uploadedGalleryUrls = [];
  files.forEach((file, idx) => {
    const reader = new FileReader();
    reader.onload = () => {
      state.uploadedGalleryUrls.push(reader.result);
      if (idx === 0) state.uploadedPhotoDataUrl = reader.result;
    };
    reader.readAsDataURL(file);
  });
});

function gatherNewPetPayload() {
  return {
    name: document.getElementById("np-name").value.trim(),
    species: document.getElementById("np-species").value,
    breed: document.getElementById("np-breed").value.trim() || "Метис",
    age_months: parseInt(document.getElementById("np-age").value, 10) || 12,
    size: document.getElementById("np-size").value,
    gender: "male",
    color: document.getElementById("np-color").value.trim() || "Тёмный",
    is_dark_coat: document.getElementById("np-dark").checked,
    health_status: document.getElementById("np-health").value,
    special_needs_note: document.getElementById("np-special").value.trim(),
    vaccinated: document.getElementById("np-vacc").checked,
    sterilized: document.getElementById("np-ster").checked,
    kids_ok: document.getElementById("np-kids").checked,
    other_pets_ok: document.getElementById("np-pets").checked,
    apartment_ok: document.getElementById("np-apt").checked,
    energy_level: parseInt(document.getElementById("np-energy").value, 10) || 3,
    alone_hours_max: parseInt(document.getElementById("np-alone").value, 10) || 8,
    experience_needed: 1,
    days_in_shelter: parseInt(document.getElementById("np-days").value, 10) || 30,
    photo_count: Math.max(1, state.uploadedGalleryUrls.length || (state.uploadedPhotoDataUrl ? 1 : 1)),
    city: document.getElementById("np-city").value.trim() || "Минск",
    shelter_name: state.authUser?.role === "shelter" ? state.authUser.name : "Приют «Доброе сердце»",
    curator_contact: document.getElementById("np-contact").value.trim() || "@volunteer_minsk",
    description: document.getElementById("np-desc").value.trim(),
    image_url: state.uploadedPhotoDataUrl,
    gallery_urls: state.uploadedGalleryUrls,
  };
}

document.getElementById("assist-btn").addEventListener("click", async () => {
  const base = gatherNewPetPayload();
  const res = await accountFetch("/api/pets/assist", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: base.name,
      species: base.species,
      breed: base.breed,
      age_months: base.age_months,
      size: base.size,
      color: base.color,
      is_dark_coat: base.is_dark_coat,
      health_status: base.health_status,
      special_needs_note: base.special_needs_note,
      vaccinated: base.vaccinated,
      sterilized: base.sterilized,
      kids_ok: base.kids_ok,
      other_pets_ok: base.other_pets_ok,
      apartment_ok: base.apartment_ok,
      energy_level: base.energy_level,
      alone_hours_max: base.alone_hours_max,
      days_in_shelter: base.days_in_shelter,
      photo_count: base.photo_count,
      raw_notes: document.getElementById("np-notes").value,
    }),
  });
  const data = await res.json();
  document.getElementById("np-desc").value = data.generated_description;

  const pct = Math.round(data.risk_score * 100);
  document.getElementById("assist-risk-val").textContent = `${pct}% (${data.risk_level.toUpperCase()})`;
  document.getElementById("assist-risk-bar").style.width = `${pct}%`;
  document.getElementById("assist-factors").innerHTML = data.risk_factors.map((f) => `<li>${f}</li>`).join("");
  document.getElementById("assist-tags").innerHTML = data.recommended_tags.map((t) => `<span class="reason-chip">${t}</span>`).join("");
});

document.getElementById("new-pet-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = gatherNewPetPayload();
  const res = await accountFetch("/api/pets", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (res.ok) {
    const created = await res.json();
    document.getElementById("shelter-save-msg").innerHTML = `
      <span class="save-msg">✓ Питомец «${created.name}» добавлен в живую ленту! Перейдите во вкладку «Лента (Свайпы)».</span>
    `;
    state.uploadedPhotoDataUrl = null;
    state.uploadedGalleryUrls = [];
    await loadCatalog();
    await loadRecommendations();
  }
});

// ---------------- A/B Simulation Tab ----------------
async function runSimulation() {
  const nUsers = parseInt(document.getElementById("sim-users").value, 10) || 300;
  const alpha = parseFloat(document.getElementById("sim-alpha").value) || 0.35;

  const res = await accountFetch("/api/simulate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ n_users: nUsers, swipes_per_user: 7, alpha, beta: 0.18 }),
  });
  const data = await res.json();
  state.simLoaded = true;

  document.getElementById("sim-summary-banner").textContent = data.summary_text;
  renderKpiCards(data.baseline, data.fair_ai);
  renderGroupedBarSvg(data.baseline, data.fair_ai);
  renderParetoSvg(data.baseline, data.pareto_curve);
}

document.getElementById("run-sim-btn").addEventListener("click", runSimulation);

function renderKpiCards(base, fair) {
  const giniDrop = Math.round(((base.exposure_gini - fair.exposure_gini) / Math.max(base.exposure_gini, 0.001)) * 100);
  const vulnLift = (fair.vulnerable_matches / Math.max(base.vulnerable_matches, 1)).toFixed(2);
  const covDiff = (fair.catalog_coverage_pct - base.catalog_coverage_pct).toFixed(1);
  const likeDiff = (fair.overall_like_rate_pct - base.overall_like_rate_pct).toFixed(1);

  const cards = [
    {
      title: "Неравенство показов — ниже = честнее (Exposure Gini)",
      main: fair.exposure_gini.toFixed(3),
      base: `Baseline: ${base.exposure_gini.toFixed(3)}`,
      delta: `-${giniDrop}% неравенства`,
      good: giniDrop > 0,
    },
    {
      title: "Доля животных, получивших показы (Catalog Coverage ≥3)",
      main: `${fair.catalog_coverage_pct}%`,
      base: `Baseline: ${base.catalog_coverage_pct}%`,
      delta: `${covDiff >= 0 ? "+" : ""}${covDiff} п.п.`,
      good: parseFloat(covDiff) >= 0,
    },
    {
      title: "Мэтчи взрослых и особенных (Vulnerable Matches)",
      main: `${fair.vulnerable_matches}`,
      base: `Baseline: ${base.vulnerable_matches}`,
      delta: `Рост в ${vulnLift}x`,
      good: fair.vulnerable_matches >= base.vulnerable_matches,
    },
    {
      title: "Средний процент лайков (Overall Like Rate / CTR)",
      main: `${fair.overall_like_rate_pct}%`,
      base: `Baseline: ${base.overall_like_rate_pct}%`,
      delta: `${likeDiff >= 0 ? "+" : ""}${likeDiff} п.п.`,
      good: false,
    },
  ];

  document.getElementById("kpi-grid").innerHTML = cards
    .map((c) => `
      <div class="kpi-card">
        <div class="kpi-title">${c.title}</div>
        <div class="kpi-values">
          <span class="kpi-main">${c.main}</span>
          <span class="kpi-base">${c.base}</span>
        </div>
        <span class="kpi-delta ${c.good ? "good" : "neutral"}">${c.delta}</span>
      </div>
    `)
    .join("");
}

function renderGroupedBarSvg(base, fair) {
  const groups = [
    { label: "Покрытие (%)", b: base.catalog_coverage_pct, f: fair.catalog_coverage_pct },
    { label: "Показы уязвимым (%)", b: base.vulnerable_impression_share_pct, f: fair.vulnerable_impression_share_pct },
    { label: "Like Rate (%)", b: base.overall_like_rate_pct, f: fair.overall_like_rate_pct },
  ];
  const W = 500, H = 260, padL = 44, padB = 42, padT = 24;
  const chartH = H - padB - padT;
  const groupW = (W - padL - 20) / groups.length;

  let bars = "";
  groups.forEach((g, idx) => {
    const x0 = padL + idx * groupW + 22;
    const hB = (g.b / 100) * chartH;
    const hF = (g.f / 100) * chartH;
    bars += `
      <rect x="${x0}" y="${padT + chartH - hB}" width="32" height="${hB}" rx="4" fill="#94a3b8"/>
      <text x="${x0 + 16}" y="${padT + chartH - hB - 5}" text-anchor="middle" font-size="11" fill="#475569">${g.b}</text>
      <rect x="${x0 + 38}" y="${padT + chartH - hF}" width="32" height="${hF}" rx="4" fill="#1d8a7e"/>
      <text x="${x0 + 54}" y="${padT + chartH - hF - 5}" text-anchor="middle" font-size="11" font-weight="bold" fill="#14695f">${g.f}</text>
      <text x="${x0 + 35}" y="${H - 16}" text-anchor="middle" font-size="11.5" fill="#1f2933">${g.label}</text>
    `;
  });

  document.getElementById("chart-bars").innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;">
      <line x1="${padL}" y1="${padT + chartH}" x2="${W - 14}" y2="${padT + chartH}" stroke="#cbd5e1"/>
      ${bars}
      <rect x="${W - 175}" y="6" width="10" height="10" rx="2" fill="#94a3b8"/><text x="${W - 160}" y="15" font-size="11" fill="#475569">Baseline CTR</text>
      <rect x="${W - 82}" y="6" width="10" height="10" rx="2" fill="#1d8a7e"/><text x="${W - 67}" y="15" font-size="11" fill="#14695f">Fair-AI</text>
    </svg>
  `;
}

function renderParetoSvg(base, curve) {
  const W = 500, H = 260, padL = 52, padR = 24, padT = 26, padB = 40;
  const allPoints = [...curve, base];
  const minX = Math.min(...allPoints.map((p) => p.overall_like_rate_pct)) - 2;
  const maxX = Math.max(...allPoints.map((p) => p.overall_like_rate_pct)) + 2;
  const minY = Math.max(0, Math.min(...allPoints.map((p) => p.vulnerable_matches)) - 60);
  const maxY = Math.max(...allPoints.map((p) => p.vulnerable_matches)) + 60;

  const mapX = (x) => padL + ((x - minX) / Math.max(maxX - minX, 1)) * (W - padL - padR);
  const mapY = (y) => padT + (1 - (y - minY) / Math.max(maxY - minY, 1)) * (H - padT - padB);

  const polylinePts = curve.map((p) => `${mapX(p.overall_like_rate_pct).toFixed(1)},${mapY(p.vulnerable_matches).toFixed(1)}`).join(" ");
  const dots = curve.map((p) => {
    const cx = mapX(p.overall_like_rate_pct);
    const cy = mapY(p.vulnerable_matches);
    return `
      <circle cx="${cx}" cy="${cy}" r="5" fill="#e06346"/>
      <text x="${cx + 7}" y="${cy - 6}" font-size="10.5" fill="#9b3720">α=${p.alpha}</text>
    `;
  }).join("");

  const bx = mapX(base.overall_like_rate_pct);
  const by = mapY(base.vulnerable_matches);

  document.getElementById("chart-pareto").innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;">
      <line x1="${padL}" y1="${H - padB}" x2="${W - padR}" y2="${H - padB}" stroke="#cbd5e1"/>
      <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${H - padB}" stroke="#cbd5e1"/>
      <polyline points="${polylinePts}" fill="none" stroke="#e06346" stroke-width="2.5"/>
      ${dots}
      <rect x="${bx - 5}" y="${by - 5}" width="10" height="10" fill="#1f2933"/>
      <text x="${bx + 8}" y="${by + 4}" font-size="11" font-weight="bold" fill="#1f2933">Baseline CTR</text>
      <text x="${(padL + W - padR) / 2}" y="${H - 10}" text-anchor="middle" font-size="11.5" fill="#475569">Общий Like Rate (%)</text>
      <text x="14" y="${(padT + H - padB) / 2}" transform="rotate(-90 14 ${(padT + H - padB) / 2})" text-anchor="middle" font-size="11.5" fill="#475569">Мэтчи уязвимых</text>
    </svg>
  `;
}

async function loadModelHealth() {
  try {
    const res = await accountFetch("/api/health");
    const data = await res.json();
    const pill = document.getElementById("model-status-pill");
    if (!pill) return;
    if (data.is_kaggle_ensemble) {
      const auc = data.kaggle_metrics && data.kaggle_metrics.oof_roc_auc_blend
        ? data.kaggle_metrics.oof_roc_auc_blend.toFixed(3)
        : "0.728";
      pill.textContent = `Kaggle 5×LGB + 5×CatBoost · AUC ${auc}`;
      pill.classList.remove("subtle");
    } else {
      pill.textContent = `Локальная ML (${data.risk_model_source})`;
    }
  } catch (e) {
    // ignore
  }
}

async function loadKaggleReport() {
  const section = document.getElementById("kaggle-report-section");
  if (!section) return;
  try {
    const res = await accountFetch("/api/kaggle-report");
    const data = await res.json();
    const m = data.metrics || {};
    const ab = data.ab_summary || null;

    const badge = document.getElementById("kaggle-source-badge");
    if (badge) {
      badge.textContent = data.is_kaggle_ensemble
        ? "Активен: Kaggle 5×LGB + 5×CatBoost"
        : `Источник: ${data.model_source}`;
    }

    const kpiCards = [];
    if (m.oof_roc_auc_blend !== undefined) {
      kpiCards.push({
        title: "Точность оценки риска ожидания (OOF ROC-AUC Blend)",
        main: m.oof_roc_auc_blend.toFixed(3),
        sub: `PR-AUC: ${(m.oof_pr_auc_blend || 0).toFixed(3)}`,
      });
    }
    if (m.oof_never_roc_auc !== undefined) {
      kpiCards.push({
        title: "Точность «не забрали за 100 дн.» (Never-Adopted AUC)",
        main: m.oof_never_roc_auc.toFixed(3),
        sub: "Риск остаться без дома",
      });
    }
    if (m.oof_adoption_speed_qwk !== undefined) {
      kpiCards.push({
        title: "Точность скорости пристройства (AdoptionSpeed QWK)",
        main: m.oof_adoption_speed_qwk.toFixed(3),
        sub: "Официальная метрика соревнования",
      });
    }
    if (ab && ab.baseline && ab.fair_ai) {
      kpiCards.push({
        title: "Рост охвата на PetFinder, 500 анкет (Catalog Coverage)",
        main: `${ab.baseline.catalog_coverage_pct}% → ${ab.fair_ai.catalog_coverage_pct}%`,
        sub: `Gini: ${ab.baseline.exposure_gini.toFixed(3)} → ${ab.fair_ai.exposure_gini.toFixed(3)}`,
      });
    }

    document.getElementById("kaggle-kpi-grid").innerHTML = kpiCards
      .map((c) => `
        <div class="kpi-card">
          <div class="kpi-title">${c.title}</div>
          <div class="kpi-values"><span class="kpi-main">${c.main}</span></div>
          <span class="kpi-delta good">${c.sub}</span>
        </div>
      `)
      .join("");

    const charts = data.charts || [];
    document.getElementById("kaggle-charts-grid").innerHTML = charts
      .map((ch) => `
        <div class="chart-card">
          <h3>${ch.title}</h3>
          <a href="${ch.url}" target="_blank" rel="noopener">
            <img class="kaggle-chart-img" src="${ch.url}" alt="${ch.title}" />
          </a>
        </div>
      `)
      .join("");
  } catch (e) {
    // ignore
  }
}

// ---------------- Owner Cabinet Tab (Двусторонний выбор) ----------------
document.querySelectorAll("#owner-filters .mode-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#owner-filters .mode-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.ownerFilter = btn.dataset.status;
    loadOwnerApplications();
  });
});

async function loadOwnerApplications() {
  const container = document.getElementById("owner-apps-list");
  if (!container) return;
  const res = await accountFetch(`/api/applications?user_id=${encodeURIComponent(currentUserId())}&status=${encodeURIComponent(state.ownerFilter)}`);
  const data = await res.json();
  const items = data.items || [];

  const navPending = document.getElementById("nav-pending-badge");
  const navChat = document.getElementById("nav-chat-badge");
  if (navPending) {
    navPending.textContent = data.pending_count || 0;
    navPending.classList.toggle("hidden", !data.pending_count);
  }
  if (navChat) {
    navChat.textContent = data.matched_count || 0;
    navChat.classList.toggle("hidden", !data.matched_count);
  }

  if (!items.length) {
    const emptyMsg = state.ownerFilter === "pending"
      ? "Нет откликов в ожидании. Свайпните карточку вправо («Откликнуться») во вкладке «Лента»!"
      : "В этой категории пока пусто.";
    container.innerHTML = `<div class="panel-box empty-state">${emptyMsg}</div>`;
    return;
  }

  const statusLabels = {
    pending: "⏳ Ожидает решения",
    matched: "♥ Взаимный мэтч (чат открыт)",
    rejected: "✕ Отклонён",
  };

  container.innerHTML = items.map((app) => {
    const p = app.pet;
    const u = app.adopter_profile;
    const thumb = p.image_url
      ? `<img src="${p.image_url}" alt="${p.name}" />`
      : "";
    const highlightsHtml = (app.fit_highlights || [])
      .map((h) => `<span class="reason-chip">✓ ${h}</span>`)
      .join("");
    const warningsHtml = (app.fit_warnings || []).length
      ? app.fit_warnings.map((w) => `<span class="warning-chip">⚠ ${w}</span>`).join("")
      : `<span class="muted">Критичных рисков возврата не обнаружено</span>`;

    const decisionBlock = app.status === "pending"
      ? `
        <div class="owner-decision-box" data-app-id="${app.id}">
          <div class="preset-chips">
            <button type="button" class="preset-chip" data-preset="Отлично подходите по графику и условиям!">Отлично подходите!</button>
            <button type="button" class="preset-chip" data-preset="Нужно, чтобы дома кто-то был чаще.">Мало времени дома</button>
            <button type="button" class="preset-chip" data-preset="Для этого питомца нужен опыт содержания.">Нужен опыт</button>
            <button type="button" class="preset-chip" data-preset="Уже выбрали другую семью, спасибо за отклик!">Выбрали другую семью</button>
          </div>
          <div class="owner-decision-row">
            <input type="text" class="owner-feedback-input" id="fb-${app.id}" placeholder="Комментарий / обратная связь кандидату (необязательно)" />
            <button type="button" class="btn-danger" data-decide="reject" data-id="${app.id}">✕ Отклонить</button>
            <button type="button" class="btn-primary" data-decide="approve" data-id="${app.id}">♥ Выбрать хозяином (Открыть чат)</button>
          </div>
        </div>
      `
      : `
        <div class="owner-decision-box">
          <div class="owner-decision-row">
            <span><strong>Обратная связь хозяина:</strong> ${app.owner_feedback || "—"}</span>
            ${app.status === "matched"
              ? `<button type="button" class="btn-primary" data-open-chat="${app.id}">Открыть чат →</button>`
              : ""}
          </div>
        </div>
      `;

    return `
      <article class="app-card">
        <div class="app-card-head">
          <div class="app-pet-mini">
            ${thumb}
            <div>
              <strong>${p.name}</strong> (${formatAge(p.age_months)}) · ${p.shelter_name}
              <div class="muted">Отклик от ${app.created_at} · Риск ожидания (ML): ${Math.round(app.risk_score * 100)}%</div>
            </div>
          </div>
          <span class="app-status-pill ${app.status}">${statusLabels[app.status]}</span>
        </div>

        <div class="app-adopter-box">
          <strong>Анкета кандидата:</strong> 📍 ${u.city} · ${u.housing === "apartment" ? "Квартира" : "Частный дом"} ·
          Вне дома ${u.hours_away} ч/день · Активность ${u.activity_level}/5 · Опыт ${u.experience_level}/3 ·
          Готовность ко «Второму шансу»: ${Math.round(u.openness * 100)}% ·
          ${u.has_kids ? "Есть дети" : "Без маленьких детей"} · ${u.has_other_pets ? "Есть другие животные" : "Без других животных"}
          <div style="margin-top:6px;"><em>«${u.bio}»</em></div>
        </div>

        <div class="fit-cols">
          <div>
            <div class="sub-title">Почему подходит (ML-совместимость ${Math.round(app.compatibility_score * 100)}%):</div>
            <div class="tags-row">${highlightsHtml}</div>
          </div>
          <div>
            <div class="sub-title">На что обратить внимание хозяину:</div>
            <div class="tags-row">${warningsHtml}</div>
          </div>
        </div>

        ${decisionBlock}
      </article>
    `;
  }).join("");

  container.querySelectorAll(".preset-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const box = chip.closest(".owner-decision-box");
      const input = box.querySelector(".owner-feedback-input");
      if (input) input.value = chip.dataset.preset;
    });
  });

  container.querySelectorAll("[data-decide]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const appId = btn.dataset.id;
      const decision = btn.dataset.decide;
      const fbEl = document.getElementById(`fb-${appId}`);
      decideApplication(appId, decision, fbEl ? fbEl.value : "");
    });
  });

  container.querySelectorAll("[data-open-chat]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeChatId = btn.dataset.openChat;
      switchTab("chats");
    });
  });
}

async function decideApplication(applicationId, decision, feedback) {
  const res = await accountFetch(`/api/applications/${encodeURIComponent(applicationId)}/decision`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ decision, feedback }),
  });
  const appItem = await res.json();
  await refreshMatches();
  await loadOwnerApplications();
  await loadChats();

  if (decision === "approve") {
    showMatchModal(appItem);
  } else {
    showToast(`Отклик по ${appItem.pet.name} отклонён с обратной связью.`);
  }
}

// ---------------- Chats Tab (Только после взаимного мэтча) ----------------
async function loadChats() {
  const listEl = document.getElementById("chat-threads-list");
  const winEl = document.getElementById("chat-window");
  if (!listEl || !winEl) return;

  const res = await accountFetch(`/api/chats/${encodeURIComponent(currentUserId())}`);
  const data = await res.json();
  const threads = data.items || [];

  if (!threads.length) {
    listEl.innerHTML = `<div class="muted" style="font-size:13px;">Взаимных мэтчей пока нет.</div>`;
    winEl.innerHTML = `
      <div class="empty-state">
        <h3>Пока нет открытых чатов</h3>
        <p class="muted">Чаты открываются только после взаимного выбора: отправьте отклик в «Ленте» и подтвердите его в «Кабинете хозяина».</p>
      </div>
    `;
    return;
  }

  if (!state.activeChatId || !threads.some((t) => t.id === state.activeChatId)) {
    state.activeChatId = threads[0].id;
  }

  listEl.innerHTML = threads.map((t) => {
    const lastMsg = t.messages.length ? t.messages[t.messages.length - 1].text : "Чат открыт";
    const thumb = t.pet.image_url ? `<img src="${t.pet.image_url}" alt="${t.pet.name}" />` : "";
    return `
      <button type="button" class="chat-thread-item ${t.id === state.activeChatId ? "active" : ""}" data-thread-id="${t.id}">
        ${thumb}
        <div>
          <div><strong>${t.pet.name}</strong> · ${t.pet.city}</div>
          <div class="chat-thread-preview">${lastMsg}</div>
        </div>
      </button>
    `;
  }).join("");

  listEl.querySelectorAll("[data-thread-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeChatId = btn.dataset.threadId;
      renderActiveChat(threads.find((t) => t.id === state.activeChatId));
      listEl.querySelectorAll(".chat-thread-item").forEach((el) => {
        el.classList.toggle("active", el.dataset.threadId === state.activeChatId);
      });
    });
  });

  const active = threads.find((t) => t.id === state.activeChatId);
  renderActiveChat(active);
}

function renderActiveChat(thread) {
  const winEl = document.getElementById("chat-window");
  if (!thread || !winEl) return;

  const msgsHtml = (thread.messages || []).map((m) => `
    <div class="chat-bubble ${m.sender}">
      <div class="chat-meta">${m.sender_name} · ${m.timestamp}</div>
      <div>${m.text}</div>
    </div>
  `).join("");

  const checklistHtml = (thread.adaptation_checklist || []).map((t) => `<li>${t}</li>`).join("");

  winEl.innerHTML = `
    <div class="chat-header">
      <div>
        <h3 style="margin:0;">Чат по питомцу: ${thread.pet.name}</h3>
        <div class="muted">${thread.pet.shelter_name} · Куратор ${thread.pet.curator_contact}</div>
      </div>
      <span class="app-status-pill matched">♥ Взаимный выбор</span>
    </div>

    <details style="margin-top:8px;">
      <summary style="cursor:pointer;font-size:13px;font-weight:700;color:var(--teal-dark);">Стартовый чек-лист адаптации</summary>
      <ul class="mini-list" style="margin-top:6px;">${checklistHtml}</ul>
    </details>

    <div class="chat-messages" id="chat-messages-feed">${msgsHtml}</div>

    <form class="chat-composer" id="chat-send-form">
      <div class="role-switch">
        <span class="muted">Писать в демо как:</span>
        <button type="button" class="mode-btn ${state.chatSenderRole === "adopter" ? "active" : ""}" data-role="adopter">Усыновитель (Вы)</button>
        <button type="button" class="mode-btn ${state.chatSenderRole === "owner" ? "active" : ""}" data-role="owner">Хозяин / Куратор</button>
      </div>
      <div class="chat-input-row">
        <input id="chat-text-input" type="text" placeholder="Напишите сообщение для знакомства..." required />
        <button type="submit" class="btn-primary">Отправить</button>
      </div>
    </form>
  `;

  const feed = document.getElementById("chat-messages-feed");
  if (feed) feed.scrollTop = feed.scrollHeight;

  winEl.querySelectorAll("[data-role]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.chatSenderRole = btn.dataset.role;
      winEl.querySelectorAll("[data-role]").forEach((b) => {
        b.classList.toggle("active", b.dataset.role === state.chatSenderRole);
      });
    });
  });

  document.getElementById("chat-send-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("chat-text-input");
    const text = input.value.trim();
    if (!text) return;
    const res = await accountFetch(`/api/chats/${encodeURIComponent(thread.id)}/messages`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sender: state.chatSenderRole, text }),
    });
    if (res.ok) {
      input.value = "";
      await loadChats();
    } else {
      const err = await res.json();
      showToast(err.detail || "Не удалось отправить сообщение");
    }
  });
}

// ---------------- Содержательный портрет по свайпам ----------------
async function openTastePortraitModal() {
  const modal = document.getElementById("portrait-modal");
  if (!modal) return;
  modal.classList.remove("hidden");

  const res = await accountFetch(`/api/taste-portrait/${encodeURIComponent(currentUserId())}`);
  const d = await res.json();

  document.getElementById("portrait-emoji").textContent = d.archetype_emoji || "🐾";
  document.getElementById("portrait-archetype").textContent = d.archetype_title;
  document.getElementById("portrait-confidence").textContent = d.confidence_label;
  document.getElementById("portrait-narrative").textContent = d.narrative;

  document.getElementById("portrait-species-label").textContent =
    `Кошки ${d.cat_affinity_pct}% · Собаки ${d.dog_affinity_pct}%`;
  document.getElementById("portrait-species-bar").style.width = `${d.cat_affinity_pct}%`;

  document.getElementById("portrait-energy-label").textContent =
    `${d.preferred_energy_label} (${d.preferred_energy_pct}%)`;
  document.getElementById("portrait-energy-bar").style.width = `${d.preferred_energy_pct}%`;

  const deltaTxt = d.openness_delta_pct === 0
    ? ""
    : ` (${d.openness_delta_pct > 0 ? "+" : ""}${d.openness_delta_pct}% по свайпам)`;
  document.getElementById("portrait-openness-label").textContent = `${d.openness_pct}%${deltaTxt}`;
  document.getElementById("portrait-openness-bar").style.width = `${d.openness_pct}%`;

  document.getElementById("portrait-size-chip").textContent = d.preferred_size_label;
  document.getElementById("portrait-swipes-chip").textContent = d.swipes_count;
  document.getElementById("portrait-vuln-chip").textContent = `${d.vulnerable_like_share_pct}%`;

  document.getElementById("portrait-likes-traits").innerHTML = (d.likes_traits || [])
    .map((t) => `<span class="reason-chip">✓ ${t}</span>`)
    .join("");
  document.getElementById("portrait-dislikes-traits").innerHTML = (d.dislikes_traits || [])
    .map((t) => `<span class="warning-chip">${t}</span>`)
    .join("");

  document.getElementById("portrait-top-matches").innerHTML = (d.top_matches || [])
    .map((m) => `
      <div class="portrait-pet-card">
        ${m.image_url ? `<img src="${m.image_url}" alt="${m.name}" />` : ""}
        <div class="portrait-pet-body">
          <div class="portrait-pet-title">${m.name}, ${formatAge(m.age_months)}</div>
          <div class="muted">Совместимость: <strong>${m.compatibility_pct}%</strong> · Риск: ${m.risk_pct}%</div>
          <div style="margin-top:4px;">${m.why_fit}</div>
        </div>
      </div>
    `)
    .join("");
}

function closeTastePortraitModal() {
  const modal = document.getElementById("portrait-modal");
  if (modal) modal.classList.add("hidden");
}

document.getElementById("open-portrait-btn").addEventListener("click", openTastePortraitModal);
document.getElementById("open-portrait-sidebar-btn").addEventListener("click", openTastePortraitModal);
document.getElementById("close-portrait-btn").addEventListener("click", closeTastePortraitModal);
document.getElementById("portrait-close-footer-btn").addEventListener("click", closeTastePortraitModal);
document.getElementById("portrait-modal").addEventListener("click", (e) => {
  if (e.target.id === "portrait-modal") closeTastePortraitModal();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    closeTastePortraitModal();
    closeDonateModal();
  }
});

// ---------------- Catalog ----------------
async function loadCatalog() {
  const params = new URLSearchParams({
    species: document.getElementById("cat-species")?.value || "all",
    health_status: document.getElementById("cat-health")?.value || "all",
    age_group: document.getElementById("cat-age")?.value || "all",
    city: document.getElementById("cat-city")?.value || "all",
    sort: document.getElementById("cat-sort")?.value || "risk_desc",
    q: document.getElementById("cat-search")?.value || "",
  });
  const grid = document.getElementById("catalog-grid");
  const countLabel = document.getElementById("catalog-count-label");
  if (!grid) return;

  try {
    const res = await accountFetch(`/api/catalog?${params.toString()}`);
    const data = await res.json();
    const items = data.items || [];
    if (countLabel) {
      countLabel.textContent = `Найдено питомцев: ${items.length}`;
    }
    if (!items.length) {
      grid.innerHTML = `<div class="panel-box empty-state" style="grid-column:1/-1;">По выбранным фильтрам питомцев не найдено.</div>`;
      return;
    }

    grid.innerHTML = items.map((row) => {
      const pet = row.pet;
      const raised = Number(row.donations_raised || 0);
      const goal = Number(row.donation_goal || 100);
      const pct = Math.min(100, Math.round((raised / goal) * 100));
      const healthBadge = {
        healthy: "Здоров",
        minor_needs: "Лёгкий уход",
        special_needs: "Особенный",
      }[pet.health_status] || pet.health_status;
      const photosCount = (pet.gallery_urls && pet.gallery_urls.length) || (pet.image_url ? 1 : 0);

      const photoHtml = pet.image_url
        ? `<img src="${pet.image_url}" alt="${pet.name}" loading="lazy" />`
        : buildPetSvgPortrait(pet);

      return `
        <article class="catalog-card">
          <div class="catalog-media cat-open-detail" data-pet-id="${pet.id}" style="cursor:pointer;">
            ${photoHtml}
            <span class="catalog-risk-badge ${row.is_vulnerable ? "vuln" : ""}">
              ${row.is_vulnerable ? "💛 Давно ждёт дом" : "🐾 Ищет семью"}
            </span>
            ${photosCount > 1 ? `<span class="catalog-photo-count">📷 ${photosCount}</span>` : ""}
          </div>
          <div class="catalog-body">
            <div class="catalog-title-row">
              <h3 class="cat-open-detail" data-pet-id="${pet.id}" style="cursor:pointer;">${pet.name}, ${formatAge(pet.age_months)}</h3>
              <span class="muted">${pet.city}</span>
            </div>
            <div class="catalog-meta">${pet.species === "dog" ? "Собака" : "Кошка"} · ${pet.breed} · ${healthBadge}</div>
            <div class="catalog-shelter">🏠 ${pet.shelter_name}</div>
            <p class="catalog-desc">${pet.description}</p>

            <div class="catalog-progress">
              <div class="score-label">
                <span>Собрано на уход:</span>
                <strong>${raised.toFixed(0)} / ${goal.toFixed(0)} BYN</strong>
              </div>
              <div class="bar-track"><div class="bar-fill teal" style="width:${pct}%"></div></div>
            </div>

            <div class="catalog-actions">
              <button type="button" class="btn-secondary cat-open-detail" data-pet-id="${pet.id}">Подробнее</button>
              <button type="button" class="btn-primary cat-donate-btn" data-pet-id="${pet.id}" data-pet-name="${pet.name}">💝 Помочь</button>
            </div>
          </div>
        </article>
      `;
    }).join("");

    grid.querySelectorAll(".cat-donate-btn").forEach((btn) => {
      btn.addEventListener("click", () => openDonateModal(btn.dataset.petId, btn.dataset.petName));
    });
    grid.querySelectorAll(".cat-open-detail").forEach((el) => {
      el.addEventListener("click", () => openPetDetailModal(el.dataset.petId));
    });
  } catch (_err) {
    grid.innerHTML = `<div class="panel-box empty-state" style="grid-column:1/-1;">Ошибка загрузки каталога.</div>`;
  }
}

["cat-species", "cat-health", "cat-age", "cat-city", "cat-sort"].forEach((id) => {
  const el = document.getElementById(id);
  if (el) el.addEventListener("change", loadCatalog);
});
const catSearch = document.getElementById("cat-search");
if (catSearch) {
  let searchTimer = null;
  catSearch.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadCatalog, 220);
  });
}

// ---------------- Donations Modal ----------------
function openDonateModal(petId = "", petName = "Общий фонд приюта") {
  const modal = document.getElementById("donate-modal");
  if (!modal) return;
  if (!state.charityCategories.length) loadCharityCategories();
  document.getElementById("don-pet-id").value = petId || "";
  document.getElementById("donate-modal-title").textContent = petId
    ? `Помочь питомцу: ${petName}`
    : "Помочь общему фонду приюта";
  modal.classList.remove("hidden");
}

function closeDonateModal() {
  const modal = document.getElementById("donate-modal");
  if (modal) modal.classList.add("hidden");
}

document.querySelectorAll(".donate-preset-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".donate-preset-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("don-amount").value = btn.dataset.amount;
  });
});

const btnDonateCurrent = document.getElementById("btn-donate-current");
if (btnDonateCurrent) {
  btnDonateCurrent.addEventListener("click", () => {
    const item = state.queue[state.currentIndex];
    if (item && item.pet) {
      openDonateModal(item.pet.id, item.pet.name);
    } else {
      openDonateModal("", "Общий фонд приюта");
    }
  });
}

const catDonateGeneral = document.getElementById("catalog-donate-general-btn");
if (catDonateGeneral) {
  catDonateGeneral.addEventListener("click", () => openDonateModal("", "Общий фонд приюта"));
}

const charityDonateBtn = document.getElementById("charity-donate-btn");
if (charityDonateBtn) {
  charityDonateBtn.addEventListener("click", () => openDonateModal("", "Общий фонд приюта"));
}

document.getElementById("close-donate-btn")?.addEventListener("click", closeDonateModal);
document.getElementById("donate-cancel-btn")?.addEventListener("click", closeDonateModal);
document.getElementById("donate-modal")?.addEventListener("click", (e) => {
  if (e.target.id === "donate-modal") closeDonateModal();
});

document.getElementById("donate-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const petId = document.getElementById("don-pet-id").value || null;
  const amount = parseFloat(document.getElementById("don-amount").value);
  const category = document.getElementById("don-category").value;
  const donorName = document.getElementById("don-name").value.trim() || "Гость";
  const comment = document.getElementById("don-comment").value.trim();

  if (!amount || amount <= 0) {
    showToast("Введите корректную сумму больше 0");
    return;
  }

  try {
    const res = await accountFetch("/api/donations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        pet_id: petId,
        amount,
        category,
        donor_name: donorName,
        comment,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.detail || "Ошибка при отправке пожертвования");
      return;
    }
    closeDonateModal();
    document.getElementById("don-comment").value = "";
    showToast(`Спасибо, ${donorName}! Пожертвование ${amount} BYN сохранено в отчёт.`);
    if (document.getElementById("tab-catalog").classList.contains("active")) {
      loadCatalog();
    }
    if (document.getElementById("tab-charity").classList.contains("active")) {
      loadCharitySummary();
    }
  } catch (_err) {
    showToast("Не удалось сохранить пожертвование");
  }
});

// ---------------- Charity Summary & Transparency ----------------
function fillCategorySelect(selectId, currentValue) {
  const select = document.getElementById(selectId);
  if (!select) return;
  const cats = state.charityCategories;
  if (!cats || !cats.length) return;
  const prev = currentValue || select.value;
  select.innerHTML = "";
  cats.forEach((cat) => {
    const opt = document.createElement("option");
    opt.value = cat;
    opt.textContent = cat;
    select.appendChild(opt);
  });
  if (prev && cats.includes(prev)) select.value = prev;
}

async function loadCharityCategories() {
  try {
    const res = await accountFetch("/api/charity/categories");
    if (!res.ok) return;
    const data = await res.json();
    state.charityCategories = data.items || [];
    fillCategorySelect("exp-category");
    fillCategorySelect("don-category");
  } catch (_err) {}
}

async function loadCharitySummary() {
  try {
    const [res] = await Promise.all([
      accountFetch("/api/charity/summary"),
      loadCharityCategories(),
    ]);
    const data = await res.json();
    if (state.authUser && state.authUser.role === "user") {
      try {
        const meRes = await accountFetch("/api/charity/me");
        state.myImpact = meRes.ok ? await meRes.json() : null;
      } catch (_meErr) {
        state.myImpact = null;
      }
    } else {
      state.myImpact = null;
    }
    renderCharitySummary(data);
  } catch (_err) {
    showToast("Не удалось загрузить отчёт благотворительности");
  }
}

function renderCharitySummary(data) {
  const kpiGrid = document.getElementById("charity-kpi-grid");
  const catsEl = document.getElementById("charity-categories");
  const donList = document.getElementById("charity-donations-list");
  const expList = document.getElementById("charity-expenses-list");
  if (!kpiGrid || !data) return;

  const staffRole = state.authUser && (state.authUser.role === "shelter" || state.authUser.role === "admin");
  const scope = data.scope || (staffRole ? "owner" : "public");
  const isOwner = scope === "owner";
  const totals = data.platform_totals || {};

  // Role-aware copy & block visibility: internal expenses stay with the shelter/admin.
  const titleEl = document.getElementById("charity-title");
  const subtitleEl = document.getElementById("charity-subtitle");
  const catsTitleEl = document.getElementById("charity-categories-title");
  const timelineTitleEl = document.getElementById("charity-timeline-title");
  const chartsGrid = document.getElementById("charity-charts-grid");
  const expensesPanel = document.getElementById("charity-expenses-panel");
  const categoryAddPanel = document.getElementById("charity-category-add");
  const donutCard = document.getElementById("charity-donut-card");
  const myImpactPanel = document.getElementById("charity-my-impact");

  if (titleEl) titleEl.textContent = isOwner
    ? "Итоги и прозрачный отчёт благотворительности"
    : "Прозрачный отчёт благотворительности";
  if (subtitleEl) subtitleEl.textContent = isOwner
    ? "Честная статистика в реальном времени из БД: сколько средств собрано, на что конкретно потрачено и сколько питомцев нашли дом."
    : "Открытая статистика: сколько средств собрано, на что мы собираем помощь и сколько питомцев нашли дом.";
  if (catsTitleEl) catsTitleEl.textContent = isOwner
    ? "Куда идут средства (собрано vs потрачено по статьям)"
    : "На что собираем средства (по статьям)";
  if (timelineTitleEl) timelineTitleEl.textContent = isOwner
    ? "Динамика сборов и расходов по дням (BYN)"
    : "Динамика сборов по дням (BYN)";
  expensesPanel?.classList.toggle("hidden", !isOwner);
  categoryAddPanel?.classList.toggle("hidden", !isOwner);
  donutCard?.classList.toggle("hidden", !isOwner);
  // Timeline ("Динамика сборов по дням") and expense charts stay with the shelter/admin.
  chartsGrid?.classList.toggle("hidden", !isOwner);

  const donatedKpi = `
    <div class="kpi-card">
      <div class="kpi-val" style="color:var(--teal);">${Number(data.total_donated).toFixed(0)} BYN</div>
      <div class="kpi-label">Собрано всего (${data.donations_count} переводов)</div>
    </div>
  `;
  const petsKpi = `
    <div class="kpi-card">
      <div class="kpi-val">${totals.pets_count || 0}</div>
      <div class="kpi-label">Питомцев в каталоге (уязвимых: ${totals.vulnerable_count || 0})</div>
    </div>
  `;
  const matchedKpi = `
    <div class="kpi-card">
      <div class="kpi-val">${totals.matched_count || 0}</div>
      <div class="kpi-label">Нашли дом / мэтчей (откликов: ${totals.pending_count || 0})</div>
    </div>
  `;

  kpiGrid.innerHTML = isOwner
    ? `
    ${donatedKpi}
    ${petsKpi}
    ${matchedKpi}
    <div class="kpi-card">
      <div class="kpi-val" style="color:var(--coral);">${Number(data.total_spent).toFixed(0)} BYN</div>
      <div class="kpi-label">Потрачено с отчётом (${data.expenses_count} чеков)</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-val">${Number(data.balance).toFixed(0)} BYN</div>
      <div class="kpi-label">Текущий остаток в фонде</div>
    </div>
  `
    : `${donatedKpi}${matchedKpi}`;

  if (myImpactPanel) {
    const impact = state.myImpact;
    myImpactPanel.classList.toggle("hidden", !impact);
    const impactBody = document.getElementById("charity-my-impact-body");
    if (impact && impactBody) {
      const pets = impact.helped_pets || [];
      impactBody.innerHTML = `
        <div class="ledger-item">
          <div class="ledger-head">
            <strong>${Number(impact.total_donated).toFixed(2)} BYN</strong>
            <span class="muted">${impact.donations_count} переводов</span>
          </div>
          <div>${pets.length ? "Помогли питомцам: " + pets.map((p) => `<b>${p.name}</b>`).join(", ") : "Пожертвования в общий фонд приюта"}</div>
          <div class="muted">Откликов в ожидании: ${impact.pending_count || 0} · Мэтчей: ${impact.matched_count || 0}</div>
        </div>
      `;
    }
  }

  if (catsEl) {
    const maxVal = Math.max(
      1,
      ...(data.by_category || []).map((c) => Math.max(c.donated, c.spent))
    );
    catsEl.innerHTML = (data.by_category || []).map((c) => {
      const target = Number(c.target_amount || 0);
      const hasTarget = target > 0;
      const goalPct = hasTarget ? Math.round((c.donated / target) * 100) : 0;
      const donPct = hasTarget
        ? Math.min(100, goalPct)
        : Math.round((c.donated / maxVal) * 100);
      const expPct = Math.round((c.spent / maxVal) * 100);
      const donatedLine = hasTarget
        ? `<span>Собрано: <b>${c.donated.toFixed(0)} BYN</b> из <b>${target.toFixed(0)} BYN</b> (${goalPct}%)</span>`
        : `<span>Собрано: <b>${c.donated.toFixed(0)} BYN</b></span>`;
      const expLine = isOwner
        ? `${donatedLine}<span>Потрачено: <b>${c.spent.toFixed(0)} BYN</b></span>`
        : donatedLine;
      const expBar = isOwner
        ? `<div class="bar-track" style="margin-top:4px;"><div class="bar-fill coral" style="width:${expPct}%"></div></div>`
        : "";
      return `
        <div class="charity-cat-row">
          <div class="score-label">
            <strong>${c.category}</strong>
            <div class="muted" style="display:flex; gap:12px; flex-wrap:wrap;">${expLine}</div>
          </div>
          <div class="bar-track"><div class="bar-fill teal" style="width:${donPct}%"></div></div>
          ${expBar}
        </div>
      `;
    }).join("");
  }

  if (donList) {
    const dons = data.recent_donations || [];
    donList.innerHTML = dons.length
      ? dons.map((d) => `
          <div class="ledger-item">
            <div class="ledger-head">
              <strong>+${Number(d.amount).toFixed(2)} ${d.currency} · ${d.category}</strong>
              <span class="muted">${d.created_at}</span>
            </div>
            <div>От: <b>${d.donor_name}</b> → ${d.pet_name}</div>
            ${d.comment ? `<div class="muted">${d.comment}</div>` : ""}
          </div>
        `).join("")
      : `<div class="muted">Пожертвований пока нет.</div>`;
  }

  if (expList && isOwner) {
    const exps = data.recent_expenses || [];
    expList.innerHTML = exps.length
      ? exps.map((x) => `
          <div class="ledger-item expense">
            <div class="ledger-head">
              <strong>−${Number(x.amount).toFixed(2)} ${x.currency} · ${x.category}</strong>
              <span class="muted">${x.spent_at}</span>
            </div>
            <div><b>${x.title}</b> (${x.pet_name})</div>
            ${x.receipt_note ? `<div class="muted">Документ: ${x.receipt_note}</div>` : ""}
          </div>
        `).join("")
      : `<div class="muted">Расходов пока нет.</div>`;
  }

  if (isOwner) renderCharityCharts(data);
}

function renderCharityCharts(data) {
  const timelineEl = document.getElementById("charity-timeline-chart");
  const donutEl = document.getElementById("charity-donut-chart");

  if (timelineEl) {
    const pts = data.timeline || [];
    if (!pts.length) {
      timelineEl.innerHTML = `<div class="muted">Недостаточно данных</div>`;
    } else {
      const maxVal = Math.max(10, ...pts.map((p) => Math.max(p.donated, p.spent)));
      const w = 420;
      const h = 190;
      const padL = 34;
      const padB = 28;
      const plotH = h - padB - 16;
      const groupW = (w - padL - 12) / pts.length;
      const barW = Math.min(24, Math.max(10, groupW * 0.34));

      const bars = pts.map((p, idx) => {
        const cx = padL + idx * groupW + groupW / 2;
        const dh = Math.round((p.donated / maxVal) * plotH);
        const sh = Math.round((p.spent / maxVal) * plotH);
        const label = p.date.slice(5);
        return `
          <rect x="${(cx - barW - 2).toFixed(1)}" y="${(16 + plotH - dh).toFixed(1)}" width="${barW.toFixed(1)}" height="${dh}" rx="4" fill="#1d8a7e" />
          <rect x="${(cx + 2).toFixed(1)}" y="${(16 + plotH - sh).toFixed(1)}" width="${barW.toFixed(1)}" height="${sh}" rx="4" fill="#e06d53" />
          <text x="${cx.toFixed(1)}" y="${h - 8}" text-anchor="middle" font-size="10" fill="#64748b">${label}</text>
        `;
      }).join("");

      timelineEl.innerHTML = `
        <svg viewBox="0 0 ${w} ${h}" style="width:100%; height:auto;">
          <line x1="${padL}" y1="${16 + plotH}" x2="${w - 8}" y2="${16 + plotH}" stroke="#cbd5e1" />
          ${bars}
        </svg>
        <div class="muted" style="font-size:12px; display:flex; gap:14px; justify-content:center;">
          <span><b style="color:#1d8a7e;">■</b> Собрано</span>
          ${data.scope === "owner" ? `<span><b style="color:#e06d53;">■</b> Потрачено</span>` : ""}
        </div>
      `;
    }
  }

  if (donutEl) {
    const cats = (data.by_category || []).filter((c) => c.spent > 0 || c.donated > 0);
    const total = cats.reduce((acc, c) => acc + c.spent, 0);
    const colors = ["#1d8a7e", "#e06d53", "#d97706", "#3b82f6", "#8b5cf6"];
    if (!total) {
      donutEl.innerHTML = `<div class="muted">Расходов пока нет</div>`;
    } else {
      const r = 64;
      const circ = 2 * Math.PI * r;
      let offset = 0;
      const segs = cats.map((c, idx) => {
        const frac = c.spent / total;
        const len = frac * circ;
        const seg = `<circle cx="90" cy="90" r="${r}" fill="none" stroke="${colors[idx % colors.length]}" stroke-width="24" stroke-dasharray="${len.toFixed(2)} ${(circ - len).toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}" transform="rotate(-90 90 90)" />`;
        offset += len;
        return seg;
      }).join("");

      const legend = cats.map((c, idx) => {
        const pct = Math.round((c.spent / total) * 100);
        return `<div style="display:flex; align-items:center; justify-content:space-between; gap:8px; font-size:13px;">
          <span><b style="color:${colors[idx % colors.length]};">●</b> ${c.category}</span>
          <strong>${c.spent.toFixed(0)} BYN (${pct}%)</strong>
        </div>`;
      }).join("");

      donutEl.innerHTML = `
        <div class="donut-wrap">
          <svg viewBox="0 0 180 180" width="150" height="150">
            ${segs}
            <text x="90" y="88" text-anchor="middle" font-size="16" font-weight="800" fill="#0f172a">${total.toFixed(0)}</text>
            <text x="90" y="105" text-anchor="middle" font-size="11" fill="#64748b">BYN</text>
          </svg>
          <div style="flex:1; display:flex; flex-direction:column; gap:6px;">${legend}</div>
        </div>
      `;
    }
  }
}

// ---------------- Pet Detail Modal (Карточка питомца + Галерея + Забрать в семью) ----------------
let activeDetailPet = null;

async function openPetDetailModal(petId, fallbackPet) {
  const modal = document.getElementById("pet-detail-modal");
  if (!modal) return;
  try {
    const res = await accountFetch(`/api/pets/${encodeURIComponent(petId)}`);
    if (!res.ok && !(res.status === 404 && fallbackPet)) {
      showToast("Питомец не найден");
      return;
    }
    const data = res.ok ? await res.json() : { pet: fallbackPet };
    const pet = data.pet;
    activeDetailPet = pet;

    const gallery = (pet.gallery_urls && pet.gallery_urls.length)
      ? pet.gallery_urls
      : (pet.image_url ? [pet.image_url] : []);

    const mainPhotoEl = document.getElementById("pd-main-photo");
    const thumbsEl = document.getElementById("pd-thumbs");

    const setMainPhoto = (url) => {
      mainPhotoEl.innerHTML = url
        ? `<img src="${url}" alt="${pet.name}" />`
        : buildPetSvgPortrait(pet);
    };
    setMainPhoto(gallery[0] || null);

    if (gallery.length > 1) {
      thumbsEl.innerHTML = gallery.map((url, idx) => `
        <button type="button" class="pd-thumb-btn ${idx === 0 ? "active" : ""}" data-url="${url}">
          <img src="${url}" alt="Фото ${idx + 1}" />
        </button>
      `).join("");
      thumbsEl.querySelectorAll(".pd-thumb-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          thumbsEl.querySelectorAll(".pd-thumb-btn").forEach((b) => b.classList.remove("active"));
          btn.classList.add("active");
          setMainPhoto(btn.dataset.url);
        });
      });
    } else {
      thumbsEl.innerHTML = "";
    }

    document.getElementById("pd-title").textContent = `${pet.name}, ${formatAge(pet.age_months)}`;
    document.getElementById("pd-city").textContent = pet.city;
    document.getElementById("pd-shelter").textContent = `🏠 ${pet.shelter_name} · Контакт: ${pet.curator_contact}`;
    document.getElementById("pd-desc").textContent = pet.description;

    const tags = [
      pet.species === "dog" ? "Собака" : "Кошка",
      pet.breed,
      sizeLabel(pet.size),
      pet.vaccinated ? "Привит" : "Не привит",
      pet.sterilized ? "Стерилизован" : "Не стерилизован",
      pet.apartment_ok ? "Для квартиры" : "Частный дом",
      pet.kids_ok ? "Ладит с детьми" : "Без маленьких детей",
      pet.other_pets_ok ? "Ладит с животными" : "Единственный питомец",
    ];
    if (pet.special_needs_note) tags.push(`Особенность: ${pet.special_needs_note}`);
    document.getElementById("pd-tags").innerHTML = tags.map((t) => `<span class="reason-chip">${t}</span>`).join("");

    const raised = Number(data.donations_raised || 0);
    const goal = Number(data.donation_goal || 100);
    document.getElementById("pd-raised").textContent = `${raised.toFixed(0)} / ${goal.toFixed(0)} BYN`;
    document.getElementById("pd-progress-bar").style.width = `${Math.min(100, Math.round((raised / goal) * 100))}%`;

    const adoptBtn = document.getElementById("pd-adopt-btn");
    adoptBtn.disabled = false;
    adoptBtn.textContent = "🏠 Забрать в семью";

    modal.classList.remove("hidden");
  } catch (_err) {
    showToast("Ошибка загрузки карточки питомца");
  }
}

function closePetDetailModal() {
  document.getElementById("pet-detail-modal")?.classList.add("hidden");
}

document.getElementById("close-pet-detail-btn")?.addEventListener("click", closePetDetailModal);
document.getElementById("pet-detail-modal")?.addEventListener("click", (e) => {
  if (e.target.id === "pet-detail-modal") closePetDetailModal();
});

document.getElementById("pd-adopt-btn")?.addEventListener("click", async () => {
  if (!activeDetailPet) return;
  const adoptBtn = document.getElementById("pd-adopt-btn");
  try {
    const res = await accountFetch("/api/swipe", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: currentUserId(), pet_id: activeDetailPet.id, action: "like", mode: state.mode }),
    });
    const data = await res.json();
    adoptBtn.textContent = "✓ Интерес отмечен! Заявка в приюте";
    adoptBtn.disabled = true;
    showToast(data.match_message || `Интерес к ${activeDetailPet.name} отправлен в приют!`);
    await loadOwnerApplications();
  } catch (_err) {
    showToast("Не удалось отправить заявку");
  }
});

document.getElementById("pd-donate-btn")?.addEventListener("click", () => {
  if (!activeDetailPet) return;
  closePetDetailModal();
  openDonateModal(activeDetailPet.id, activeDetailPet.name);
});

// ---------------- Auth Modal (3 тестовых роли + Регистрация/Вход) ----------------
function updateAuthUI() {
  const btn = document.getElementById("open-auth-btn");
  const logoutBtn = document.getElementById("auth-logout-btn");
  if (!btn) return;
  const isStaff = state.authUser && (state.authUser.role === "shelter" || state.authUser.role === "admin");
  document.querySelector(".admin-strip")?.classList.toggle("hidden", !isStaff);
  if (state.authUser) {
    const roleIcon = state.authUser.role === "admin" ? "🛡️" : (state.authUser.role === "shelter" ? "🏠" : "👤");
    btn.textContent = `${roleIcon} ${state.authUser.name.split(" ")[0]}`;
    logoutBtn?.classList.remove("hidden");
  } else {
    btn.textContent = "👤 Войти";
    logoutBtn?.classList.add("hidden");
  }
}

function openAuthModal() {
  document.getElementById("auth-modal")?.classList.remove("hidden");
}

function closeAuthModal() {
  document.getElementById("auth-modal")?.classList.add("hidden");
}

document.getElementById("open-auth-btn")?.addEventListener("click", openAuthModal);
document.getElementById("close-auth-btn")?.addEventListener("click", closeAuthModal);
document.getElementById("auth-modal")?.addEventListener("click", (e) => {
  if (e.target.id === "auth-modal") closeAuthModal();
});

document.getElementById("auth-tab-login")?.addEventListener("click", () => {
  document.getElementById("auth-tab-login").classList.add("active");
  document.getElementById("auth-tab-register").classList.remove("active");
  document.getElementById("auth-login-form").classList.remove("hidden");
  document.getElementById("auth-register-form").classList.add("hidden");
});

document.getElementById("auth-tab-register")?.addEventListener("click", () => {
  document.getElementById("auth-tab-register").classList.add("active");
  document.getElementById("auth-tab-login").classList.remove("active");
  document.getElementById("auth-register-form").classList.remove("hidden");
  document.getElementById("auth-login-form").classList.add("hidden");
});

async function signIn(data) {
  USER_ID = data.user.id;
  state.authUser = data.user;
  state.authToken = data.token;
  if (!mini) localStorage.setItem("daylapu_auth", JSON.stringify(data));
  updateAuthUI();
  closeAuthModal();
  await Promise.all([
    loadProfile(),
    loadRecommendations(),
    loadOwnerApplications(),
  ]);
}

async function performLogin(email, password) {
  const res = await accountFetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.detail || "Ошибка входа");
    return;
  }
  await signIn(data);
  const roleLabel = { shelter: "Приют", admin: "Администратор", user: "Пользователь" }[data.user.role] || data.user.role;
  showToast(`Добро пожаловать, ${data.user.name} (${roleLabel})!`);
  if (data.user.role === "shelter" || data.user.role === "admin") {
    switchTab("owner");
  }
}

document.querySelectorAll("#auth-modal .demo-role-btn").forEach((btn) => {
  btn.addEventListener("click", () => performLogin(btn.dataset.email, btn.dataset.pass));
});

document.getElementById("auth-login-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  await performLogin(
    document.getElementById("login-email").value.trim(),
    document.getElementById("login-pass").value
  );
});

document.getElementById("auth-register-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const res = await accountFetch("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: document.getElementById("reg-name").value.trim(),
      email: document.getElementById("reg-email").value.trim(),
      role: document.getElementById("reg-role").value,
      password: document.getElementById("reg-pass").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.detail || "Ошибка регистрации");
    return;
  }
  await signIn(data);
  showToast(`Аккаунт ${data.user.name} создан и сохранён в БД!`);
});

document.getElementById("auth-logout-btn")?.addEventListener("click", () => {
  state.authUser = null;
  state.authToken = null;
  localStorage.removeItem("daylapu_auth");
  location.reload();
});

// ---------------- Shelter Admin CRUD (Редактирование / Удаление питомцев) ----------------
async function loadAdminPets() {
  const list = document.getElementById("admin-pets-list");
  const badge = document.getElementById("admin-pets-count");
  if (!list) return;
  try {
    const res = await accountFetch("/api/pets");
    const data = await res.json();
    const items = data.items || [];
    if (badge) badge.textContent = `${items.length} питомцев`;
    list.innerHTML = items.map((row) => {
      const p = row.pet;
      return `
        <div class="admin-pet-row">
          <div>
            <strong>${p.name}</strong> (${p.species === "dog" ? "Собака" : "Кошка"}, ${formatAge(p.age_months)}) · ${p.city}
            <div class="muted" style="font-size:12.5px;">🏠 ${p.shelter_name}</div>
          </div>
          <div style="display:flex; gap:6px;">
            <button type="button" class="btn-secondary admin-edit-btn" data-pet-id="${p.id}">✏️ Ред.</button>
            <button type="button" class="btn-danger admin-del-btn" data-pet-id="${p.id}" data-pet-name="${p.name}">🗑 Удалить</button>
          </div>
        </div>
      `;
    }).join("");

    list.querySelectorAll(".admin-edit-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const found = items.find((r) => r.pet.id === btn.dataset.petId);
        if (!found) return;
        const p = found.pet;
        document.getElementById("ep-id").value = p.id;
        document.getElementById("ep-name").value = p.name;
        document.getElementById("ep-age").value = p.age_months;
        document.getElementById("ep-city").value = p.city;
        document.getElementById("ep-health").value = p.health_status;
        document.getElementById("ep-shelter").value = p.shelter_name;
        document.getElementById("ep-desc").value = p.description;
        document.getElementById("edit-pet-modal").classList.remove("hidden");
      });
    });

    list.querySelectorAll(".admin-del-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirm(`Удалить анкету «${btn.dataset.petName}» из базы данных?`)) return;
        const delRes = await accountFetch(`/api/pets/${btn.dataset.petId}`, { method: "DELETE" });
        if (delRes.ok) {
          showToast(`Анкета «${btn.dataset.petName}» удалена из БД`);
          await loadAdminPets();
          await loadCatalog();
          await loadRecommendations();
        }
      });
    });
  } catch (_err) {
    list.innerHTML = `<div class="muted">Не удалось загрузить список питомцев</div>`;
  }
}

function closeEditPetModal() {
  document.getElementById("edit-pet-modal")?.classList.add("hidden");
}

document.getElementById("close-edit-pet-btn")?.addEventListener("click", closeEditPetModal);
document.getElementById("cancel-edit-pet-btn")?.addEventListener("click", closeEditPetModal);
document.getElementById("edit-pet-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const petId = document.getElementById("ep-id").value;
  const res = await accountFetch(`/api/pets/${petId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: document.getElementById("ep-name").value.trim(),
      age_months: parseInt(document.getElementById("ep-age").value, 10),
      city: document.getElementById("ep-city").value.trim(),
      health_status: document.getElementById("ep-health").value,
      shelter_name: document.getElementById("ep-shelter").value.trim(),
      description: document.getElementById("ep-desc").value.trim(),
    }),
  });
  if (res.ok) {
    closeEditPetModal();
    showToast("Изменения сохранены в БД!");
    await loadAdminPets();
    await loadCatalog();
    await loadRecommendations();
  } else {
    showToast("Не удалось сохранить изменения");
  }
});

document.getElementById("add-category-btn")?.addEventListener("click", async () => {
  const input = document.getElementById("new-category-name");
  const targetInput = document.getElementById("new-category-target");
  const name = (input?.value || "").trim();
  const targetAmount = parseFloat(targetInput?.value);
  if (name.length < 2) {
    showToast("Введите название статьи (минимум 2 символа)");
    return;
  }
  if (!Number.isFinite(targetAmount) || targetAmount <= 0) {
    showToast("Укажите цель сбора — сумму больше 0 BYN");
    return;
  }
  try {
    const res = await accountFetch("/api/charity/categories", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, target_amount: targetAmount }),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.detail || "Ошибка при добавлении статьи");
      return;
    }
    state.charityCategories = data.items || state.charityCategories;
    fillCategorySelect("exp-category", data.category);
    fillCategorySelect("don-category");
    if (input) input.value = "";
    if (targetInput) targetInput.value = "";
    showToast(`Статья «${data.category}» добавлена! Цель: ${Number(data.target_amount).toFixed(0)} BYN`);
    if (document.getElementById("tab-charity").classList.contains("active")) {
      loadCharitySummary();
    }
  } catch (_err) {
    showToast("Не удалось добавить статью");
  }
});

document.getElementById("expense-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const category = document.getElementById("exp-category").value;
  const amount = parseFloat(document.getElementById("exp-amount").value);
  const title = document.getElementById("exp-title").value.trim();
  const receiptNote = document.getElementById("exp-receipt").value.trim();

  try {
    const res = await accountFetch("/api/charity/expenses", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        category,
        amount,
        title,
        receipt_note: receiptNote,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.detail || "Ошибка при добавлении расхода");
      return;
    }
    document.getElementById("exp-title").value = "";
    document.getElementById("exp-receipt").value = "";
    showToast("Расход добавлен в прозрачный отчёт!");
    loadCharitySummary();
  } catch (_err) {
    showToast("Не удалось сохранить расход");
  }
});

// Fullscreen swiper controls
document.getElementById("fs-close-swiper-btn")?.addEventListener("click", () => switchTab(mini ? "mini-home" : "catalog"));
document.getElementById("catalog-open-swiper-btn")?.addEventListener("click", () => switchTab("feed"));
document.getElementById("fs-toggle-inspector-btn")?.addEventListener("click", () => {
  const drawer = document.getElementById("fs-inspector-drawer");
  if (drawer?.classList.contains("open")) closeInspectorDrawer();
  else openInspectorDrawer();
});
document.getElementById("fs-close-inspector-btn")?.addEventListener("click", closeInspectorDrawer);
document.getElementById("fs-inspector-backdrop")?.addEventListener("click", closeInspectorDrawer);

function applyMiniTheme(theme) {
  document.body.dataset.miniTheme = theme;
  document.documentElement.dataset.miniTheme = theme;
  document.querySelectorAll("button[data-mini-theme]").forEach(button => {
    const next = theme === "dark" ? "Светлая тема" : "Тёмная тема";
    button.textContent = theme === "dark" ? "☀" : "☾";
    button.setAttribute("aria-label", next);
    button.title = next;
  });
  const color = theme === "dark" ? "#14191b" : "#f4f6f2";
  window.Telegram?.WebApp?.setHeaderColor?.(color);
  window.Telegram?.WebApp?.setBackgroundColor?.(color);
}

async function enterMiniApp() {
  const dialog = document.getElementById("mini-auth");
  const roles = document.getElementById("mini-roles");
  const info = document.getElementById("mini-info");
  const initData = new URLSearchParams(location.hash.slice(1)).get("tgWebAppData");
  dialog.oncancel = event => event.preventDefault();
  document.body.classList.add("mini-app");
  const themeKey = "daylapu_mini_theme_v2";
  const defaultTheme = "dark";
  applyMiniTheme(localStorage.getItem(themeKey) || defaultTheme);
  dialog.showModal();
  document.querySelectorAll("button[data-mini-theme]").forEach(button => {
    button.hidden = false;
    button.onclick = () => {
      const theme = document.body.dataset.miniTheme === "dark" ? "light" : "dark";
      localStorage.setItem(themeKey, theme);
      applyMiniTheme(theme);
    };
  });
  document.querySelectorAll("[data-mini-open]").forEach(button => {
    button.onclick = () => switchTab(button.dataset.miniOpen);
  });
  document.getElementById("mini-change-role").onclick = () => {
    info.textContent = "Выбери режим входа.";
    dialog.showModal();
  };
  document.getElementById("open-auth-btn").hidden = true;
  document.getElementById("catalog-open-swiper-btn").textContent = "Начать поиск  →";

  if (!initData) {
    roles.classList.add("hidden");
    info.textContent = "Открой приложение кнопкой в чате Telegram.";
    return;
  }
  const sdk = document.createElement("script");
  sdk.src = "https://telegram.org/js/telegram-web-app.js";
  sdk.onload = () => {
    window.Telegram?.WebApp?.ready();
    window.Telegram?.WebApp?.expand();
    applyMiniTheme(localStorage.getItem(themeKey) || defaultTheme);
  };
  document.head.append(sdk);
  roles.onclick = async event => {
    const button = event.target.closest("button[data-role]");
    if (!button || button.disabled) return;
    const buttons = roles.querySelectorAll("button");
    buttons.forEach(el => { el.disabled = true; });
    info.textContent = "Открываем профиль…";
    try {
      const response = await fetch("/api/auth/telegram", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ init_data: initData, role: button.dataset.role }),
      });
      const account = await response.json();
      if (!response.ok) throw new Error(account.detail || "Не удалось войти.");
      await signIn(account);
      const role = account.user.role;
      document.querySelector(".mini-top").hidden = false;
      document.querySelector(".mini-nav").hidden = false;
      document.getElementById("mini-owner").hidden = role === "user";
      document.getElementById("mini-list-pet").hidden = role === "user";
      const miniProfTab = document.getElementById("mini-profile-tab");
      if (miniProfTab) {
        if (role === "shelter" || role === "admin") {
          miniProfTab.dataset.tab = "shelter";
          miniProfTab.innerHTML = '<span aria-hidden="true">＋</span>Питомец';
        } else {
          miniProfTab.dataset.tab = "profile";
          miniProfTab.innerHTML = '<span aria-hidden="true">♙</span>Анкета';
        }
      }
      document.getElementById("mini-role-name").textContent =
        { user: "Пользователь", admin: "Демо · Админ", shelter: "Демо · Приют" }[role];
      switchTab(role === "user" ? "mini-home" : "owner");
      document.documentElement.classList.add("mini-ready");
      dialog.close();
      buttons.forEach(el => { el.disabled = false; });
    } catch (error) {
      info.textContent = error.message;
      buttons.forEach(el => { el.disabled = false; });
    }
  };
}

(async function init() {
  const hasTelegramInitData = !!new URLSearchParams(location.hash.slice(1)).get("tgWebAppData");
  if (mini || (fromBot && hasTelegramInitData)) {
    try {
      await enterMiniApp();
    } catch (err) {
      document.getElementById("mini-info").textContent = err.message;
    }
    return;
  }
  if (!fromBot) {
    try {
      const saved = JSON.parse(localStorage.getItem("daylapu_auth") || "null");
      if (saved?.token) {
        const response = await fetch("/api/auth/me", { headers: { Authorization: "Bearer " + saved.token } });
        if (response.ok) {
          state.authUser = (await response.json()).user;
          state.authToken = saved.token;
          USER_ID = state.authUser.id;
          updateAuthUI();
        } else if (response.status === 401) {
          localStorage.removeItem("daylapu_auth");
        }
      }
    } catch {}
  }
  updateAuthUI();
  await Promise.all([
    loadCharityCategories(),
    loadModelHealth(),
    loadProfile(),
    loadRecommendations(),
    loadCatalog(),
    loadOwnerApplications(),
  ]);
})();
