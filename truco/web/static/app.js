(() => {
  "use strict";

  const SIGNALING_PAUSE_MS = 4500;
  const BOT_DELAY_MS = 1350;
  const TRICK_PAUSE_MS = 2200;
  const HAND_PAUSE_MS = 2400;

  let currentState = null;
  let selectedCardIndex = null;
  let activeDebugFilter = "ALL";
  let stepTimerId = null;
  let busy = false;
  let matchModalDismissed = false;

  // Referências DOM
  const el = {
    btnNewMatch: document.getElementById("btn-new-match"),
    btnToggleDebug: document.getElementById("btn-toggle-debug"),
    debugConsole: document.getElementById("debug-console"),
    debugFilters: document.getElementById("debug-filters"),
    debugOutput: document.getElementById("debug-output"),
    btnDebugInspect: document.getElementById("btn-debug-inspect"),
    btnDebugReveal: document.getElementById("btn-debug-reveal"),
    btnDebugClear: document.getElementById("btn-debug-clear"),
    debugCmdForm: document.getElementById("debug-cmd-form"),
    debugCmdInput: document.getElementById("debug-cmd-input"),

    roundLabel: document.getElementById("round-label"),
    roundDots: document.getElementById("round-dots"),
    viraSlot: document.getElementById("vira-card-slot"),
    manilhaText: document.getElementById("manilha-text"),

    teamUsName: document.getElementById("team-us-name"),
    teamThemName: document.getElementById("team-them-name"),
    teamUsScore: document.getElementById("team-us-score"),
    teamThemScore: document.getElementById("team-them-score"),
    maxScoreBadge: document.getElementById("max-score-badge"),
    handValueLabel: document.getElementById("hand-value-label"),
    handNumberLabel: document.getElementById("hand-number-label"),

    rankingTotalMatches: document.getElementById("ranking-total-matches"),
    rankingStandings: document.getElementById("ranking-standings"),
    rankingRecent: document.getElementById("ranking-recent"),
    btnResetRanking: document.getElementById("btn-reset-ranking"),

    btnPlay: document.getElementById("btn-play"),
    btnPlayCovered: document.getElementById("btn-play-covered"),
    btnTruco: document.getElementById("btn-truco"),
    btnAccept: document.getElementById("btn-accept"),
    btnFold: document.getElementById("btn-fold"),
    controlsHint: document.getElementById("controls-hint"),
    partnerConsultBox: document.getElementById("partner-consult-box"),
    partnerConsultQuestion: document.getElementById("partner-consult-question"),
    btnConsultTruco: document.getElementById("btn-consult-truco"),
    directivesBar: document.getElementById("directives-bar"),
    partnerReply: document.getElementById("partner-reply"),
    signalsBar: document.getElementById("signals-bar"),
    partnerSignalBubble: document.getElementById("partner-signal-bubble"),
    gameLog: document.getElementById("game-log"),

    matchOverModal: document.getElementById("match-over-modal"),
    modalCard: document.querySelector("#match-over-modal .modal-card"),
    modalTrophy: document.getElementById("modal-trophy"),
    modalWinnerTitle: document.getElementById("modal-winner-title"),
    modalFinalScore: document.getElementById("modal-final-score"),
    modalRankingSummary: document.getElementById("modal-ranking-summary"),
    btnModalNewMatch: document.getElementById("btn-modal-new-match"),
    btnModalClose: document.getElementById("btn-modal-close"),
  };

  const SEATS = ["south", "east", "north", "west"];

  async function apiGet(url) {
    const res = await fetch(url, { cache: "no-store" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Erro na requisição GET.");
    return data;
  }

  async function apiPost(url, payload = {}) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Erro na requisição POST.");
    return data;
  }

  function clearStepTimer() {
    if (stepTimerId !== null) {
      clearTimeout(stepTimerId);
      stepTimerId = null;
    }
  }

  function createCardElement(card, options = {}) {
    const { small = false, horizontal = false, selectable = false, selected = false } = options;
    const div = document.createElement("div");
    div.className = "playing-card";
    if (small) div.classList.add("small");
    if (horizontal) div.classList.add("horizontal");

    if (!card.face_up) {
      div.classList.add("face-down");
      const inner = document.createElement("div");
      inner.className = "card-back-inner";
      inner.textContent = horizontal ? "◆" : "♦";
      div.appendChild(inner);
      if (selectable) div.classList.add("selectable");
      if (selected) div.classList.add("selected");
      return div;
    }

    div.classList.add("face-up");
    if (card.is_red) div.classList.add("red");
    if (card.is_manilha) div.classList.add("manilha");
    if (selectable) div.classList.add("selectable");
    if (selected) div.classList.add("selected");

    const topCorner = document.createElement("div");
    topCorner.className = "card-corner top-left";
    topCorner.innerHTML = `<span class="card-rank">${card.rank}</span><span class="card-suit-mini">${card.suit_symbol}</span>`;

    const bottomCorner = document.createElement("div");
    bottomCorner.className = "card-corner bottom-right";
    bottomCorner.innerHTML = `<span class="card-rank">${card.rank}</span><span class="card-suit-mini">${card.suit_symbol}</span>`;

    const centerSuit = document.createElement("div");
    centerSuit.className = "card-center-suit";
    centerSuit.textContent = card.suit_symbol;

    div.appendChild(topCorner);
    div.appendChild(centerSuit);
    div.appendChild(bottomCorner);

    if (card.is_manilha) {
      const star = document.createElement("span");
      star.className = "card-manilha-star";
      star.textContent = "★";
      div.appendChild(star);
    }

    return div;
  }

  function renderSeats(state) {
    for (const seat of SEATS) {
      const p = state.players[seat];
      const box = document.getElementById(`seat-${seat}`);
      box.className = `seat-badge seat-${seat} ${p.is_human_team ? "team-us" : "team-them"}`;
      if (p.is_active) box.classList.add("active");

      box.innerHTML = `
        <div class="seat-top-row">
          <span class="seat-name">${p.name}</span>
          ${p.is_active ? '<span class="seat-turn">● VEZ</span>' : ""}
        </div>
        <div class="seat-bottom-row">
          <span class="seat-team-tag ${p.is_human_team ? "us" : "them"}">${p.team_name}</span>
          <span class="seat-cards-count">▯ ${p.card_count}</span>
        </div>
      `;
    }
  }

  function renderHands(state) {
    const canHumanPlay = state.valid_actions.can_play;

    for (const seat of SEATS) {
      const p = state.players[seat];
      const container = document.getElementById(`hand-${seat}`);
      container.innerHTML = "";

      const isSide = seat === "west" || seat === "east";
      const isNorth = seat === "north";

      p.hand.forEach((card, idx) => {
        const isHuman = seat === "south";
        const cardEl = createCardElement(card, {
          small: isNorth || (isSide && card.face_up),
          horizontal: isSide && !card.face_up,
          selectable: isHuman && canHumanPlay,
          selected: isHuman && selectedCardIndex === idx,
        });

        if (isHuman && canHumanPlay) {
          cardEl.addEventListener("click", () => handleHumanCardClick(idx, card));
          cardEl.addEventListener("dblclick", () => {
            selectedCardIndex = idx;
            handlePlayCard();
          });
        }

        container.appendChild(cardEl);
      });
    }
  }

  function renderCenter(state) {
    el.roundLabel.textContent = `RODADA ${state.current_round}/${state.total_rounds}`;

    el.roundDots.innerHTML = "";
    state.round_markers.forEach((marker) => {
      const dot = document.createElement("span");
      dot.className = `dot ${marker}`;
      el.roundDots.appendChild(dot);
    });

    for (const seat of SEATS) {
      const slot = document.getElementById(`played-${seat}`);
      slot.innerHTML = "";
      const card = state.played_cards[seat];
      if (card) {
        slot.classList.add("filled");
        slot.appendChild(createCardElement(card, { small: true }));
      } else {
        slot.classList.remove("filled");
      }
    }

    el.viraSlot.innerHTML = "";
    el.viraSlot.appendChild(createCardElement(state.vira, { small: true }));
    el.manilhaText.textContent = `★ MANILHA: ${state.manilha_rank}`;
  }

  function renderScoreAndControls(state) {
    el.teamUsName.textContent = state.teams.us.name.toUpperCase();
    el.teamThemName.textContent = state.teams.them.name.toUpperCase();
    el.teamUsScore.textContent = state.teams.us.score;
    el.teamThemScore.textContent = state.teams.them.score;
    el.maxScoreBadge.textContent = `Limite: ${state.max_score} pts`;
    el.handValueLabel.textContent = `Mão atual: ${state.hand_value_label}`;
    el.handNumberLabel.textContent = `Mão #${state.hand_number}`;

    const actions = state.valid_actions;
    const humanHand = state.players.south.hand;
    if (!actions.can_play || selectedCardIndex === null || selectedCardIndex >= humanHand.length) {
      if (!actions.can_play) selectedCardIndex = null;
      if (selectedCardIndex !== null && selectedCardIndex >= humanHand.length) selectedCardIndex = null;
    }

    const hasSelection = selectedCardIndex !== null;
    el.btnPlay.disabled = !(actions.can_play && hasSelection) || busy;
    el.btnPlayCovered.disabled = !(actions.can_play_covered && hasSelection) || busy;
    el.btnTruco.textContent = actions.truco_label;
    el.btnTruco.disabled = !actions.can_truco || busy;
    el.btnAccept.disabled = !actions.can_accept || busy;
    el.btnFold.disabled = !actions.can_fold || busy;

    if (state.phase === "match_over") {
      const msg = state.match_winner_team === "us" ? "Nós vencemos!" : "Eles venceram!";
      el.controlsHint.textContent = `Fim de jogo: ${msg} Clique em 'Nova Partida'.`;
    } else if (state.phase === "waiting_partner_advice") {
      el.controlsHint.textContent =
        "Marina está esperando sua resposta antes de jogar! Escolha uma opção abaixo.";
    } else if (state.phase === "signaling") {
      el.controlsHint.textContent =
        "Tempo de sinais! Veja os sinais da parceira e passe os seus antes da 1ª carta...";
    } else if (state.phase === "waiting_mao_de_onze" && actions.can_accept) {
      el.controlsHint.textContent =
        "Mão de 11! Veja as cartas da parceira (Norte): Aceitar (vale 3 pts) ou Correr (adversários +1 pt).";
    } else if (state.phase === "waiting_truco_response" && actions.can_accept) {
      const val = state.challenge ? state.challenge.proposed_value : 3;
      el.controlsHint.textContent = `Responder pedido de ${val} pontos: Aceitar, Aumentar ou Correr.`;
    } else if (actions.can_play) {
      if (hasSelection) {
        const card = humanHand[selectedCardIndex];
        const label = card.face_up ? card.short_name : "carta oculta";
        el.controlsHint.textContent = `Selecionada: ${label}. Clique em 'Jogar carta' (ou duplo clique).`;
      } else {
        el.controlsHint.textContent = "Sua vez! Selecione uma carta na sua mão ou peça Truco.";
      }
    } else if (state.active_name) {
      el.controlsHint.textContent = `Aguardando ação de ${state.active_name}...`;
    } else {
      el.controlsHint.textContent = "Resolvendo rodada...";
    }

    el.btnDebugReveal.textContent = state.reveal_all_cards ? "Ocultar Mãos" : "Revelar Mãos";
    el.btnDebugReveal.classList.toggle("active-gold", state.reveal_all_cards);
  }

  function renderPartnerConsultation(state) {
    const waiting = state.phase === "waiting_partner_advice";
    el.partnerConsultBox.classList.toggle("hidden", !waiting);
    if (waiting) {
      const q = state.partner_question || "E aí, o que eu faço agora?";
      el.partnerConsultQuestion.textContent = `💬 Marina: "${q}"`;
      el.btnConsultTruco.disabled = !state.partner_can_truco || busy;
    }
  }

  function renderDirectives(state) {
    const available = state.available_directives || [];
    const activeSet = new Set(state.active_directives || []);
    const disabled = state.phase === "match_over";

    el.directivesBar.innerHTML = "";
    available.forEach((dir) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "directive-btn";
      if (activeSet.has(dir.code)) btn.classList.add("active");
      btn.disabled = disabled;
      btn.title = dir.label;
      btn.textContent = `${dir.icon} ${dir.label}`;
      btn.addEventListener("click", async () => {
        try {
          const st = await apiPost("/api/directive", { directive: dir.code });
          applyState(st, { schedule: false });
        } catch (err) {
          el.controlsHint.textContent = err.message;
        }
      });
      el.directivesBar.appendChild(btn);
    });

    el.partnerReply.textContent = state.last_partner_reply || "";
  }

  function renderSignals(state) {
    // Balão de sinais da parceira (Marina - Norte), suportando múltiplos sinais (ex: Zap + Três)
    const psigs = state.partner_signals || (state.partner_signal ? [state.partner_signal] : []);
    if (psigs.length > 0 && !state.is_mao_de_ferro) {
      el.partnerSignalBubble.classList.remove("hidden");
      const parts = psigs.map(
        (s) => `<span class="sig-icon">${s.icon}</span><span class="sig-gesture">${s.label}</span>`
      );
      el.partnerSignalBubble.innerHTML = parts.join(" &nbsp;+&nbsp; ");
      el.partnerSignalBubble.title = psigs.map((s) => `${s.gesture} (${s.label})`).join(" + ");
    } else {
      el.partnerSignalBubble.classList.add("hidden");
    }

    // Botões de sinal do jogador humano (permite combinar múltiplos sinais, ex: Zap + Três)
    const available = state.available_signals || [];
    const myCodes = new Set((state.my_signals || []).map((s) => s.code));
    const disabled = state.is_mao_de_ferro || state.phase === "match_over";

    el.signalsBar.innerHTML = "";
    available.forEach((sig) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "signal-btn";
      if (myCodes.has(sig.code)) btn.classList.add("sent");
      btn.disabled = disabled;
      btn.title = `${sig.gesture} — ${sig.label}`;
      const shortName = sig.code === "mao_cheia" ? "Mão Cheia" : sig.label.split(" ")[0];
      btn.textContent = `${sig.icon} ${shortName}`;
      btn.addEventListener("click", async () => {
        try {
          const st = await apiPost("/api/signal", { signal: sig.code });
          applyState(st, { schedule: false });
        } catch (err) {
          el.controlsHint.textContent = err.message;
        }
      });
      el.signalsBar.appendChild(btn);
    });
  }

  function renderRanking(state) {
    const ranking = state.ranking;
    if (!ranking) return;

    const total = ranking.matches_played;
    el.rankingTotalMatches.textContent = `${total} ${total === 1 ? "partida" : "partidas"}`;

    el.rankingStandings.innerHTML = "";
    ranking.standings.forEach((row) => {
      const div = document.createElement("div");
      div.className = "ranking-row";
      const medal = row.position === 1 && row.wins > 0 ? "🏆" : `${row.position}º`;
      div.innerHTML = `
        <span class="ranking-pos">${medal}</span>
        <span class="ranking-team ${row.team_id}">${row.name}</span>
        <span class="ranking-wins">${row.wins} ${row.wins === 1 ? "vitória" : "vitórias"}</span>
        <span class="ranking-rate">${row.win_rate.toFixed(0)}%</span>
      `;
      el.rankingStandings.appendChild(div);
    });

    el.rankingRecent.innerHTML = "";
    if (!ranking.recent_matches.length) {
      const empty = document.createElement("div");
      empty.className = "ranking-recent-empty";
      empty.textContent = "Nenhuma partida finalizada ainda.";
      el.rankingRecent.appendChild(empty);
      return;
    }

    ranking.recent_matches.slice(0, 3).forEach((m) => {
      const item = document.createElement("div");
      item.className = "ranking-recent-item";
      item.innerHTML = `
        <span>${m.timestamp} · <strong>${m.winner_name}</strong> venceram</span>
        <span>${m.score_us}×${m.score_them}</span>
      `;
      el.rankingRecent.appendChild(item);
    });
  }

  function renderLogs(state) {
    el.gameLog.innerHTML = "";
    state.logs.forEach((line) => {
      const div = document.createElement("div");
      div.className = "log-line";
      div.innerHTML = `<span class="log-bullet">›</span>`;
      div.appendChild(document.createTextNode(line));
      el.gameLog.appendChild(div);
    });
    el.gameLog.scrollTop = el.gameLog.scrollHeight;
  }

  function renderDebug(state) {
    el.debugOutput.innerHTML = "";
    state.debug_events.forEach((ev) => {
      if (activeDebugFilter !== "ALL" && ev.category !== activeDebugFilter) return;
      const row = document.createElement("div");
      row.className = "debug-row";

      const ts = document.createElement("span");
      ts.className = "dbg-ts";
      ts.textContent = `[${ev.timestamp}] `;

      const cat = document.createElement("span");
      cat.className = `dbg-cat dbg-${ev.category}`;
      cat.textContent = `[${ev.category.padEnd(6, " ")}] `;

      const body = document.createTextNode(ev.message);

      row.appendChild(ts);
      row.appendChild(cat);
      row.appendChild(body);
      el.debugOutput.appendChild(row);
    });
    el.debugOutput.scrollTop = el.debugOutput.scrollHeight;
  }

  function renderMatchOverModal(state) {
    if (state.phase !== "match_over") {
      matchModalDismissed = false;
      el.matchOverModal.classList.add("hidden");
      return;
    }

    if (matchModalDismissed) {
      el.matchOverModal.classList.add("hidden");
      return;
    }

    const weWon = state.match_winner_team === "us";
    el.modalCard.classList.remove("win-us", "win-them");
    el.modalCard.classList.add(weWon ? "win-us" : "win-them");

    el.modalTrophy.textContent = weWon ? "🏆" : "🃏";
    el.modalWinnerTitle.textContent = weWon
      ? "NÓS VENCEMOS A PARTIDA!"
      : "ELES VENCERAM A PARTIDA!";
    el.modalFinalScore.textContent =
      `${state.teams.us.name} ${state.teams.us.score} × ${state.teams.them.score} ${state.teams.them.name}`;

    if (state.ranking) {
      el.modalRankingSummary.textContent =
        `Ranking (${state.ranking.matches_played} partidas): Nós ${state.ranking.wins_us} × ${state.ranking.wins_them} Eles`;
    } else {
      el.modalRankingSummary.textContent = "";
    }

    el.matchOverModal.classList.remove("hidden");
  }

  function applyState(state, { schedule = true } = {}) {
    currentState = state;
    renderSeats(state);
    renderHands(state);
    renderCenter(state);
    renderScoreAndControls(state);
    renderPartnerConsultation(state);
    renderDirectives(state);
    renderSignals(state);
    renderRanking(state);
    renderLogs(state);
    renderDebug(state);
    renderMatchOverModal(state);

    if (schedule) {
      scheduleNextAutoStep(state);
    }
  }

  function scheduleNextAutoStep(state) {
    clearStepTimer();
    if (state.phase === "match_over" || state.phase === "waiting_partner_advice") return;

    let delay = null;
    if (state.phase === "signaling") {
      delay = SIGNALING_PAUSE_MS;
    } else if (state.phase === "trick_over") {
      delay = TRICK_PAUSE_MS;
    } else if (state.phase === "hand_over") {
      delay = HAND_PAUSE_MS;
    } else if (state.active_is_bot) {
      delay = BOT_DELAY_MS;
    }

    if (delay !== null) {
      stepTimerId = setTimeout(async () => {
        stepTimerId = null;
        if (busy) return;
        try {
          busy = true;
          const nextState = await apiPost("/api/step");
          busy = false;
          applyState(nextState);
        } catch (err) {
          busy = false;
          console.error(err);
        }
      }, delay);
    }
  }

  function handleHumanCardClick(idx, card) {
    if (!currentState || !currentState.valid_actions.can_play || busy) return;
    selectedCardIndex = selectedCardIndex === idx ? null : idx;
    renderHands(currentState);
    renderScoreAndControls(currentState);
    if (selectedCardIndex !== null) {
      apiPost("/api/debug/log", {
        category: "UI",
        message: `Jogador humano selecionou índice=${idx} (${card.short_name}).`,
      }).then((st) => renderDebug(st)).catch(() => {});
    }
  }

  async function runAction(url, payload = {}) {
    if (busy) return;
    clearStepTimer();
    try {
      busy = true;
      const nextState = await apiPost(url, payload);
      selectedCardIndex = null;
      busy = false;
      applyState(nextState);
    } catch (err) {
      busy = false;
      el.controlsHint.textContent = err.message;
    }
  }

  function handlePlayCard(covered = false) {
    if (selectedCardIndex === null) return;
    runAction("/api/play", { card_index: selectedCardIndex, covered });
  }

  // Event listeners
  el.btnPlay.addEventListener("click", () => handlePlayCard(false));
  el.btnPlayCovered.addEventListener("click", () => handlePlayCard(true));
  el.partnerConsultBox.addEventListener("click", (e) => {
    const btn = e.target.closest(".consult-btn");
    if (!btn || btn.disabled) return;
    runAction("/api/partner-advice", { choice: btn.dataset.choice });
  });
  el.btnTruco.addEventListener("click", () => runAction("/api/truco"));
  el.btnAccept.addEventListener("click", () => runAction("/api/accept"));
  el.btnFold.addEventListener("click", () => runAction("/api/fold"));
  el.btnNewMatch.addEventListener("click", () => {
    matchModalDismissed = false;
    runAction("/api/new-match");
  });
  el.btnModalNewMatch.addEventListener("click", () => {
    matchModalDismissed = false;
    runAction("/api/new-match");
  });
  el.btnModalClose.addEventListener("click", () => {
    matchModalDismissed = true;
    el.matchOverModal.classList.add("hidden");
  });
  el.btnResetRanking.addEventListener("click", async () => {
    const st = await apiPost("/api/ranking/reset");
    applyState(st, { schedule: false });
  });

  el.btnToggleDebug.addEventListener("click", () => {
    const hidden = el.debugConsole.classList.toggle("hidden");
    el.btnToggleDebug.textContent = hidden ? "Mostrar Debug" : "Ocultar Debug";
  });

  el.debugFilters.addEventListener("click", (e) => {
    const btn = e.target.closest(".filter-btn");
    if (!btn) return;
    activeDebugFilter = btn.dataset.filter;
    el.debugFilters.querySelectorAll(".filter-btn").forEach((b) => {
      b.classList.toggle("active", b === btn);
    });
    if (currentState) renderDebug(currentState);
  });

  el.btnDebugInspect.addEventListener("click", async () => {
    const st = await apiPost("/api/debug/inspect");
    applyState(st, { schedule: false });
  });

  el.btnDebugReveal.addEventListener("click", async () => {
    const st = await apiPost("/api/debug/toggle-reveal");
    applyState(st, { schedule: false });
  });

  el.btnDebugClear.addEventListener("click", async () => {
    const st = await apiPost("/api/debug/clear");
    applyState(st, { schedule: false });
  });

  el.debugCmdForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const raw = el.debugCmdInput.value.trim();
    el.debugCmdInput.value = "";
    if (!raw) return;
    const cmd = raw.toLowerCase();

    await apiPost("/api/debug/log", { category: "CMD", message: `> ${raw}` });

    if (cmd === "help") {
      const st = await apiPost("/api/debug/log", {
        category: "CMD",
        message: "Comandos: state/hands (inspecionar estado), reveal (mostrar/ocultar cartas), new (nova partida), clear (limpar console).",
      });
      applyState(st, { schedule: false });
    } else if (cmd === "state" || cmd === "hands") {
      const st = await apiPost("/api/debug/inspect");
      applyState(st, { schedule: false });
    } else if (cmd === "reveal") {
      const st = await apiPost("/api/debug/toggle-reveal");
      applyState(st, { schedule: false });
    } else if (cmd === "new") {
      await runAction("/api/new-match");
    } else if (cmd === "clear") {
      const st = await apiPost("/api/debug/clear");
      applyState(st, { schedule: false });
    } else {
      const st = await apiPost("/api/debug/log", {
        category: "CMD",
        message: `Comando desconhecido: '${raw}'. Digite 'help'.`,
      });
      applyState(st, { schedule: false });
    }
  });

  // Boot inicial
  async function init() {
    try {
      const state = await apiGet("/api/state");
      applyState(state);
    } catch (err) {
      el.controlsHint.textContent = `Falha ao conectar ao backend Python: ${err.message}`;
    }
  }

  init();
})();
