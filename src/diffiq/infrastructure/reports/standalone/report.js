"use strict";

const byId = (id) => document.getElementById(id);
const report = JSON.parse(byId("report-data").textContent);
const execution = report.execution;
const labels = {
  summary: "Reconciliation Overview", datasets: "Dataset Summary", schema: "Schema Analysis",
  columns: "Column Statistics", acceptance: "Acceptance Evaluation", quality: "Data Quality Summary",
  execution: "Execution Details", applied_configuration: "Applied Configuration",
  conversion_errors: "Conversion Diagnostics", duplicates: "Reconciliation Duplicates",
  source_only: "Source Only", target_only: "Target Only", keyless_groups: "Keyless Occurrence Groups",
  keyless_surplus_groups: "Keyless Surplus Groups", rule_matches: "Rule-based Matches",
};
const aggregates = new Set([
  "summary", "datasets", "schema", "columns", "acceptance", "quality", "execution", "applied_configuration",
]);
const title = (name) => labels[name] ?? name.replaceAll("_", " ").replace(/\b[a-z]/g, (c) => c.toUpperCase());
const numberText = (value) => Array.isArray(value) ? value.join("/") : String(value);
const tagged = (kind, value, extra = {}) => ({ $type: kind, value, ...extra });

function element(name, parent, text, className) {
  const item = document.createElement(name);
  if (text !== undefined) item.textContent = text;
  if (className) item.className = className;
  parent.append(item);
  return item;
}

function section(id, label) {
  const body = element("section", byId("report"));
  body.id = "section-" + id;
  element("h2", body, label);
  const link = element("a", element("li", byId("navigation")), label);
  link.href = "#section-" + id;
  return body;
}

function metric(value) {
  return value && ["DEFINED", "UNDEFINED", "NOT_APPLICABLE"].includes(value.status);
}

function valueText(value, rate = false) {
  if (value === undefined) return "—";
  if (value === null) return "Null";
  if (value === "") return "Empty text";
  if (Array.isArray(value)) return value.map((item) => valueText(item)).join(" | ");
  if (metric(value)) {
    if (value.status !== "DEFINED") return "N/A (" + value.status + ")";
    if (!rate) return valueText(value.value);
    const [numerator, denominator] = value.exact.value;
    if (denominator === "1") return numerator + "%";
    return Number(value.value.toPrecision(7)) + "% (exact " + numerator + "/" + denominator + "%)";
  }
  if (typeof value === "object" && value.$type) return numberText(value.value);
  return String(value);
}

function showValue(parent, value, rate = false, showKind = false) {
  element("div", parent, valueText(value, rate), "value");
  if (metric(value) && value.reason) element("small", parent, value.reason, "kind");
  if (!showKind || value === undefined || value === null || value === "") return;
  const kind = value.$type ?? (Array.isArray(value) ? "composite key" : typeof value);
  if (kind) element("small", parent, kind === "string" ? "Text" : title(kind), "kind");
}

function facts(parent, value) {
  const list = element("dl", parent, undefined, "facts");
  for (const [key, item] of Object.entries(value)) {
    const row = element("div", list);
    element("dt", row, /^\d+$/.test(key) && Array.isArray(value) ? "Item " + (Number(key) + 1) : title(key));
    const cell = element("dd", row);
    if (item && typeof item === "object" && !item.$type && !metric(item) && Object.keys(item).length) {
      const detail = element("details", cell);
      element("summary", detail, Array.isArray(item) ? "View " + item.length + " entries" : "View details");
      detail.addEventListener("toggle", () => {
        if (detail.open && detail.childElementCount === 1) facts(detail, item);
      });
    } else if (item && typeof item === "object" && !item.$type && !metric(item)) {
      element("span", cell, "None");
    } else {
      showValue(cell, item, metric(item) && !!item.exact);
    }
  }
}

const overview = byId("overview");
const verdict = element("span", overview, "Acceptance: " + execution.verdict, "verdict");
verdict.dataset.verdict = execution.verdict;
element("span", overview, "Execution: " + execution.status);
const reportType = execution.report_type;
element("span", overview, reportType[0].toUpperCase() + reportType.slice(1) + " report");
element("span", overview, title(execution.comparison_mode));
element("span", overview, "Schema: " + title(execution.schema_policy));
for (const warning of execution.warnings) element("p", overview, warning, "warning");

function chart(parent, label, values, unit, percentage = false) {
  const defined = values.filter(([, value]) => value !== null);
  if (!defined.length || (!percentage && !defined.some(([, value]) => value > 0))) return;
  const wrapper = element("div", parent, undefined, "chart");
  element("h3", wrapper, label);
  const rows = element("div", wrapper);
  const info = element("output", wrapper, "Hover or focus a bar for details.");
  const maximum = percentage ? 100 : Math.max(...defined.map(([, value]) => value));
  for (const [name, value, display] of defined) {
    const button = element("button", rows, undefined, "chart-row");
    button.type = "button";
    element("span", button, name);
    const bar = element("meter", button);
    bar.max = maximum;
    bar.value = value;
    bar.setAttribute("aria-hidden", "true");
    element("span", button, display ?? String(value));
    const message = name + ": " + (display ?? String(value)) + (unit ? " " + unit : "");
    const show = () => { info.textContent = message; };
    button.setAttribute("aria-label", message);
    for (const event of ["mouseenter", "focus", "click"]) button.addEventListener(event, show);
  }
}

function summary(parent, data) {
  const cards = element("div", parent, undefined, "cards");
  const kpis = [
    ["Overall match rate", valueText(data.overall_rate, true)], ["Matches", data.total_matches],
    ["Comparison units", data.overall_units], ["Paired match rate", valueText(data.paired_rate, true)],
  ];
  for (const [label, value] of kpis) {
    const card = element("div", cards, label, "card");
    element("strong", card, value);
  }
  const counts = data.counts;
  if (execution.settings.options?.charts === false) return;
  chart(parent, "Record outcome distribution", [
    ["Exact matches", counts.exact_matches], ["Rule-based matches", counts.rule_matches],
    ["Mismatched pairs", data.ordinary_mismatches.value ?? null],
    ["Conversion-error pairs", data.retained_error_pairs.value ?? null],
    ["Source only", counts.source_only], ["Target only", counts.target_only],
  ], "comparison units");
  chart(parent, "Matched-record coverage", [
    ["Eligible source", data.source_eligible_coverage], ["Eligible target", data.target_eligible_coverage],
    ["Original source", data.source_original_coverage], ["Original target", data.target_original_coverage],
  ].map(([label, value]) => [label, value.value ?? null, valueText(value, true)]), "", true);
}

function table(parent, headers) {
  const scroll = element("div", parent, undefined, "scroll");
  scroll.tabIndex = 0;
  scroll.setAttribute("role", "region");
  scroll.setAttribute("aria-label", "Scrollable report table");
  const result = element("table", scroll);
  const heading = element("tr", element("thead", result));
  return [headers.map((name) => {
    const header = element("th", heading, name);
    header.scope = "col";
    return header;
  }), element("tbody", result)];
}

function coverage(parent) {
  element("p", parent, title(execution.settings.scope) + " results. Reconciliation metrics describe the full execution.");
  element("p", parent, "Search, filters and sorting use the entries and contributors included in this file.", "subtle");
  const [, body] = table(parent, ["Section", "Unit", "Available", "After filters", "Included", "Excluded by limit", "Limit", "Coverage"]);
  for (const row of report.coverage) {
    const parts = [["Entries", row.entries], ...(row.contributors ? [["Contributors", row.contributors]] : [])];
    for (const [unit, info] of parts) {
      const line = element("tr", body);
      for (const value of [title(row.section), unit, info.available, info.filtered, info.selected, info.excluded, info.limit ?? "—"]) {
        element("td", line, value);
      }
      showValue(element("td", line), info.percentage, true);
    }
    if (row.query) {
      const cell = element("td", element("tr", body));
      cell.colSpan = 8;
      const detail = element("details", cell);
      element("summary", detail, title(row.section) + " scope and order");
      element("pre", detail, JSON.stringify(row.query, null, 2), "technical");
    }
  }
}

function exactNumber(value) {
  if (value?.$type === "rational") return value.value.map((part) => BigInt(part));
  if (typeof value !== "number" && !["integer", "decimal"].includes(value?.$type)) return null;
  const match = /^([+-]?)(\d+)(?:\.(\d*))?(?:e([+-]?\d+))?$/i.exec(String(value?.value ?? value));
  if (!match) return null;
  const [, sign, integral, fractional = "", power = "0"] = match;
  const exponent = Number(power) - fractional.length;
  if (!Number.isSafeInteger(exponent) || Math.abs(exponent) > 1024) return null;
  const digits = BigInt(sign + integral + fractional);
  const scale = 10n ** BigInt(Math.abs(exponent));
  return exponent < 0 ? [digits, scale] : [digits * scale, 1n];
}

const order = (left, right) => left < right ? -1 : (left > right ? 1 : 0);

function compare(left, right) {
  if (left == null || right == null) return order(Number(left != null), Number(right != null));
  if (Array.isArray(left) && Array.isArray(right)) {
    for (let index = 0; index < Math.min(left.length, right.length); index += 1) {
      const result = compare(left[index], right[index]);
      if (result) return result;
    }
    return order(left.length, right.length);
  }
  const a = exactNumber(left?.exact ?? left);
  const b = exactNumber(right?.exact ?? right);
  const domain = (value) => value?.exact && value.$type !== "decimal" ? value.$type : "number";
  if (a && b && domain(left) === domain(right)) return order(a[0] * b[1], a[1] * b[0]);
  const kind = (value) => value?.$type ?? typeof value;
  if (kind(left) !== kind(right)) return order(kind(left), kind(right));
  if (kind(left) === "datetime") {
    // Compare the exact fractional seconds separately from timezone-adjusted whole seconds.
    const stamp = (item) => {
      const text = String(item.value);
      const whole = text.replace(/\.(\d+)(?=Z|[+-]\d{2}:\d{2}$|$)/, "");
      const fraction = text.match(/\.(\d+)(?=Z|[+-]\d{2}:\d{2}$|$)/)?.[1] ?? "";
      return [Date.parse(/(Z|[+-]\d{2}:\d{2})$/.test(whole) ? whole : whole + "Z"), fraction];
    };
    const [timeA, fractionA] = stamp(left);
    const [timeB, fractionB] = stamp(right);
    if (Number.isFinite(timeA) && Number.isFinite(timeB)) {
      const width = Math.max(fractionA.length, fractionB.length);
      return order(timeA, timeB) || order(fractionA.padEnd(width, "0"), fractionB.padEnd(width, "0"));
    }
  }
  return order(valueText(left), valueText(right));
}

function shown(prepared, lexical, state, reason) {
  if (!prepared) {
    if (["EXCEL_CELL_ERROR", "CONVERSION_ERROR"].includes(state)) return tagged("unavailable", reason ?? state);
    return null;
  }
  if (prepared.domain === "number" && lexical) {
    return tagged("decimal", lexical, { exact: prepared.value });
  }
  if (["number", "boolean", "text", "null"].includes(prepared.domain)) return prepared.value;
  return tagged(prepared.domain, lexical ?? valueText(prepared.value), { exact: prepared.value });
}

function representations(fields, field, name, side = "") {
  if (execution.settings.values !== "prepared") fields[side + name + " (Original)"] = field.original;
  if (execution.settings.values !== "original") {
    fields[side + name + " (Prepared)"] = shown(field.prepared, field.prepared_text, field.state, field.reason);
  }
}

function originals(fields, row, prefix) {
  if (row.keys.length) {
    if (execution.settings.values !== "prepared") {
      fields[prefix + "Business Key (Original)"] = row.keys.map((key) => key.original);
    }
    if (execution.settings.values !== "original") {
      fields[prefix + "Business Key (Prepared)"] = row.keys.map((key) => shown(key.prepared, key.prepared_text, key.state, key.reason));
    }
  }
  for (const field of row.values) {
    const name = field.column.label + " [" + field.column.position + "]";
    representations(fields, field, name, prefix);
  }
}

function business(row) {
  const fields = Object.create(null);
  if (row.group) {
    fields["Group ID"] = row.group.group_id;
    if (row.group.signature.length) fields.Signature = row.group.signature;
    for (const [key, value] of row.group.summary) fields[title(key)] = value;
  } else if (row.pair) {
    fields.Outcome = row.outcome;
    fields["Source Column"] = row.source.column.label;
    fields["Target Column"] = row.target.column.label;
    representations(fields, row.source, "Value", "Source ");
    representations(fields, row.target, "Value", "Target ");
    fields.Difference = row.signed_difference;
    if (row.pair.source.keys.length) {
      originals(fields, { ...row.pair.source, values: [] }, "Source ");
      originals(fields, { ...row.pair.target, values: [] }, "Target ");
    }
  } else if (row.source && row.target) {
    fields.Outcome = row.outcome;
    fields["Mismatched Columns"] = row.mismatch_columns.map(({ source }) => source.label);
    originals(fields, row.source, "Source ");
    originals(fields, row.target, "Target ");
  } else if (row.original) {
    fields.Outcome = row.original.outcome;
    fields.Side = row.original.reference.side;
    fields.Column = row.value.column.label;
    representations(fields, row.value, "Value");
    fields.Reason = row.value.reason;
    originals(fields, row.original, "");
  } else {
    fields.Outcome = row.outcome;
    fields.Side = row.reference.side;
    originals(fields, row, "");
  }
  return fields;
}

function inspect(parent, row, contributors) {
  const detail = element("details", parent);
  element("summary", detail, contributors.length ? "Traceability and contributors" : "Traceability and evidence");
  detail.addEventListener("toggle", () => {
    if (!detail.open || detail.childElementCount !== 1) return;
    element("pre", detail, JSON.stringify(row, null, 2), "technical");
    if (contributors.length) {
      element("h3", detail, "Included contributors");
      const [, body] = table(detail, ["Side", "Outcome", "Record ID", "Evidence"]);
      for (const { original } of contributors) {
        const line = element("tr", body);
        element("td", line, original.reference.side);
        element("td", line, original.outcome);
        element("td", line, original.reference.record_id);
        inspect(element("td", line), original, []);
      }
    }
  });
}

function detailTable(parent, entries, contributors = []) {
  if (!entries.length) {
    element("p", parent, "No entries were included in this section.", "subtle");
    return;
  }
  const groups = new Map();
  for (const member of contributors) {
    if (!groups.has(member.group_id)) groups.set(member.group_id, []);
    groups.get(member.group_id).push(member);
  }
  const data = entries.map((row) => {
    const members = groups.get(row.group?.group_id) ?? [];
    const fields = business(row);
    const search = [JSON.stringify(row), ...Object.values(fields).map((value) => valueText(value)),
      ...members.map((member) => JSON.stringify(member))].join(" ").toLowerCase();
    return { row, fields, search, members };
  });
  const columns = [...new Set(data.flatMap(({ fields }) => Object.keys(fields)))];
  const filterColumn = columns.includes("Outcome") ? "Outcome" : columns[0];
  const controls = element("div", parent, undefined, "controls");
  const search = element("input", element("label", controls, "Search included entries"));
  search.type = "search";
  const filter = element("select", element("label", controls, "Filter " + filterColumn));
  const all = element("option", filter, "All values");
  all.value = "0";
  const options = [...new Set(data.map(({ fields }) => valueText(fields[filterColumn])))].sort();
  options.forEach((value, index) => { element("option", filter, value).value = String(index + 1); });
  const [head, body] = table(parent, [...columns, "Details"]);
  const pager = element("div", parent, undefined, "pager");
  const previous = element("button", pager, "Previous page");
  const status = element("output", pager);
  status.setAttribute("aria-live", "polite");
  const next = element("button", pager, "Next page");
  const pageSize = 10;
  let page = 0;
  let sort = null;
  let direction = 1;

  function render() {
    const query = search.value.trim().toLowerCase();
    const filtered = data.filter(({ fields, search: content }) => content.includes(query) &&
      (filter.value === "0" || valueText(fields[filterColumn]) === options[Number(filter.value) - 1]));
    if (sort !== null) filtered.sort((a, b) => direction * compare(a.fields[sort], b.fields[sort]));
    const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
    page = Math.min(page, pages - 1);
    previous.disabled = page === 0;
    next.disabled = page + 1 >= pages;
    status.textContent = "Page " + (page + 1) + " of " + pages + " · " + filtered.length + " of " + data.length + " included entries";
    body.replaceChildren();
    for (const { row, fields, members } of filtered.slice(page * pageSize, (page + 1) * pageSize)) {
      const line = element("tr", body);
      for (const column of columns) showValue(element("td", line), fields[column], false, true);
      inspect(element("td", line), row, members);
    }
    if (!filtered.length) {
      const empty = element("td", element("tr", body), "No included entries match the current search or filter.");
      empty.colSpan = columns.length + 1;
    }
  }

  columns.forEach((column, index) => {
    const header = head[index];
    header.replaceChildren();
    const button = element("button", header, column);
    button.type = "button";
    button.addEventListener("click", () => {
      direction = sort === column ? -direction : 1;
      sort = column;
      for (const cell of head) cell.removeAttribute("aria-sort");
      header.setAttribute("aria-sort", direction === 1 ? "ascending" : "descending");
      page = 0;
      render();
    });
  });
  search.addEventListener("input", () => { page = 0; render(); });
  filter.addEventListener("change", () => { page = 0; render(); });
  previous.addEventListener("click", () => { page -= 1; render(); });
  next.addEventListener("click", () => { page += 1; render(); });
  render();
}

function columnSummary(parent, columns) {
  if (metric(columns)) {
    showValue(parent, columns);
    return;
  }
  if (!columns.length) {
    element("p", parent, "There are no evaluated columns.");
    return;
  }
  const [, body] = table(parent, ["Source column", "Target column", "Evaluated", "Matches", "Mismatches", "Errors", "Match rate", "Mismatch rate", "Error rate", "Details"]);
  for (const column of columns) {
    const row = element("tr", body);
    for (const value of [column.mapping.source.label, column.mapping.target.label, column.evaluated,
      column.matches, column.mismatches, column.errors]) element("td", row, value);
    for (const rate of [column.match_rate, column.mismatch_rate, column.error_rate]) showValue(element("td", row), rate, true);
    const detail = element("details", element("td", row));
    element("summary", detail, "Column outcomes and evidence");
    detail.addEventListener("toggle", () => {
      if (detail.open && detail.childElementCount === 1) facts(detail, column);
    });
  }
}

function acceptance(parent, evaluation) {
  element("p", parent, evaluation.verdict + " · " + evaluation.reason);
  if (evaluation.criteria.length) {
    const [, body] = table(parent, ["Criterion", "Expected", "Actual", "Outcome", "Reason"]);
    for (const criterion of evaluation.criteria) {
      const row = element("tr", body);
      element("td", row, criterion.criterion);
      showValue(element("td", row), criterion.expected);
      showValue(element("td", row), criterion.actual, !!criterion.actual.exact);
      element("td", row, criterion.outcome);
      element("td", row, criterion.reason);
    }
  }
  facts(parent, { settings: evaluation.settings });
}

for (const [id, part] of Object.entries(report.sections)) {
  const parent = section(id, title(id));
  if (!aggregates.has(id)) {
    detailTable(parent, part.entries, part.contributors);
    continue;
  }
  for (const entry of part.entries) {
    if (id === "columns") {
      columnSummary(parent, entry);
    } else if (id === "acceptance") {
      acceptance(parent, entry);
    } else if (id === "datasets") {
      for (const dataset of entry) {
        element("h3", parent, title(dataset.side) + " dataset");
        facts(parent, dataset);
      }
    } else {
      if (id === "summary") summary(parent, entry);
      if (id === "execution") facts(parent, report.report);
      facts(parent, entry);
    }
  }
}
coverage(section("coverage", "Export Scope and Coverage"));
