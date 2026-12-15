"use strict";

for (const button of document.querySelectorAll("[data-dialog]")) {
  button.addEventListener("click", () => document.getElementById(button.dataset.dialog).showModal());
}

const resume = document.getElementById("resume");
if (resume) {
  const table = resume.querySelector("table");
  if (table) {
    const locale = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });
    const date = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
    const body = table.tBodies[0];
    for (const time of body.querySelectorAll("time")) time.textContent = date.format(new Date(time.dateTime));
    for (const button of table.querySelectorAll("[data-session-sort]")) {
      button.addEventListener("click", () => {
        const heading = button.closest("th");
        const field = button.dataset.sessionSort;
        const current = heading.getAttribute("aria-sort");
        const descending = current === "ascending" || (!current && field === "modified");
        table.querySelector("[aria-sort]")?.removeAttribute("aria-sort");
        heading.setAttribute("aria-sort", descending ? "descending" : "ascending");
        const rows = [...body.rows];
        rows.sort((left, right) => {
          const order = field === "modified"
            ? Date.parse(left.dataset.modified) - Date.parse(right.dataset.modified)
            : locale.compare(left.dataset[field], right.dataset[field]);
          return descending ? -order : order;
        });
        body.append(...rows);
      });
    }
    resume.addEventListener("submit", event => {
      const form = event.target.closest("[data-delete-session]");
      if (!form) return;
      const { title } = form.closest("tr").dataset;
      if (!window.confirm(`Delete “${title}” from saved work?`)) event.preventDefault();
    });
  }
  if (resume.hasAttribute("data-resume-open")) resume.showModal();
}

const paidForm = document.getElementById("paid-actions");
const paidSwitch = paidForm.querySelector('[role="switch"]');
let paidAllowed = paidSwitch.dataset.allowed === "true";

function setPaidButton(button, ready = button.dataset.paidReady === "true") {
  button.dataset.paidReady = String(ready);
  button.disabled = !paidAllowed || !ready || button.getAttribute("aria-disabled") === "true";
}

paidForm.addEventListener("submit", async event => {
  event.preventDefault();
  const data = new FormData(paidForm, paidSwitch);
  const status = document.getElementById("paid-toggle-status");
  paidSwitch.disabled = true;
  try {
    const response = await fetch(paidForm.action, { method: "POST", body: data });
    const state = await response.json();
    if (!response.ok) throw new Error(state.error || state.detail);
    paidAllowed = state.selected && !state.blocker;
    paidSwitch.setAttribute("aria-checked", String(state.selected));
    paidSwitch.value = String(!state.selected);
    paidSwitch.querySelector("span").textContent = state.selected ? "On" : "Off";
    status.textContent = state.blocker;
    for (const button of document.querySelectorAll("[data-paid-ready]")) setPaidButton(button);
    for (const hint of document.querySelectorAll("[data-paid-status]")) {
      hint.hidden = !state.message;
      hint.querySelector("[data-paid-message]").textContent = state.message;
      hint.querySelector("button").hidden = state.selected;
    }
  } catch (error) {
    status.textContent = error.message || "Could not update paid actions.";
  } finally {
    paidSwitch.disabled = false;
  }
});

const docling = document.querySelector(".docling");
if (docling) {
  const help = docling.querySelector(".info");
  function showHelp(open) {
    help.setAttribute("aria-expanded", String(open));
    docling.toggleAttribute("data-dismissed", !open);
  }
  help.addEventListener("click", () => showHelp(help.getAttribute("aria-expanded") === "false"));
  docling.addEventListener("pointerleave", () => docling.removeAttribute("data-dismissed"));
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") showHelp(false);
  });
}

const setup = document.getElementById("setup");
if (setup) {
  const snapshot = setup.elements.snapshot;
  const modes = [...document.querySelectorAll('[name="example"]')];
  const panel = document.getElementById("snapshot-setup");
  const selected = document.getElementById("selected-example");
  const preview = document.getElementById("setup-preview");
  const image = preview.querySelector("img");
  const generate = setup.querySelector("[data-loading]");
  let uploadURL;
  function showSelection() {
    const example = modes.find(input => input.checked);
    const file = snapshot.files[0];
    if (uploadURL) URL.revokeObjectURL(uploadURL);
    uploadURL = file ? URL.createObjectURL(file) : undefined;
    const source = example?.closest("label").querySelector("img").src || uploadURL;
    panel.hidden = !source;
    preview.hidden = !source;
    if (source) image.src = source;
    else image.removeAttribute("src");
    selected.textContent = example?.dataset.title || file?.name || "";
    setPaidButton(generate, Boolean(source));
  }
  for (const mode of modes) {
    mode.addEventListener("change", () => {
      snapshot.value = "";
      showSelection();
    });
  }
  snapshot.addEventListener("change", () => {
    if (snapshot.files.length) for (const mode of modes) mode.checked = false;
    showSelection();
  });
  showSelection();
}

const reviewer = document.getElementById("reviewer");
if (reviewer) {
  reviewer.value = sessionStorage.getItem("reviewer-name") || reviewer.value;
  reviewer.addEventListener("change", () => sessionStorage.setItem("reviewer-name", reviewer.value));
}

const warning = document.getElementById("unsaved");
const drafts = [...document.querySelectorAll("form[data-draft]")];
function snapshot(form) {
  const fields = [...form.elements].filter(field =>
    field.name && !field.matches(":disabled,[type=hidden],button"));
  return JSON.stringify(fields.map(field => [field.name,
    field.type === "checkbox" ? field.checked : field.type === "number" && field.value !== ""
      ? field.valueAsNumber : field.value]));
}
const baseline = new Map(drafts.map(form => [form, snapshot(form)]));
function dirty(form) {
  return form.hasAttribute("data-unsaved") || baseline.get(form) !== snapshot(form);
}
function blocked(except) {
  if (!drafts.some(form => form !== except && dirty(form))) return false;
  warning.hidden = false;
  warning.scrollIntoView({ block: "nearest" });
  return true;
}
let leaving = false;
window.addEventListener("pageshow", event => {
  if (!event.persisted) return;
  leaving = false;
  for (const button of document.querySelectorAll('[data-loading][aria-disabled="true"]')) {
    button.removeAttribute("aria-disabled");
    button.parentElement.querySelector(".request-progress").hidden = true;
    setPaidButton(button);
  }
});
window.addEventListener("beforeunload", event => {
  if (!leaving && drafts.some(dirty)) event.preventDefault();
});
document.addEventListener("click", event => {
  if (event.defaultPrevented) return;
  const link = event.target.closest("a[href]");
  if (!link || link.hasAttribute("data-draft-ignore")) return;
  if (link.hasAttribute("data-discard")) {
    if (blocked(link.closest("form"))) event.preventDefault();
    else leaving = true;
  } else if (blocked()) event.preventDefault();
});

const dataForm = document.getElementById("values-editor");
if (dataForm) {
  const groups = [...dataForm.querySelectorAll("[data-value-group]")];
  document.getElementById("value-group")?.addEventListener("change", event => {
    for (const group of groups) group.hidden = event.target.value !== group.dataset.valueGroup;
  });
  function updateValues() {
    for (const row of dataForm.querySelectorAll("[data-observation]")) {
      const value = row.querySelector("[data-original]");
      const original = JSON.parse(value.dataset.original);
      const current = !value.value.trim() ? null : value.type === "number" ? value.valueAsNumber : value.value;
      value.closest(".value-edit").toggleAttribute("data-corrected", current !== original);
      const method = row.querySelector('[name$=":method"]');
      const note = row.querySelector('[name$=":note"]');
      const source = row.querySelector('[name$=":raw_text"]');
      const error = current === null && (method.value !== "missing" || !note.value.trim())
        ? "Choose Missing and add a review note for a blank value."
        : current !== null && method.value === "missing" ? "Choose Printed or Estimated for a present value."
        : method.value === "printed" && !source.value.trim() ? "Enter source text for a printed value."
        : method.value === "estimated" && !note.value.trim() ? "Add a review note for an estimated value."
        : "";
      method.setCustomValidity(error);
    }
    const changed = dirty(dataForm);
    const valid = dataForm.checkValidity();
    dataForm.querySelector('[value="save-values"]').disabled = !valid || !changed;
    dataForm.querySelector('[value="approve-values"]').disabled = !valid || (!changed && dataForm.dataset.reviewed === "true");
    document.getElementById("value-validation").hidden = valid;
  }
  dataForm.addEventListener("click", event => {
    const button = event.target.closest(".restore-value");
    if (!button) return;

    const row = button.closest("[data-observation]");
    const input = row.querySelector("[data-original]");
    const original = JSON.parse(input.dataset.original);
    input.value = original ?? "";
    const method = row.querySelector('[name$=":method"]');
    if ((original === null) !== (method.value === "missing")) {
      const evidence = JSON.parse(button.dataset.originalEvidence);
      method.value = evidence.method;
      row.querySelector('[name$=":raw_text"]').value = evidence.raw_text ?? "";
      row.querySelector('[name$=":note"]').value = evidence.note ?? "";
    }
    updateValues();
    input.focus();
  });
  dataForm.addEventListener("input", updateValues);
  updateValues();
}

const feedback = document.getElementById("feedback");
let pendingSave = Promise.resolve();
let saveTimer;
let submittingFeedback = false;
if (feedback) {
  const status = document.getElementById("feedback-status");
  const accept = feedback.querySelector('[value="accept"]');
  const send = feedback.querySelector('[value="feedback"]');
  const canAccept = accept && !accept.disabled;
  const canSend = !send.hasAttribute("data-paid-pending");
  const editorWarning = document.getElementById("advanced-editor-warning");
  function hasFeedback() {
    return [...feedback.querySelectorAll("textarea,input[type=checkbox]")].some(field =>
      !field.matches(":disabled") && (field.type === "checkbox" ? field.checked : field.value.trim()));
  }
  function refreshFeedback() {
    const hasDraft = hasFeedback();
    if (canAccept) accept.disabled = hasDraft;
    setPaidButton(send, canSend && (!accept || hasDraft));
  }
  document.getElementById("advanced-editor")?.addEventListener("click", event => {
    if (canSend && !hasFeedback()) return;
    event.preventDefault();
    editorWarning.hidden = false;
    editorWarning.focus();
  });
  async function saveFeedback() {
    if (!dirty(feedback)) return;
    const sent = snapshot(feedback);
    const data = new FormData(feedback);
    data.set("action", "draft-feedback");
    try {
      const response = await fetch(location.pathname, { method: "POST", body: data });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error);
      for (const field of document.querySelectorAll('input[name="version"]')) field.value = result.version;
      baseline.set(feedback, sent);
      status.textContent = "Feedback draft saved";
      warning.hidden = true;
    } catch (error) {
      status.textContent = error.message || "Could not save the feedback draft.";
    }
  }
  function syncQuestionInputs() {
    for (const unknown of feedback.querySelectorAll('input[name^="unknown:"]')) {
      unknown.closest("fieldset").querySelector("textarea").disabled = unknown.checked;
    }
  }
  syncQuestionInputs();
  baseline.set(feedback, snapshot(feedback));
  feedback.addEventListener("input", () => {
    syncQuestionInputs();
    refreshFeedback();
    if (editorWarning && canSend && !hasFeedback()) editorWarning.hidden = true;
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => { pendingSave = pendingSave.then(saveFeedback); }, 400);
  });
  refreshFeedback();
}

document.addEventListener("submit", async event => {
  const form = event.target;
  if (event.defaultPrevented || form.method === "dialog") return;
  if (leaving || blocked(form)) {
    event.preventDefault();
    return;
  }
  if (form === feedback && !submittingFeedback) {
    event.preventDefault();
    clearTimeout(saveTimer);
    await pendingSave;
    setTimeout(() => {
      submittingFeedback = true;
      if (event.submitter) form.requestSubmit(event.submitter);
      else form.requestSubmit();
      submittingFeedback = false;
    }, 0);
    return;
  }
  if (form.elements.reviewer) form.elements.reviewer.value = reviewer?.value || "Local reviewer";
  leaving = true;
  const button = event.submitter;
  if (button?.hasAttribute("data-loading")) {
    button.setAttribute("aria-disabled", "true");
    button.parentElement.querySelector(".request-progress").hidden = false;
    // Keep the clicked action in the submitted form before disabling its button.
    form.addEventListener("formdata", () => { button.disabled = true; }, { once: true });
  }
});
