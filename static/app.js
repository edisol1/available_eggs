// Available Eggs: form handling + entries grid. No framework, no build step.
(() => {
  "use strict";

  const RULES = JSON.parse(document.getElementById("validation-rules").textContent);
  const FIELDS = RULES.fields;
  const PATTERNS = Object.fromEntries(
    Object.entries(RULES.patterns).map(([name, source]) => [name, new RegExp(source)])
  );

  const form = document.getElementById("entry-form");
  const submitButton = document.getElementById("submit-button");
  const statusBox = document.getElementById("form-status");
  const summary = document.getElementById("error-summary");
  const errorList = document.getElementById("error-list");
  const tbody = document.getElementById("entries-body");
  const countBadge = document.getElementById("entry-count");
  const filterInput = document.getElementById("filter");

  // ---------------------------------------------------------------- validation
  // Mirrors validation.py using the same rules and messages (sent from the server).
  // This is only for instant feedback; the server always re-validates.

  function checkField(rule, raw) {
    const text = (raw ?? "").trim();
    const msgs = rule.messages;
    if (text === "") return rule.required ? msgs.required : null;
    if (rule.max_length && text.length > rule.max_length) return msgs.too_long;

    switch (rule.kind) {
      case "text":
        return null;
      case "email":
        return PATTERNS.email.test(text) ? null : msgs.invalid;
      case "phone": {
        const digits = text.replace(/[^0-9]/g, "").length;
        const ok = PATTERNS.phone.test(text) && digits >= rule.min_digits && digits <= rule.max_digits;
        return ok ? null : msgs.invalid;
      }
      case "location":
        if (PATTERNS.zip_like.test(text)) return PATTERNS.zip.test(text) ? null : msgs.invalid;
        return text.length >= 2 ? null : msgs.too_short;
      case "choice":
        return Object.prototype.hasOwnProperty.call(rule.choices, text) ? null : msgs.invalid;
      case "number": {
        const cleaned = text.replace(/[\s$]/g, "");
        if (!PATTERNS.number.test(cleaned)) return msgs.invalid;
        const numberText = cleaned.replace(/,/g, "");
        const value = Number(numberText);
        if ("min_exclusive" in rule && value <= rule.min_exclusive) return msgs.min;
        if ("min" in rule && value < rule.min) return msgs.min;
        if ("max" in rule && value > rule.max) return msgs.max;
        if ("decimals" in rule && numberText.includes(".") && numberText.split(".")[1].length > rule.decimals) {
          return msgs.decimals;
        }
        return null;
      }
      case "date": {
        if (!PATTERNS.date.test(text)) return msgs.invalid;
        const [y, m, d] = text.split("-").map(Number);
        const parsed = new Date(Date.UTC(y, m - 1, d));
        const real = parsed.getUTCFullYear() === y && parsed.getUTCMonth() === m - 1 && parsed.getUTCDate() === d;
        return real ? null : msgs.invalid;
      }
      default:
        return null;
    }
  }

  function validate(values) {
    const errors = {};
    for (const [name, rule] of Object.entries(FIELDS)) {
      const error = checkField(rule, values[name]);
      if (error) errors[name] = error;
    }
    for (const [name, rule] of Object.entries(FIELDS)) {
      const other = rule.not_before;
      if (other && !errors[name] && !errors[other] && values[name] && values[other] && values[name] < values[other]) {
        errors[name] = rule.messages.before_start;
      }
    }
    return errors;
  }

  // ------------------------------------------------------------ error display

  function clearErrors() {
    summary.hidden = true;
    errorList.replaceChildren();
    for (const name of Object.keys(FIELDS)) {
      const input = form.elements[name];
      if (input) input.removeAttribute("aria-invalid");
      const slot = document.getElementById(`${name}-error`);
      if (slot) slot.textContent = "";
    }
  }

  function showErrors(errors, generalMessage) {
    clearErrors();
    const names = Object.keys(FIELDS).filter((name) => errors[name]);
    for (const name of names) {
      form.elements[name].setAttribute("aria-invalid", "true");
      document.getElementById(`${name}-error`).textContent = errors[name];

      const link = document.createElement("a");
      link.href = `#${name}`;
      link.textContent = errors[name];
      link.addEventListener("click", (event) => {
        event.preventDefault();
        form.elements[name].focus();
      });
      const item = document.createElement("li");
      item.append(link);
      errorList.append(item);
    }
    if (generalMessage) {
      const item = document.createElement("li");
      item.textContent = generalMessage;
      errorList.append(item);
    }
    summary.hidden = false;
    summary.focus(); // moves screen readers + keyboard users straight to the problems
  }

  function setStatus(message, kind) {
    statusBox.textContent = message;
    statusBox.className = `status${kind ? ` status--${kind}` : ""}`;
  }

  // Re-check a field when the user leaves it, but only if it was already flagged,
  // so people aren't scolded while still typing.
  form.addEventListener("focusout", (event) => {
    const name = event.target.name;
    if (!FIELDS[name] || event.target.getAttribute("aria-invalid") !== "true") return;
    const error = checkField(FIELDS[name], event.target.value);
    if (!error) {
      event.target.removeAttribute("aria-invalid");
      document.getElementById(`${name}-error`).textContent = "";
    }
  });

  // ------------------------------------------------------------------- submit

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    setStatus("");
    const values = Object.fromEntries(new FormData(form));

    const clientErrors = validate(values);
    if (Object.keys(clientErrors).length) {
      showErrors(clientErrors);
      return;
    }

    clearErrors();
    submitButton.disabled = true;
    submitButton.textContent = "Saving…";
    try {
      const response = await fetch(form.action, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(values),
      });
      const body = await response.json().catch(() => ({}));

      if (response.ok && body.id) {
        form.reset();
        setStatus(`Saved! Entry ${body.id} was added to the table below.`, "success");
        await loadEntries(body.id);
      } else if (body.errors) {
        showErrors(body.errors); // server-side rule the browser didn't catch
      } else {
        showErrors({}, body.error || `The server answered with an unexpected error (${response.status}).`);
      }
    } catch (err) {
      showErrors({}, "Couldn't reach the server. Check that the app is still running, then try again.");
    } finally {
      submitButton.disabled = false;
      submitButton.textContent = "Save entry";
    }
  });

  form.addEventListener("reset", () => {
    clearErrors();
    setStatus("");
  });

  // --------------------------------------------------------------------- grid

  const money = new Intl.NumberFormat(undefined, { style: "currency", currency: "USD" });
  const number = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
  const day = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeZone: "UTC" });
  const stamp = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

  const label = (field, code) => FIELDS[field].choices[code] ?? code;
  const dateOnly = (iso) => (iso ? day.format(new Date(`${iso}T00:00:00Z`)) : "");

  // One entry per column, in the same order as the <th> headers.
  const COLUMNS = [
    { get: (e) => e.farm_name, cls: "strong" },
    { get: (e) => e.contact_name },
    { get: (e) => e.phone },
    { get: (e) => e.email },
    { get: (e) => e.location },
    { get: (e) => label("egg_type", e.egg_type) },
    { get: (e) => label("size", e.size) },
    { get: (e) => label("grade", e.grade) },
    { get: (e) => label("pack", e.pack) },
    { get: (e) => `${number.format(e.quantity_value)} ${label("quantity_unit", e.quantity_unit)}`, cls: "num" },
    { get: (e) => (e.price_per_dozen == null ? "" : money.format(e.price_per_dozen)), cls: "num" },
    { get: (e) => dateOnly(e.available_start) },
    { get: (e) => dateOnly(e.available_end) },
    { get: (e) => e.notes, cls: "notes" },
    { get: (e) => stamp.format(new Date(e.created_at)) },
  ];

  function messageRow(text, withRetry) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = COLUMNS.length;
    cell.className = "table-message";
    cell.textContent = text;
    if (withRetry) {
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "button button--secondary button--small";
      retry.textContent = "Retry";
      retry.addEventListener("click", () => loadEntries());
      cell.append(" ", retry);
    }
    row.append(cell);
    return row;
  }

  function renderEntries(entries, highlightId) {
    const rows = entries
      .slice()
      .reverse() // newest first
      .map((entry) => {
        const row = document.createElement("tr");
        row.dataset.id = entry.id;
        if (entry.id === highlightId) row.classList.add("is-new");
        for (const column of COLUMNS) {
          const cell = document.createElement("td");
          const value = column.get(entry);
          cell.textContent = value || "—"; // textContent: user data is never parsed as HTML
          if (!value) cell.classList.add("empty");
          if (column.cls) cell.classList.add(column.cls);
          row.append(cell);
        }
        return row;
      });

    tbody.replaceChildren(
      ...(rows.length ? rows : [messageRow("No entries yet. Submit the form above to add the first one.")])
    );
    applyFilter();
  }

  async function loadEntries(highlightId) {
    try {
      const response = await fetch("/entries", { headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      renderEntries(await response.json(), highlightId);
    } catch (err) {
      tbody.replaceChildren(messageRow("Couldn't load entries.", true));
      countBadge.textContent = "";
    }
  }

  function applyFilter() {
    const query = filterInput.value.trim().toLowerCase();
    const rows = [...tbody.querySelectorAll("tr[data-id]")];
    let shown = 0;
    for (const row of rows) {
      const match = !query || row.textContent.toLowerCase().includes(query);
      row.hidden = !match;
      if (match) shown += 1;
    }
    countBadge.textContent = query ? `(${shown} of ${rows.length})` : `(${rows.length})`;
    tbody.querySelector(".no-match")?.remove();
    if (rows.length && !shown) {
      const row = messageRow(`No entries match “${filterInput.value.trim()}”.`);
      row.classList.add("no-match");
      tbody.append(row);
    }
  }

  filterInput.addEventListener("input", applyFilter);
  loadEntries();
})();
