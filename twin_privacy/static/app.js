/* SPDX-License-Identifier: MIT */
"use strict";

const byId = (id) => document.getElementById(id);
const gain = (value) => `${value.toFixed(2)}×`;
const percent = (value) => `${(value * 100).toFixed(1).replace(/\.0$/, "")}%`;
const rational = (value) => {
  const [numerator, denominator = "1"] = value.split("/");
  return Number(numerator) / Number(denominator);
};

let state = null;
let questionId = "recent";
let reportId = "recent-exact";
let busy = false;
let benchmarkLoaded = false;

function node(tag, className, value) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (value !== undefined) item.textContent = value;
  return item;
}

async function request(path, data) {
  const response = await fetch(path, data === undefined ? undefined : {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Request failed.");
  return result;
}

function displayError(message) {
  const alert = byId("session-error");
  alert.textContent = message;
  alert.hidden = !message;
}

function showView() {
  const hash = location.hash.slice(1);
  const view = ["simulator", "benchmark", "method"].includes(hash) ? hash : "simulator";
  for (const section of document.querySelectorAll(".view")) section.hidden = section.id !== view;
  for (const link of document.querySelectorAll("[data-nav]")) {
    if (link.dataset.nav === view) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (view === "benchmark" && !benchmarkLoaded) loadBenchmark();
}

function chart() {
  const plot = node("div", "plot");
  const axis = node("div", "axis");
  for (const hour of [8, 7, 6, 5]) axis.append(node("span", "", `${hour}h`));
  state.nights.forEach((value, index) => {
    const night = node("div", index < 7 ? "night" : "night recent");
    const bar = node("i");
    const label = `Night ${index + 1}: ${Math.floor(value / 60)}h ${value % 60}m`;
    const height = Math.max(0, Math.min(1, (value - 300) / 180));
    bar.style.setProperty("--bar", String(height));
    night.title = label;
    night.append(bar, node("span", "", String(index + 1)));
    plot.append(night);
  });
  const description = state.nights.map((value, index) => `Night ${index + 1}: ${value} minutes`);
  byId("chart").setAttribute("aria-label", `Synthetic sleep duration over 14 nights. ${description.join(". ")}.`);
  byId("chart").replaceChildren(axis, plot);
}

function showHistory() {
  const list = byId("history");
  list.replaceChildren();
  byId("receipt-count").textContent = `${state.receipts.length} ${state.receipts.length === 1 ? "event" : "events"}`;
  for (const {entry} of state.receipts) {
    const row = node("li");
    const marker = node("span", "history-marker", entry.action === "model" ? "⇄" : "↗");
    marker.setAttribute("aria-hidden", "true");
    const details = node("div");
    const detail = entry.action === "model" ? `${entry.model_version} · ${entry.answer}` :
      `${entry.answer} · ${entry.recipient}`;
    const sources = node("details", "source-details");
    const sourceList = node("ul");
    for (const source of entry.sources) sourceList.append(node("li", "", source));
    sources.append(node("summary", "", "View sources"), sourceList);
    details.append(node("strong", "", entry.title), node("small", "", detail), sources);
    const risk = node("span", "history-gain", gain(rational(entry.worst_remaining_guessing_gain)));
    risk.title = "Guessing gain after this event";
    row.append(marker, details, risk);
    list.append(row);
  }
}

function chosenReport() {
  const alternatives = state.questions.find((item) => item.id === questionId).reports;
  const selected = state.reports[reportId];
  if (selected.allowed && !selected.shared) return selected;
  if (selected.shared) return null;
  return alternatives.map((id) => state.reports[id]).find((item) => item.allowed && !item.shared);
}

function showReport() {
  if (!state) return;
  const question = state.questions.find((item) => item.id === questionId);
  byId("question-detail").textContent = question.question;
  const options = byId("report-options");
  options.replaceChildren();
  for (const id of question.reports) {
    const report = state.reports[id];
    const label = node("label", "option");
    const input = node("input");
    input.type = "radio";
    input.name = "report";
    input.value = id;
    input.checked = id === reportId;
    input.addEventListener("change", () => {
      reportId = id;
      byId("release-note").textContent = "";
      showReport();
      options.querySelector("input:checked").focus();
    });
    const details = node("span");
    details.append(node("b", "", report.name), node("small", "", report.description));
    label.append(input, details, node("span", "value", report.value));
    options.append(label);
  }

  const selected = state.reports[reportId];
  const assessment = byId("assessment");
  assessment.classList.toggle("over", !selected.allowed);
  const title = node("div", "assessment-title");
  const status = selected.shared ? "Already shared" : selected.allowed ? "Within your limit" : "Would exceed your limit";
  title.append(node("strong", "", status), node("b", "", gain(selected.worst_gain)));
  const evidence = `Worst-case guessing gain after this release · limit ${gain(state.cap)}`;
  assessment.replaceChildren(title, node("p", "", evidence));
  if (selected.allowed && selected.error_minutes > 0) {
    assessment.append(node("p", "", `Mean error in the example model: ${selected.error_minutes} min.`));
  }
  const action = chosenReport();
  byId("share").disabled = busy || !action;
  byId("share").textContent = selected.shared ? "Report already shared" :
    !action ? "No further report within limit" : action.id === selected.id ? "Share this report" :
      (action.id === "change-rounded" ? "Share change band" :
        action.id === "model-text" ? "Share model description" : "Share rounded report");
  byId("share").title = action ? `${action.name} · ${action.value}` : "";
  if (action && action.id !== selected.id) {
    assessment.append(node("p", "", `The ${action.name.toLowerCase()} has a ${gain(action.worst_gain)} worst-case gain.`));
  }
}

function render() {
  byId("cap").value = String(state.cap);
  byId("current-gain").textContent = gain(state.current_gain);
  const probability = Math.max(state.diagnosis_probability, 1 - state.diagnosis_probability);
  byId("current-hint").textContent = `${percent(probability)} best guess · ${percent(state.baseline_guess)} before sharing`;
  const select = byId("question");
  if (select.options.length === 0) {
    for (const item of state.questions) select.add(new Option(item.label, item.id));
  }
  select.value = questionId;
  chart();
  showHistory();
  showReport();
  byId("verify").disabled = false;
  byId("download").disabled = false;
}

async function start(cap = "1.25") {
  if (busy) return;
  busy = true;
  displayError("");
  byId("reset").disabled = true;
  byId("cap").disabled = true;
  byId("share").disabled = true;
  try {
    state = await request("/api/session", {cap, session: state?.session});
    questionId = "recent";
    reportId = "recent-exact";
    byId("release-note").textContent = "";
    byId("verify-result").textContent = "";
  } catch (error) {
    displayError(`Could not start the example. ${error.message}`);
  } finally {
    busy = false;
    byId("cap").disabled = false;
    byId("reset").disabled = false;
    if (state) render();
  }
}

async function share() {
  if (busy || !state) return;
  const report = chosenReport();
  if (!report) return;
  busy = true;
  byId("share").disabled = true;
  byId("cap").disabled = true;
  byId("reset").disabled = true;
  byId("question").disabled = true;
  displayError("");
  try {
    state = await request("/api/share", {session: state.session, report: report.id});
    reportId = report.id;
    byId("verify-result").textContent = "";
    byId("release-note").textContent = `Shared ${report.value} with the outside sleep reviewer.`;
  } catch (error) {
    displayError(error.message);
  } finally {
    busy = false;
    byId("cap").disabled = false;
    byId("reset").disabled = false;
    byId("question").disabled = false;
    render();
  }
}

async function verify() {
  if (!state) return;
  const result = byId("verify-result");
  try {
    const response = await request("/api/verify", {session: state.session, receipts: state.receipts});
    result.textContent = response.verified ? "Receipt chain verified" : "Receipt verification failed";
  } catch (error) {
    result.textContent = error.message;
  }
}

function download() {
  if (!state) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify({
    scenario: "synthetic-sleep-twin",
    cap: state.cap,
    receipts: state.receipts,
  }, null, 2)], {type: "application/json"}));
  const link = node("a");
  link.href = url;
  link.download = "twin-disclosure-receipts.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function loadBenchmark() {
  const container = byId("benchmark-chart");
  container.textContent = "Calculating…";
  try {
    const result = await request("/api/benchmark");
    const bars = node("div", "benchmark-bars");
    const stages = [
      ["Shared model", result.unguarded.model.expected_gain],
      ["Exact sleep report", result.unguarded.report.expected_gain],
      ["Model and report", result.unguarded.joint.expected_gain],
      ["Worst joint outcome", result.unguarded.joint.worst_gain],
    ];
    stages.forEach(([label, amount], index) => {
      const row = node("div", index > 1 ? "benchmark-row combined" : "benchmark-row");
      const track = node("div", "gain-track");
      track.setAttribute("aria-hidden", "true");
      const fill = node("i");
      fill.style.setProperty("--gain", `${(amount - 1) * 200}%`);
      track.append(fill);
      row.append(node("span", "", label), track, node("b", "", gain(amount)));
      bars.append(row);
    });
    container.replaceChildren(bars);
    byId("world-count").textContent = `${result.synthetic_worlds} synthetic worlds`;
    const table = byId("comparison");
    const measures = [
      ["Worst-case guessing gain", "worst_guessing_gain", gain],
      ["Distinct questions answered", "expected_distinct_answers", String],
      ["Expected exact answers · fixed request order", "expected_exact_answers_fixed_order", (value) => value.toFixed(2)],
      ["Largest conditional mean error", "max_conditional_error_minutes", (value) => `${value} min`],
      ["Prefixes evaluated", "nodes_checked", String],
    ];
    table.replaceChildren();
    for (const [label, key, format] of measures) {
      const row = node("tr");
      row.append(node("td", "", label), node("td", "", format(result.fixed[key])),
        node("td", "", format(result.adaptive[key])));
      table.append(row);
    }
    byId("benchmark-note").textContent =
      "Both policies answer all three questions in this example. The adaptive policy sometimes releases exact detail within the same limit. Run python app.py --benchmark to reproduce these results.";
    benchmarkLoaded = true;
  } catch (error) {
    container.textContent = error.message;
  }
}

byId("reset").addEventListener("click", () => start(byId("cap").value));
byId("cap").addEventListener("change", (event) => start(event.target.value));
byId("share").addEventListener("click", share);
byId("verify").addEventListener("click", verify);
byId("download").addEventListener("click", download);
byId("question").addEventListener("change", (event) => {
  questionId = event.target.value;
  reportId = state.questions.find((item) => item.id === questionId).reports[0];
  byId("release-note").textContent = "";
  showReport();
});
window.addEventListener("hashchange", showView);
showView();
start();
