import { readFile, writeFile } from "node:fs/promises";

const dashboardUrl = "http://127.0.0.1:4173/";
const ledger = JSON.parse(
  await readFile("outputs/a27_paper_trading_dashboard/paper-ledger.json", "utf8")
);

const targets = await fetch("http://127.0.0.1:9222/json/list").then((response) => response.json());
const target = targets.find((item) => item.type === "page" && item.url.startsWith(dashboardUrl));
if (!target) throw new Error("Dashboard DevTools target was not found.");

const socket = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  socket.addEventListener("open", resolve, { once: true });
  socket.addEventListener("error", reject, { once: true });
});

let requestId = 0;
const pending = new Map();
const browserErrors = [];

socket.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    const { resolve, reject } = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) reject(new Error(message.error.message));
    else resolve(message.result);
    return;
  }
  if (message.method === "Runtime.exceptionThrown") {
    browserErrors.push(message.params.exceptionDetails.text || "Runtime exception");
  }
  if (message.method === "Log.entryAdded" && message.params.entry.level === "error") {
    browserErrors.push(message.params.entry.text);
  }
});

function call(method, params = {}) {
  requestId += 1;
  const id = requestId;
  socket.send(JSON.stringify({ id, method, params }));
  return new Promise((resolve, reject) => pending.set(id, { resolve, reject }));
}

async function evaluate(expression) {
  const result = await call("Runtime.evaluate", {
    expression,
    awaitPromise: true,
    returnByValue: true,
  });
  if (result.exceptionDetails) {
    throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
  }
  return result.result.value;
}

const wait = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));

async function waitFor(expression, label) {
  for (let attempt = 0; attempt < 40; attempt += 1) {
    if (await evaluate(expression)) return;
    await wait(100);
  }
  throw new Error(`Timed out waiting for ${label}.`);
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

await call("Runtime.enable");
await call("Log.enable");
await call("Page.enable");
await call("Emulation.setDeviceMetricsOverride", {
  width: 1536,
  height: 1024,
  deviceScaleFactor: 1,
  mobile: false,
});
await call("Page.navigate", { url: dashboardUrl });
await waitFor('document.querySelectorAll(".summary-item").length === 8', "desktop ledger render");

const desktop = await evaluate(`(() => ({
  summaryItems: document.querySelectorAll(".summary-item").length,
  recentRows: document.querySelectorAll("#recent-executions tr").length,
  orderRows: document.querySelectorAll("#remaining-orders tr").length,
  navPoints: document.querySelectorAll("#nav-chart .chart-point").length,
  navValue: document.querySelector("#header-nav").textContent,
  noOpenOption: document.querySelector("#option-position-status").textContent,
  phaseText: document.querySelector("#phase-status").textContent,
  timelineText: document.querySelector("#execution-timeline").textContent,
  treasuryText: document.querySelector("#treasury-table").textContent,
  scrollWidth: document.documentElement.scrollWidth,
  clientWidth: document.documentElement.clientWidth
}))()`);

assert(desktop.summaryItems === 8, "Desktop summary strip is incomplete.");
assert(desktop.recentRows === 6, "Recent execution table did not render six rows.");
assert(desktop.orderRows === 7, "Remaining order table did not render seven rows.");
assert(desktop.navPoints === ledger.dailyNav.length, "NAV chart point count does not match the ledger.");
assert(
  desktop.navValue.includes(Math.round(ledger.summary.nav).toLocaleString("en-IN")),
  "Header NAV does not reflect the July 13 ledger."
);
assert(desktop.noOpenOption === "No position", "Options UI incorrectly implies an open position.");
assert(
  desktop.phaseText.includes("T1 active") &&
    desktop.phaseText.includes("session 11/30") &&
    desktop.phaseText.includes("T2 opens at 31") &&
    desktop.phaseText.includes("T3 at 61"),
  "Dashboard does not expose the active 30-session construction phase."
);
assert(
  desktop.timelineText.includes("29 Jun 2026") &&
    desktop.timelineText.includes("T-bills bought") &&
    desktop.timelineText.includes("30 Jun 2026"),
  "Treasury timeline does not show the 29-Jun trade and T+1 settlement."
);
assert(
  desktop.treasuryText.includes("182D241226") && desktop.treasuryText.includes("364D240627"),
  "Treasury table does not show the verified June instruments."
);
assert(desktop.scrollWidth === desktop.clientWidth, "Desktop page has unintended horizontal overflow.");

const treasuryBuys = ledger.tradeLedger.filter(
  (row) => row.assetClass === "Treasury" && row.type === "BUY"
);
assert(treasuryBuys.length === 2, "Ledger must contain exactly two T-bill purchases.");
assert(
  treasuryBuys.every(
    (row) => row.date === "2026-06-29" && row.settlementDate === "2026-06-30"
  ),
  "T-bill purchases are not booked on 29-Jun with T+1 settlement."
);

const tickerDates = new Set();
for (const fill of ledger.tradeLedger.filter((row) => row.assetClass === "Equity")) {
  const key = `${fill.ticker}|${fill.date}`;
  assert(!tickerDates.has(key), `Same-session duplicate detected in UI source data: ${key}`);
  tickerDates.add(key);
}
for (const order of ledger.orders) {
  assert(order.fills.length <= 2, `${order.ticker} ${order.tranche} exceeds two VWAP sessions.`);
  assert(
    order.fills.every((fill, index) => fill.executionSession === index + 1),
    `${order.ticker} ${order.tranche} has invalid VWAP session numbering.`
  );
  assert(
    order.fills.every((fill) => fill.portfolioSession >= order.phaseStartSession),
    `${order.ticker} ${order.tranche} executed before its construction phase opened.`
  );
}
assert(
  ledger.model.construction.currentSession === 11 &&
    ledger.model.construction.activePhase === "T1",
  "The 13-Jul ledger should be in T1 portfolio session 11."
);
assert(
  ledger.tradeLedger
    .filter((row) => row.assetClass === "Equity")
    .every((row) => row.tranche === "T1"),
  "A T2/T3 equity fill appeared before its phase gate."
);
assert(
  ledger.orders
    .filter((order) => ["T2", "T3"].includes(order.tranche))
    .every((order) => order.status === "PHASE_WAIT"),
  "A later equity tranche is not phase-locked in the first 30 sessions."
);

const desktopScreenshot = await call("Page.captureScreenshot", {
  format: "png",
  fromSurface: true,
  captureBeyondViewport: false,
});
await writeFile(
  "outputs/a27_paper_trading_dashboard/desktop-2026-07-13.png",
  Buffer.from(desktopScreenshot.data, "base64")
);

await evaluate('document.querySelector("[data-open-table=ledger]").click()');
await waitFor('document.querySelector("#data-drawer").classList.contains("is-open")', "ledger drawer");
const ledgerDrawer = await evaluate(`(() => ({
  title: document.querySelector("#drawer-title").textContent,
  rows: document.querySelectorAll("#drawer-table-body tr").length
}))()`);
assert(ledgerDrawer.title === "Complete execution ledger", "Ledger drawer title is incorrect.");
assert(ledgerDrawer.rows === ledger.tradeLedger.length, "Ledger drawer row count does not match source data.");

await evaluate('document.querySelector("[data-drawer-tab=holdings]").click()');
const holdingsRows = await evaluate('document.querySelectorAll("#drawer-table-body tr").length');
assert(holdingsRows === ledger.holdings.length, "Holdings drawer row count does not match source data.");

await evaluate(`(() => {
  const input = document.querySelector("#drawer-search");
  input.value = "HDFCBANK";
  input.dispatchEvent(new Event("input", { bubbles: true }));
  return true;
})()`);
const filteredRows = await evaluate('document.querySelectorAll("#drawer-table-body tr").length');
assert(filteredRows === 1, "Drawer search did not narrow holdings to HDFCBANK.");

await evaluate('document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }))');
await waitFor('!document.querySelector("#data-drawer").classList.contains("is-open")', "drawer close");

await call("Emulation.setDeviceMetricsOverride", {
  width: 430,
  height: 932,
  deviceScaleFactor: 1,
  mobile: true,
});
await call("Page.navigate", { url: dashboardUrl });
await waitFor('document.querySelectorAll(".summary-item").length === 8', "mobile ledger render");

const mobile = await evaluate(`(() => {
  const rail = [...document.querySelectorAll(".rail-link")].map((node) => node.getBoundingClientRect());
  return {
    summaryItems: document.querySelectorAll(".summary-item").length,
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
    firstRailLeft: Math.round(rail[0].left),
    lastRailRight: Math.round(rail.at(-1).right),
    navHeaderRight: Math.round(document.querySelector("#nav-panel .surface-header").getBoundingClientRect().right)
  };
})()`);

assert(mobile.summaryItems === 8, "Mobile summary strip is incomplete.");
assert(mobile.scrollWidth === mobile.clientWidth, "Mobile page has unintended horizontal overflow.");
assert(mobile.firstRailLeft >= 0 && mobile.lastRailRight <= 430, "Mobile navigation does not fit the viewport.");
assert(mobile.navHeaderRight <= 430, "Mobile NAV header overflows the viewport.");
assert(browserErrors.length === 0, `Browser errors detected: ${browserErrors.join(" | ")}`);

const mobileScreenshot = await call("Page.captureScreenshot", {
  format: "png",
  fromSurface: true,
  captureBeyondViewport: false,
});
await writeFile(
  "outputs/a27_paper_trading_dashboard/mobile-2026-07-13.png",
  Buffer.from(mobileScreenshot.data, "base64")
);

console.log(
  JSON.stringify(
    {
      status: "pass",
      desktop,
      interactions: {
        ledgerRows: ledgerDrawer.rows,
        holdingRows: holdingsRows,
        filteredRows,
        escapeClosedDrawer: true,
      },
      mobile,
      browserErrors,
    },
    null,
    2
  )
);

socket.close();
