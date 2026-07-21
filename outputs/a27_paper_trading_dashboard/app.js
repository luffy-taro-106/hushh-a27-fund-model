const qs = (selector) => document.querySelector(selector);
const qsa = (selector) => [...document.querySelectorAll(selector)];

const state = {
  data: null,
  drawerTab: "ledger",
  search: "",
};

const inr = (value, digits = 0) =>
  `₹${Number(value || 0).toLocaleString("en-IN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })}`;

const compactInr = (value) => {
  const number = Number(value || 0);
  const absolute = Math.abs(number);
  if (absolute >= 10_000_000) return `₹${(number / 10_000_000).toFixed(2)} Cr`;
  if (absolute >= 100_000) return `₹${(number / 100_000).toFixed(2)} L`;
  if (absolute >= 1_000) return `₹${(number / 1_000).toFixed(1)} K`;
  return inr(number);
};

const signedInr = (value) => {
  const number = Number(value || 0);
  return `${number > 0 ? "+" : number < 0 ? "−" : ""}${inr(Math.abs(number))}`;
};

const price = (value) =>
  Number(value || 0).toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

const pct = (value, digits = 2) => `${(Number(value || 0) * 100).toFixed(digits)}%`;

const signedPct = (value) => {
  const number = Number(value || 0);
  return `${number > 0 ? "+" : ""}${pct(number)}`;
};

const escapeHtml = (value) =>
  String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");

const setText = (selector, value) => {
  const element = qs(selector);
  if (element) element.textContent = value;
};

const parseDate = (date) => new Date(`${date}T12:00:00Z`);

const shortDate = (date) =>
  date
    ? new Intl.DateTimeFormat("en-IN", {
        day: "2-digit",
        month: "short",
        timeZone: "UTC",
      }).format(parseDate(date))
    : "—";

const longDate = (date) =>
  date
    ? new Intl.DateTimeFormat("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        timeZone: "UTC",
      }).format(parseDate(date))
    : "—";

const dateTime = (value) => {
  if (!value) return "—";
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
    timeZone: "Asia/Kolkata",
  }).format(new Date(value));
};

const classForNumber = (value) => {
  const number = Number(value || 0);
  if (number > 0) return "positive";
  if (number < 0) return "negative";
  return "neutral";
};

const statusClass = (status) => {
  const normalized = String(status || "").toUpperCase();
  if (["EXECUTED", "PLEDGED", "PASS", "READY", "READY_NOW"].includes(normalized)) return "is-ready";
  if (["FAIL", "HALT", "ABOVE_NOCHASE", "FILTER_BLOCKED", "SKIP_SIGNAL"].includes(normalized)) return "is-halt";
  return "is-wait";
};

const friendlyStatus = (status) =>
  ({
    PARTIAL: "1/2 FILLED",
    SEQUENCE_WAIT: "WAIT PREVIOUS",
    WAIT_NEXT_VWAP_SESSION: "WAIT NEXT SESSION",
    WAIT_PREVIOUS_TRANCHE: "WAIT PREVIOUS TRANCHE",
    WAIT_FOR_LIMIT: "WAIT FOR LIMIT",
  }[String(status || "").toUpperCase()] ||
    String(status || "—")
      .replaceAll("_", " ")
      .replace("NO OPEN POSITION", "NO POSITION"));

function showToast(message) {
  const toast = qs("#toast");
  toast.textContent = message;
  toast.classList.add("is-visible");
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => toast.classList.remove("is-visible"), 2200);
}

function displayTicker(row) {
  if (row.modelTicker && row.modelTicker !== row.ticker) {
    return `${row.modelTicker} → ${row.ticker}`;
  }
  return row.ticker || "—";
}

function executionSlice(row) {
  if (!row.executionSession) return row.tranche || "—";
  return `${row.tranche} · session ${row.executionSession}/${row.executionSessionsRequired || 2}`;
}

function holdingTrancheSummary(holding) {
  if (!holding.trancheProgress) return holding.filledTranches.join(", ") || "None";
  const started = Object.entries(holding.trancheProgress)
    .filter(([, sessions]) => sessions > 0)
    .map(([tranche, sessions]) => `${tranche} ${sessions}/2`);
  return started.join(", ") || "None";
}

function renderHeader(data) {
  const { summary, optionOverlay } = data;
  const signal = optionOverlay.entrySignal || {};
  const navReturn = summary.paperPnl / data.model.initialNav;

  setText("#asof-header", `As of ${longDate(data.asOfDate)} · EOD`);
  setText("#header-nifty", price(signal.niftyClose));
  setText("#header-nifty-change", `${shortDate(data.asOfDate)} close`);
  qs("#header-nifty-change").className = "neutral";
  setText("#header-nav", inr(summary.nav));
  setText("#header-nav-change", `${signedInr(summary.paperPnl)} · ${signedPct(navReturn)}`);
  qs("#header-nav-change").className = classForNumber(summary.paperPnl);
  setText("#generated-time", dateTime(data.generatedAt));
  setText("#portfolio-start", longDate(data.startDate));
}

function renderSummary(data) {
  const { summary, treasury, optionOverlay } = data;
  const construction = data.model.construction;
  const navReturn = summary.paperPnl / data.model.initialNav;
  const items = [
    {
      label: "A27 model NAV",
      value: inr(summary.nav),
      detail: `Inception ${compactInr(data.model.initialNav)}`,
      className: "",
    },
    {
      label: "Paper P&L",
      value: signedInr(summary.paperPnl),
      detail: `${signedPct(navReturn)} since 29 Jun`,
      className: classForNumber(summary.paperPnl),
    },
    {
      label: "Equity market value",
      value: inr(summary.equityMarketValue),
      detail: `Cost ${inr(summary.equityCost)}`,
      className: "",
    },
    {
      label: "Cash",
      value: inr(summary.cash),
      detail: "Uninvested account balance",
      className: "",
    },
    {
      label: "Usable collateral",
      value: inr(summary.usableTreasuryCollateral),
      detail: `${pct(treasury.haircut, 0)} T-bill haircut`,
      className: "",
    },
    {
      label: "Treasury",
      value: friendlyStatus(treasury.status),
      detail: `${inr(treasury.bidFaceValue)} face value`,
      className: "positive",
    },
    {
      label: "Options position",
      value: "None",
      detail: `${optionOverlay.spreads} spreads indicative only`,
      className: "",
    },
    {
      label: "Build phase",
      value: `${construction.activePhase} · sessions ${construction.trancheWindows[construction.activePhase]?.startSession || 91}-${construction.phaseEndSession}`,
      detail: `Session ${construction.currentSession} complete · ${construction.sessionsRemainingInPhase} remaining`,
      className: "",
    },
  ];

  qs("#summary-strip").innerHTML = items
    .map(
      (item) => `
        <div class="summary-item">
          <span>${escapeHtml(item.label)}</span>
          <strong class="${item.className}">${escapeHtml(item.value)}</strong>
          <small>${escapeHtml(item.detail)}</small>
        </div>
      `
    )
    .join("");
}

function renderNavChart(data) {
  const rows = data.dailyNav || [];
  if (!rows.length) {
    qs("#nav-chart").innerHTML = '<div class="empty-row">No daily NAV observations.</div>';
    return;
  }

  const width = 720;
  const height = 230;
  const left = 48;
  const right = 18;
  const top = 15;
  const bottom = 30;
  const initial = Number(data.model.initialNav);
  const values = rows.map((row) => Number(row.nav));
  const rawMin = Math.min(initial, ...values);
  const rawMax = Math.max(initial, ...values);
  const padding = Math.max((rawMax - rawMin) * 0.22, initial * 0.0012);
  const min = rawMin - padding;
  const max = rawMax + padding;
  const chartWidth = width - left - right;
  const chartHeight = height - top - bottom;
  const x = (index) => left + (rows.length === 1 ? 0 : (index / (rows.length - 1)) * chartWidth);
  const y = (value) => top + ((max - value) / Math.max(max - min, 1)) * chartHeight;
  const line = rows
    .map((row, index) => `${index ? "L" : "M"} ${x(index).toFixed(2)} ${y(row.nav).toFixed(2)}`)
    .join(" ");
  const area = `${line} L ${x(rows.length - 1).toFixed(2)} ${(height - bottom).toFixed(2)} L ${left} ${height - bottom} Z`;
  const ticks = Array.from({ length: 4 }, (_, index) => max - (index / 3) * (max - min));
  const xIndexes = [...new Set([0, Math.floor((rows.length - 1) / 2), rows.length - 1])];
  const last = rows.at(-1);

  qs("#nav-chart").innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Daily model NAV from ${escapeHtml(data.startDate)} to ${escapeHtml(data.asOfDate)}">
      ${ticks
        .map(
          (tick) => `
            <line class="chart-grid" x1="${left}" y1="${y(tick)}" x2="${width - right}" y2="${y(tick)}"></line>
            <text class="chart-label" x="${left - 7}" y="${y(tick) + 3}" text-anchor="end">${escapeHtml(compactInr(tick))}</text>
          `
        )
        .join("")}
      <line class="chart-baseline" x1="${left}" y1="${y(initial)}" x2="${width - right}" y2="${y(initial)}"></line>
      <text class="chart-label" x="${width - right}" y="${y(initial) - 6}" text-anchor="end">Inception ${escapeHtml(inr(initial))}</text>
      <path class="chart-fill" d="${area}"></path>
      <path class="chart-line" d="${line}"></path>
      ${rows
        .map(
          (row, index) => `
            <circle class="chart-point" cx="${x(index)}" cy="${y(row.nav)}" r="${index === rows.length - 1 ? 3.8 : 2.4}">
              <title>${escapeHtml(longDate(row.date))}: ${escapeHtml(inr(row.nav))}</title>
            </circle>
          `
        )
        .join("")}
      ${xIndexes
        .map(
          (index) => `<text class="chart-label" x="${x(index)}" y="${height - 7}" text-anchor="${index === 0 ? "start" : index === rows.length - 1 ? "end" : "middle"}">${escapeHtml(shortDate(rows[index].date))}</text>`
        )
        .join("")}
      <text class="chart-annotation" x="${x(rows.length - 1) - 7}" y="${Math.max(top + 10, y(last.nav) - 10)}" text-anchor="end">${escapeHtml(inr(last.nav))}</text>
    </svg>
  `;

  setText("#nav-meta", `${rows.length} market closes · inception ${longDate(data.startDate)}`);
  setText("#nav-pnl", `${signedInr(data.summary.paperPnl)} · ${signedPct(data.summary.paperPnl / initial)}`);
  qs("#nav-pnl").className = classForNumber(data.summary.paperPnl);
}

function timelineEvents(data) {
  const equityGroups = new Map();
  data.tradeLedger
    .filter((row) => row.assetClass === "Equity" && row.type === "BUY")
    .forEach((row) => {
      const current = equityGroups.get(row.date) || { count: 0, value: 0 };
      current.count += 1;
      current.value += Number(row.value || 0);
      equityGroups.set(row.date, current);
    });

  const events = [...equityGroups.entries()].map(([date, group]) => ({
    date,
    type: "equity",
    title: `${group.count} VWAP execution slice${group.count === 1 ? "" : "s"} filled`,
    detail: `${inr(group.value)} gross deployed · one slice per ticker/session`,
  }));

  const treasuryBuys = data.tradeLedger.filter(
    (row) => row.assetClass === "Treasury" && row.type === "BUY"
  );
  if (treasuryBuys.length) {
    events.push({
      date: treasuryBuys[0].date,
      type: "treasury",
      title: "182D and 364D T-bills bought",
      detail: `${inr(treasuryBuys.reduce((sum, row) => sum + row.value, 0))} paid · T+1 settled ${longDate(data.treasury.settlementDate)}`,
    });
  }

  const pledgeFee = data.tradeLedger.find((row) => row.type === "PLEDGE_FEE");
  if (pledgeFee) {
    events.push({
      date: pledgeFee.date,
      type: "fee",
      title: "Paper pledge booked",
      detail: `${inr(Math.abs(pledgeFee.cashFlow), 2)} fee · ${inr(data.treasury.usableCollateral)} usable collateral`,
    });
  }

  return events.sort((a, b) => a.date.localeCompare(b.date));
}

function renderTimeline(data) {
  qs("#execution-timeline").innerHTML = timelineEvents(data)
    .map(
      (event) => `
        <div class="timeline-event ${event.type === "treasury" ? "is-treasury" : event.type === "fee" ? "is-fee" : ""}">
          <time datetime="${escapeHtml(event.date)}">${escapeHtml(longDate(event.date))}</time>
          <strong>${escapeHtml(event.title)}</strong>
          <span>${escapeHtml(event.detail)}</span>
        </div>
      `
    )
    .join("");
}

function renderTreasury(data) {
  const rows = data.treasury.positions || [];
  qs("#treasury-table").innerHTML = `
    <div class="treasury-row is-head">
      <div>Instrument</div><div>Face / cost</div><div>Collateral</div>
    </div>
    ${rows
      .map(
        (row) => `
          <div class="treasury-row">
            <div>
              <strong>${escapeHtml(row.tenorDays)}-day T-bill</strong>
              <small>Bought ${escapeHtml(longDate(row.tradeDate))} · settled ${escapeHtml(longDate(row.settlementDate))}</small>
              <small>${escapeHtml(row.symbol)} · mat. ${escapeHtml(longDate(row.maturityDate))} · ${escapeHtml(friendlyStatus(row.status))}</small>
            </div>
            <div>
              <span>${escapeHtml(inr(row.faceValue))}</span>
              <small>Cost ${escapeHtml(inr(row.purchaseCost))}</small>
            </div>
            <div>
              <span>${escapeHtml(inr(row.collateralValue))}</span>
              <small>Yield ${escapeHtml(pct(row.weightedAverageYield))}</small>
            </div>
          </div>
        `
      )
      .join("")}
  `;
  setText("#treasury-assumption", data.treasury.paperAssumption);
}

function renderRecentExecutions(data) {
  const equityRows = data.tradeLedger
    .filter((row) => row.assetClass === "Equity" && row.type === "BUY")
    .sort((a, b) => b.date.localeCompare(a.date) || a.ticker.localeCompare(b.ticker))
    .slice(0, 6);

  qs("#recent-executions").innerHTML = equityRows
    .map(
      (row) => `
        <tr>
          <td>${escapeHtml(shortDate(row.date))}</td>
          <td><span class="instrument-cell"><strong>${escapeHtml(displayTicker(row))}</strong><small>${escapeHtml(executionSlice(row))}</small></span></td>
          <td><span class="action-buy">BUY</span></td>
          <td class="numeric">${escapeHtml(row.quantity)}</td>
          <td class="numeric">${escapeHtml(price(row.price))}</td>
          <td class="numeric">${escapeHtml(inr(Math.abs(row.cashFlow)))}</td>
        </tr>
      `
    )
    .join("");
  setText("#executed-count", `${data.summary.executedEquityTrades} fills`);
}

function renderRemainingOrders(data) {
  const statusPriority = { PARTIAL: 0, WAIT: 1, PHASE_WAIT: 2, SEQUENCE_WAIT: 3, HALT: 4, ABOVE_NOCHASE: 5 };
  const orders = data.orders
    .filter((order) => order.status !== "EXECUTED")
    .sort(
      (a, b) =>
        (statusPriority[a.status] ?? 9) - (statusPriority[b.status] ?? 9) ||
        b.targetAmount - a.targetAmount ||
        a.ticker.localeCompare(b.ticker)
    );

  qs("#remaining-orders").innerHTML = orders
    .slice(0, 7)
    .map(
      (order) => `
        <tr>
          <td><span class="instrument-cell"><strong>${escapeHtml(displayTicker(order))}</strong><small>${escapeHtml(order.company)}</small></span></td>
          <td>${escapeHtml(order.tranche)}</td>
          <td class="numeric">${escapeHtml(price(order.trigger))}</td>
          <td class="numeric">${escapeHtml(price(order.currentClose))}</td>
          <td><span class="status-tag ${statusClass(order.status)}">${escapeHtml(friendlyStatus(order.status))}</span></td>
        </tr>
      `
    )
    .join("");
  setText("#remaining-count", `${orders.length} open`);
  const construction = data.model.construction;
  setText(
    "#phase-status",
    `${construction.activePhase} active · portfolio session ${construction.currentSession}/${construction.phaseEndSession} · T2 opens at 31 · T3 at 61`
  );
}

function renderOptions(data) {
  const overlay = data.optionOverlay;
  const signal = overlay.entrySignal;
  const checks = signal.checks || {};
  const gateRows = [
    {
      label: "NIFTY above 100-DMA",
      pass: checks.priceAbove100dma,
      detail: `${price(signal.niftyClose)} ${checks.priceAbove100dma ? ">" : "≤"} ${price(signal.ma100)}`,
    },
    {
      label: "50-DMA above 100-DMA",
      pass: checks.ma50Above100dma,
      detail: `${price(signal.ma50)} ${checks.ma50Above100dma ? ">" : "≤"} ${price(signal.ma100)}`,
    },
    {
      label: "50-DMA 5-day slope ≥ 0.20%",
      pass: checks.ma50SlopePass,
      detail: pct(signal.ma50Slope5d),
    },
    {
      label: "ATR percentile ≤ 60%",
      pass: checks.atrRankPass,
      detail: pct(signal.atrRank252, 1),
    },
    {
      label: "Completed Tuesday signal",
      wait: true,
      detail: "Next: 14 Jul",
    },
  ];

  qs("#option-gates").innerHTML = gateRows
    .map((gate) => {
      const stateClass = gate.wait ? "is-wait" : gate.pass ? "" : "is-fail";
      const icon = gate.wait ? "…" : gate.pass ? "✓" : "×";
      const stateLabel = gate.wait ? "Wait" : gate.pass ? "Pass" : "Fail";
      return `
        <div class="gate-row ${stateClass}">
          <span class="gate-icon">${icon}</span>
          <span>${escapeHtml(gate.label)}</span>
          <small>${escapeHtml(stateLabel)} · ${escapeHtml(gate.detail)}</small>
        </div>
      `;
    })
    .join("");

  qs("#option-candidate").innerHTML = `
    <div class="candidate-head">
      <strong>No trade today</strong>
      <span>${escapeHtml(friendlyStatus(overlay.candidateStatus))}</span>
    </div>
    <div class="candidate-grid">
      <div><span>Candidate</span><strong>${escapeHtml(overlay.shortStrike.toFixed(0))}/${escapeHtml(overlay.longStrike.toFixed(0))} PE</strong></div>
      <div><span>Expiry</span><strong>${escapeHtml(shortDate(overlay.expiryDate))}</strong></div>
      <div><span>Credit</span><strong>${escapeHtml(price(overlay.netCreditPoints))} pts</strong></div>
      <div><span>Size</span><strong>${escapeHtml(overlay.spreads)} paper spreads</strong></div>
    </div>
    <p>${escapeHtml(overlay.note)}</p>
  `;

  setText("#option-position-status", "No position");
  qs("#option-position-status").className = "inline-status is-wait";
}

function renderFooter(data) {
  setText("#source-summary", "Sources: NSE cash/index/F&O · RBI T-bill auction · published broker charges");
  setText("#footer-asof", `Data through ${longDate(data.asOfDate)} close`);
}

function renderOverview(data) {
  renderHeader(data);
  renderSummary(data);
  renderNavChart(data);
  renderTimeline(data);
  renderTreasury(data);
  renderRecentExecutions(data);
  renderRemainingOrders(data);
  renderOptions(data);
  renderFooter(data);
}

function drawerConfig(data, tab) {
  if (tab === "holdings") {
    return {
      title: "Equity holdings",
      headers: ["Instrument", "Tranches", "Qty", "Avg cost", "Close", "Market value", "P&L", "Target filled"],
      numeric: [2, 3, 4, 5, 6, 7],
      rows: data.holdings.map((holding) => [
        `${displayTicker(holding)} · ${holding.company}`,
        holdingTrancheSummary(holding),
        holding.quantity,
        inr(holding.avgCost, 2),
        inr(holding.currentClose, 2),
        inr(holding.marketValue),
        signedInr(holding.unrealizedPnl),
        pct(holding.fillPctOfTarget, 1),
      ]),
    };
  }

  if (tab === "orders") {
    return {
      title: "All tranche orders",
      headers: ["Instrument", "Tranche", "Sessions", "Target amount", "Limit", "Current close", "Execution dates", "Qty", "Status"],
      numeric: [3, 4, 5, 7],
      status: 8,
      rows: data.orders.map((order) => [
        `${displayTicker(order)} · ${order.company}`,
        order.tranche,
        `${order.executionSessionsCompleted}/${order.executionSessionsRequired}`,
        inr(order.targetAmount),
        inr(order.trigger, 2),
        inr(order.currentClose, 2),
        order.fills.length
          ? order.fills.map((fill) => `${shortDate(fill.date)} S${fill.executionSession}`).join(", ")
          : order.status === "PHASE_WAIT"
            ? `Opens session ${order.phaseStartSession}`
          : order.firstEligibleDate
            ? `Eligible ${shortDate(order.firstEligibleDate)}`
            : "After prior tranche",
        order.quantity,
        order.status,
      ]),
    };
  }

  if (tab === "actions") {
    const signalRows = data.optionSignals.map((item) => [
      longDate(item.signalDate),
      "Tuesday option signal",
      "NIFTY weekly spread",
      item.status,
      item.reason,
    ]);
    const actionRows = data.nextActions.map((item) => [
      longDate(item.date),
      item.type === "EQUITY_TRANCHE" ? "Equity tranche" : "Option candidate",
      item.ticker ? `${item.ticker} ${item.tranche || ""}`.trim() : `${item.shortStrike}/${item.longStrike} PE · ${shortDate(item.expiryDate)}`,
      item.status,
      item.reason,
    ]);
    return {
      title: "Signal and action log",
      headers: ["Date", "Type", "Instrument", "Status", "Decision evidence"],
      status: 3,
      rows: [...signalRows, ...actionRows],
    };
  }

  if (tab === "audit") {
    const controlRows = [
      ["Reconciliation", "Daily NAV tie-out", inr(data.summary.tieToDailyNav, 2), "Ledger components reconcile to the final daily NAV."],
      ["Model", "Price policy", data.model.version, data.model.pricePolicy],
      ["Model", "Construction phases", data.model.construction.activePhase, data.model.construction.policy],
      ["Treasury", "Valuation policy", friendlyStatus(data.treasury.status), data.treasury.valuationPolicy],
      ["Treasury", "Paper assumption", "Disclosure", data.treasury.paperAssumption],
      ...data.model.limitations.map((limitation, index) => ["Limitation", `Model limitation ${index + 1}`, "Disclosed", limitation]),
      ...data.sources.map((source) => [
        "Source",
        source.name,
        source.dates ? `${source.dates.length} sessions` : "Reference",
        source.url || source.urlPattern || "—",
      ]),
    ];
    return {
      title: "Audit trail and model controls",
      headers: ["Category", "Control / source", "Result", "Evidence / policy"],
      rows: controlRows,
    };
  }

  return {
    title: "Complete execution ledger",
    headers: ["Date", "Asset", "Action", "Instrument", "Qty", "Price", "Cash flow", "Source"],
    numeric: [4, 5, 6],
    rows: [...data.tradeLedger]
      .sort((a, b) => b.date.localeCompare(a.date) || a.assetClass.localeCompare(b.assetClass))
      .map((row) => [
        longDate(row.date),
        row.assetClass,
        row.type,
        `${displayTicker(row)}${row.tranche ? ` · ${executionSlice(row)}` : ""}`,
        row.quantity,
        inr(row.price, 2),
        signedInr(row.cashFlow),
        row.source,
      ]),
  };
}

function renderDrawer() {
  const config = drawerConfig(state.data, state.drawerTab);
  const query = state.search.trim().toLowerCase();
  const rows = query
    ? config.rows.filter((row) => row.join(" ").toLowerCase().includes(query))
    : config.rows;

  setText("#drawer-title", config.title);
  qs("#drawer-table-head").innerHTML = `<tr>${config.headers
    .map((header, index) => `<th class="${config.numeric?.includes(index) ? "numeric" : ""}">${escapeHtml(header)}</th>`)
    .join("")}</tr>`;

  qs("#drawer-table-body").innerHTML = rows.length
    ? rows
        .map(
          (row) => `<tr>${row
            .map((cell, index) => {
              const numberClass = config.numeric?.includes(index) ? "numeric" : "";
              if (config.status === index) {
                return `<td><span class="status-tag ${statusClass(cell)}">${escapeHtml(friendlyStatus(cell))}</span></td>`;
              }
              const pnlClass = state.drawerTab === "holdings" && index === 6 ? classForNumber(String(cell).includes("−") ? -1 : String(cell).includes("+") ? 1 : 0) : "";
              return `<td class="${numberClass} ${pnlClass}" title="${escapeHtml(cell)}">${escapeHtml(cell)}</td>`;
            })
            .join("")}</tr>`
        )
        .join("")
    : `<tr class="empty-row"><td colspan="${config.headers.length}">No rows match “${escapeHtml(state.search)}”.</td></tr>`;

  qsa("[data-drawer-tab]").forEach((button) => {
    button.classList.toggle("is-active", button.dataset.drawerTab === state.drawerTab);
    button.setAttribute("aria-selected", button.dataset.drawerTab === state.drawerTab ? "true" : "false");
  });
}

function openDrawer(tab = "ledger") {
  state.drawerTab = tab;
  state.search = "";
  qs("#drawer-search").value = "";
  renderDrawer();
  const drawer = qs("#data-drawer");
  const backdrop = qs("#drawer-backdrop");
  backdrop.hidden = false;
  drawer.setAttribute("aria-hidden", "false");
  document.body.style.overflow = "hidden";
  requestAnimationFrame(() => {
    drawer.classList.add("is-open");
    backdrop.classList.add("is-visible");
    qs("#drawer-close").focus();
  });
}

function closeDrawer() {
  const drawer = qs("#data-drawer");
  const backdrop = qs("#drawer-backdrop");
  drawer.classList.remove("is-open");
  backdrop.classList.remove("is-visible");
  drawer.setAttribute("aria-hidden", "true");
  document.body.style.overflow = "";
  window.setTimeout(() => {
    backdrop.hidden = true;
  }, 190);
}

function activateRail(view) {
  qsa("[data-view]").forEach((button) => button.classList.toggle("is-active", button.dataset.view === view));
}

function scrollToPanel(selector, view) {
  activateRail(view);
  qs(selector)?.scrollIntoView({ behavior: "smooth", block: "start" });
}

function bindInteractions() {
  qsa("[data-open-table]").forEach((button) => {
    button.addEventListener("click", () => openDrawer(button.dataset.openTable));
  });

  qsa("[data-drawer-tab]").forEach((button) => {
    button.addEventListener("click", () => {
      state.drawerTab = button.dataset.drawerTab;
      state.search = "";
      qs("#drawer-search").value = "";
      renderDrawer();
    });
  });

  qs("#drawer-search").addEventListener("input", (event) => {
    state.search = event.target.value;
    renderDrawer();
  });

  qs("#drawer-close").addEventListener("click", closeDrawer);
  qs("#drawer-backdrop").addEventListener("click", closeDrawer);

  qsa("[data-view]").forEach((button) => {
    button.addEventListener("click", () => {
      const view = button.dataset.view;
      activateRail(view);
      if (view === "overview") window.scrollTo({ top: 0, behavior: "smooth" });
      if (view === "execution") scrollToPanel("#recent-panel", view);
      if (view === "holdings") openDrawer("holdings");
      if (view === "treasury") scrollToPanel("#treasury-panel", view);
      if (view === "options") scrollToPanel("#options-panel", view);
      if (view === "audit") openDrawer("audit");
    });
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && qs("#data-drawer").classList.contains("is-open")) closeDrawer();
  });
}

async function init() {
  try {
    const response = await fetch("./paper-ledger.json", { cache: "no-store" });
    if (!response.ok) throw new Error(`Ledger request failed (${response.status})`);
    state.data = await response.json();
    renderOverview(state.data);
    bindInteractions();
  } catch (error) {
    console.error(error);
    qs("#summary-strip").innerHTML = `
      <div class="summary-item">
        <span>Data unavailable</span>
        <strong class="negative">Ledger not loaded</strong>
        <small>Serve this directory through a local HTTP server and refresh.</small>
      </div>
    `;
    showToast("Could not load paper-ledger.json");
  }
}

init();
