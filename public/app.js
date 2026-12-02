const form = document.querySelector("#audit-form");
const targetInput = document.querySelector("#target-url");
const scanButton = document.querySelector("#scan-button");
const exampleButton = document.querySelector("#example-button");
const message = document.querySelector("#message");
const reportSection = document.querySelector("#report");
const exportDialog = document.querySelector("#export-dialog");
const markdownReport = document.querySelector("#markdown-report");
const copyStatus = document.querySelector("#copy-status");
const findings = document.querySelector("#findings");
const filters = [...document.querySelectorAll("[data-filter]")];
const severity = { issue: 0, warning: 1, healthy: 2 };
const statusLabel = { issue: "Issue", warning: "Warning", healthy: "Healthy" };
let currentReport;
let activeFilter = "all";

function displayMessage(text, error = false) {
  message.textContent = text;
  message.classList.toggle("error", error);
}

function textElement(tag, className, text) {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

function renderFindings() {
  const selected = currentReport.checks
    .filter((row) => activeFilter === "all" || row.status === activeFilter)
    .sort((a, b) => severity[a.status] - severity[b.status]);
  const rows = selected.map((row) => {
    const item = document.createElement("li");
    item.className = "finding";
    const description = document.createElement("div");
    const title = document.createElement("div");
    title.className = "finding-title";
    const url = new URL(row.url);
    title.append(
      textElement("span", "finding-kind", row.kind),
      textElement("span", "finding-url", url.pathname + url.search)
    );
    let evidence = row.detail;
    if (row.finalUrl && row.finalUrl !== row.url) {
      evidence += ` → ${row.finalUrl}`;
    }
    description.append(title, textElement("p", "finding-detail", evidence));
    item.append(
      textElement("span", `finding-status ${row.status}`, statusLabel[row.status]),
      description,
      textElement("span", "finding-code", row.code ? `HTTP ${row.code}` : "")
    );
    return item;
  });
  findings.replaceChildren(...(rows.length ? rows : [textElement("li", "empty", "No findings in this filter.")]));
}

function setFilter(filter) {
  activeFilter = filter;
  filters.forEach((button) => button.setAttribute("aria-pressed", String(button.dataset.filter === filter)));
  renderFindings();
}

function showReport(report) {
  currentReport = report;
  document.querySelector("#report-heading").textContent = report.example ? "Example report" : "Audit report";
  document.querySelector("#report-url").textContent = report.finalUrl;
  for (const [name, count] of Object.entries(report.counts)) {
    document.querySelector(`#count-${name}`).textContent = count;
  }
  let coverage = "Checks the page title, missing image sources and up to 30 unique same-site URLs from the initial HTML.";
  if (report.skipped.external > 0 || report.skipped.overLimit > 0) {
    coverage += ` Skipped ${report.skipped.external} external references and ${report.skipped.overLimit} beyond the limit.`;
  }
  document.querySelector("#coverage").textContent = coverage;
  setFilter("all");
  reportSection.hidden = false;
}

async function requestReport(url) {
  const isExample = url === undefined;
  scanButton.disabled = true;
  exampleButton.disabled = true;
  reportSection.setAttribute("aria-busy", "true");
  const timeout = AbortSignal.timeout(65000);
  displayMessage(isExample ? "Loading example report…" : "Checking page title, links and images…");
  try {
    const response = isExample
      ? await fetch("/api/example", { signal: timeout })
      : await fetch("/api/audit", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url }),
          signal: timeout,
        });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "The audit could not be completed.");
    showReport(result);
    const count = result.counts.checked;
    displayMessage(isExample ? "Showing results from a fictional shop." : `Audit finished. ${count} ${count === 1 ? "check" : "checks"} completed.`);
  } catch (error) {
    const fallback = error.name === "TimeoutError"
      ? "The audit timed out. Try again with a different page."
      : (error instanceof TypeError || error instanceof SyntaxError ? "Could not reach GhostCheck. Try again." : error.message);
    displayMessage(fallback + (currentReport ? " The previous report is still shown below." : ""), true);
  } finally {
    scanButton.disabled = false;
    exampleButton.disabled = false;
    reportSection.removeAttribute("aria-busy");
  }
}

function markdownText(value) {
  return String(value).replace(/[\r\n]+/g, " ").replace(/[\\`*_{}\[\]()<>|#]/g, "\\$&");
}

function formatReport() {
  const { checks, counts, finalUrl, example, skipped, url } = currentReport;
  const lines = [
    `# GhostCheck ${example ? "example" : "audit"} report`, "",
    `Requested page — ${markdownText(url)}`,
    `Final page — ${markdownText(finalUrl)}`, "",
    `${counts.checked} checks · ${counts.issues} issues · ${counts.warnings} warnings · ${counts.healthy} healthy`, "",
    "| Status | Type | URL | HTTP | Evidence |",
    "| --- | --- | --- | --- | --- |",
  ];
  for (const row of [...checks].sort((a, b) => severity[a.status] - severity[b.status])) {
    const evidence = row.finalUrl && row.finalUrl !== row.url ? `${row.detail} → ${row.finalUrl}` : row.detail;
    lines.push(`| ${statusLabel[row.status]} | ${row.kind} | ${markdownText(row.url)} | ${row.code ?? "—"} | ${markdownText(evidence)} |`);
  }
  lines.push("", `Skipped ${skipped.external} external references and ${skipped.overLimit} beyond the 30-resource limit.`, "");
  return lines.join("\n");
}

function downloadReport() {
  const objectUrl = URL.createObjectURL(new Blob([markdownReport.value], { type: "text/markdown;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = "ghostcheck-report.md";
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  if (!targetInput.value.trim()) {
    displayMessage("Enter a webpage URL.", true);
    targetInput.focus();
    return;
  }
  void requestReport(targetInput.value.trim());
});
exampleButton.addEventListener("click", () => void requestReport());
filters.forEach((button) => button.addEventListener("click", () => setFilter(button.dataset.filter)));
document.querySelector("#download").addEventListener("click", () => {
  markdownReport.value = formatReport();
  copyStatus.textContent = "";
  exportDialog.showModal();
});
document.querySelector("#download-report").addEventListener("click", downloadReport);
document.querySelector("#copy-report").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(markdownReport.value);
    copyStatus.textContent = "Report copied.";
  } catch {
    markdownReport.focus();
    markdownReport.select();
    copyStatus.textContent = "Copy the selected text with your keyboard.";
  }
});
void requestReport();
