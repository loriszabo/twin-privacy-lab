/* SPDX-License-Identifier: MIT */
"use strict";

const byId = (id) => document.getElementById(id);
const gain = (value) => `${value.toFixed(2)}×`;
const percent = (value) => `${(value * 100).toFixed(2).replace(/\.?0+$/, "")}%`;

let state = null;
let questionId = "recent";
let reportId = "recent-exact";
let busy = false;

function node(tag, value) {
  const item = document.createElement(tag);
  if (value !== undefined) item.textContent = value;
  return item;
}

async function request(path, data) {
  const options = data === undefined ? undefined : {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data),
  };
  const response = await fetch(path, options);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Request failed.");
  return result;
}

function displayError(message) {
  const alert = byId("session-error");
  alert.textContent = message;
  alert.hidden = !message;
}

function tableRow(label, values) {
  const row = node("tr");
  const heading = node("th", label);
  heading.scope = "row";
  row.append(heading, ...values.map((value) => node("td", value)));
  return row;
}

function showRecords() {
  const signals = [
    ["Sleep (min)", state.nights],
    ["Awakenings", state.awakenings],
    ["Simulated oxygen dips", state.oxygen_dips],
  ];
  byId("sleep-records").replaceChildren(...signals.flatMap(([label, values]) => [
    tableRow(`Previous · ${label}`, values.slice(0, 7)),
    tableRow(`Recent · ${label}`, values.slice(7)),
  ]));
}

function showHistory() {
  const list = byId("history");
  list.replaceChildren();
  byId("receipt-count").textContent = `${state.receipts.length} ${state.receipts.length === 1 ? "event" : "events"}`;
  for (const {entry} of state.receipts) {
    const [numerator, denominator = "1"] = entry.worst_remaining_guessing_gain.split("/");
    const description = entry.action === "model" ? `${entry.model_version}. ${entry.answer}` : entry.answer;
    const row = tableRow(entry.title, [description, gain(Number(numerator) / Number(denominator))]);
    row.lastElementChild.className = "output";
    const details = node("details");
    details.className = "source-details";
    const sources = node("ul");
    for (const source of entry.sources) sources.append(node("li", source));
    details.append(node("summary", "Source records"), sources);
    row.cells[1].append(details);
    list.append(row);
  }
}

function chosenReport() {
  const selected = state.reports[reportId];
  if (selected.shared) return null;
  if (selected.allowed) return selected;
  const question = state.questions.find((item) => item.id === questionId);
  return question.reports.map((id) => state.reports[id]).find((item) => item.allowed && !item.shared);
}

function showReport(restoreFocus = false) {
  const question = state.questions.find((item) => item.id === questionId);
  byId("question-detail").textContent = question.question;
  const options = byId("report-options");
  options.replaceChildren();
  for (const id of question.reports) {
    const report = state.reports[id];
    const label = node("label");
    label.className = "option";
    const input = node("input");
    input.type = "radio";
    input.name = "report";
    input.checked = id === reportId;
    input.addEventListener("change", () => {
      reportId = id;
      byId("release-note").textContent = "";
      showReport(true);
    });
    const text = node("span");
    text.append(node("strong", report.name), node("small", report.description));
    const value = node("span", report.value);
    value.className = "output";
    label.append(input, text, value);
    options.append(label);
  }

  const selected = state.reports[reportId];
  const assessment = byId("assessment");
  assessment.classList.toggle("over", !selected.allowed);
  const decision = selected.shared ? "Already shared." :
    selected.allowed ? "Within your limit." : "Would exceed your limit.";
  const result = node("p");
  result.append(node("strong", decision), ` Maximum posterior success ${selected.worst_guess_fraction}. `
    + `Guessing gain ${gain(selected.worst_gain)} at a limit of ${gain(state.cap)}.`);
  assessment.replaceChildren(result);

  const alternative = chosenReport();
  if (alternative && alternative.id !== selected.id) {
    assessment.append(node("p", `${alternative.name} gives a maximum posterior success of `
      + `${alternative.worst_guess_fraction} and a guessing gain of ${gain(alternative.worst_gain)}.`));
  }
  if (selected.allowed && selected.error_minutes > 0) {
    assessment.append(node("p", `Mean absolute error under the current transcript: ${selected.error_minutes} minutes.`));
  }
  const action = byId("share");
  action.disabled = busy || !alternative;
  if (selected.shared) action.textContent = "Report already shared";
  else if (!alternative) action.textContent = "No further report within limit";
  else if (alternative.id === selected.id) action.textContent = "Share this report";
  else if (alternative.id === "change-rounded") action.textContent = "Share change band";
  else if (alternative.id === "model-text") action.textContent = "Share model description";
  else action.textContent = "Share rounded report";
  if (restoreFocus) options.querySelector("input:checked").focus();
}

function render() {
  byId("cap").value = String(state.cap);
  byId("current-gain").textContent = gain(state.current_gain);
  const success = Math.max(state.diagnosis_probability, 1 - state.diagnosis_probability);
  byId("current-hint").textContent = `Posterior success ${percent(success)}. Prior success ${percent(state.baseline_guess)}.`;
  const select = byId("question");
  if (select.options.length === 0) {
    for (const item of state.questions) select.add(new Option(item.label, item.id));
  }
  select.value = questionId;
  showRecords();
  showHistory();
  showReport();
}

async function update(action, payload) {
  if (busy) return;
  busy = true;
  displayError("");
  for (const id of ["reset", "cap", "question", "share"]) byId(id).disabled = true;
  try {
    state = await request(`/api/${action}`, payload);
    if (action === "session") {
      questionId = "recent";
      reportId = "recent-exact";
      byId("release-note").textContent = "";
    } else {
      reportId = payload.report;
      byId("release-note").textContent = `Released ${state.reports[reportId].value} to the running app.`;
    }
    byId("verify-result").textContent = "";
  } catch (error) {
    displayError(error.message);
  } finally {
    busy = false;
    for (const id of ["reset", "cap", "question"]) byId(id).disabled = false;
    if (state) render();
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
  const payload = JSON.stringify({scenario: "synthetic-runner-sleep-apnea", cap: state.cap, receipts: state.receipts}, null, 2);
  const url = URL.createObjectURL(new Blob([payload], {type: "application/json"}));
  const link = node("a");
  link.href = url;
  link.download = "twin-disclosure-receipts.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function loadBenchmark() {
  const examples = byId("joint-body");
  try {
    const result = await request("/api/benchmark");
    examples.replaceChildren(tableRow("None", ["1/2", "1/2", "1.00×"]));
    for (const [label, key] of [["Shared model", "model"], ["Detailed recovery report", "report"], ["Both releases", "joint"]]) {
      const row = result.unguarded[key];
      examples.append(tableRow(label, [row.expected_guess_fraction, row.worst_guess_fraction, gain(row.expected_gain)]));
    }

    const metrics = [
      ["Maximum expected guessing gain", "max_expected_guessing_gain", gain],
      ["Worst-case posterior gain", "worst_guessing_gain", gain],
      ["Expected distinct questions answered", "expected_distinct_answers", String],
      ["Expected exact answers, fixed request order", "expected_exact_answers_fixed_order", (value) => value.toFixed(2)],
      ["Largest conditional mean absolute error", "max_conditional_error_minutes", (value) => `${value} min`],
      ["Transcript prefixes evaluated", "nodes_checked", String],
    ];
    byId("comparison").replaceChildren(...metrics.map(([label, key, format]) =>
      tableRow(label, [format(result.fixed[key]), format(result.adaptive[key])])));
    byId("benchmark-note").textContent =
      "Both policies answer all three questions in this example. The additional benefit of the adaptive policy is greater precision on some transcripts.";
  } catch (error) {
    examples.querySelector("td").textContent = error.message;
  }
}

const restart = () => update("session", {cap: byId("cap").value, session: state?.session});
byId("reset").addEventListener("click", restart);
byId("cap").addEventListener("change", restart);
byId("share").addEventListener("click", () => {
  const report = state && chosenReport();
  if (report) update("share", {session: state.session, report: report.id});
});
byId("verify").addEventListener("click", verify);
byId("download").addEventListener("click", download);
byId("question").addEventListener("change", (event) => {
  questionId = event.target.value;
  reportId = state.questions.find((item) => item.id === questionId).reports[0];
  byId("release-note").textContent = "";
  showReport();
});
loadBenchmark();
restart();
