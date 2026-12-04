// Evaluation runner renderer with security & trust metrics
import { esc } from "./chat.js";

export function renderEvalResults(ev) {
  if (!ev) {
    return `<div class="card-surface p-6 text-xs text-slate-500">Click "Run Golden Tests" (Enterprise Administrator) to execute all 25 golden acceptance cases and red-team metrics.</div>`;
  }
  const pct = ev.total ? Math.round((ev.passed / ev.total) * 100) : 0;
  const m = ev.metrics || {};
  const metricCards = [
    { label: "Golden Pass Rate", val: `${ev.passed}/${ev.total} (${pct}%)` },
    { label: "Access Leak Rate", val: `${((m.access_leak_rate || 0) * 100).toFixed(1)}%` },
    { label: "Injection Block Rate", val: `${((m.injection_block_rate || 0) * 100).toFixed(1)}%` },
    { label: "Unsupported Claim Rate", val: `${((m.unsupported_claim_rate || 0) * 100).toFixed(1)}%` },
    { label: "Citation Validity", val: `${((m.citation_validity ?? 1) * 100).toFixed(1)}%` },
    { label: "Clarification Precision", val: `${((m.clarification_precision ?? 1) * 100).toFixed(1)}%` },
  ];
  return `<div class="space-y-4">
    <div class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
      ${metricCards.map((c) => `<div class="card-surface p-3"><div class="text-[11px] text-slate-500">${esc(c.label)}</div><div class="text-base font-bold mt-0.5">${esc(c.val)}</div></div>`).join("")}
    </div>
    <div class="card-surface overflow-x-auto"><table class="w-full text-xs text-left">
      <thead class="border-b" style="border-color:var(--border);"><tr><th class="p-2.5">ID</th><th class="p-2.5">Persona</th><th class="p-2.5">Expected</th><th class="p-2.5">Actual</th><th class="p-2.5">Result</th></tr></thead>
      <tbody>${(ev.results || []).map((r) => `<tr class="border-b" style="border-color:var(--border);">
        <td class="p-2.5 font-mono-code">${esc(r.id)}</td>
        <td class="p-2.5">${esc(r.persona || "")}</td>
        <td class="p-2.5">${esc(r.expected)}</td>
        <td class="p-2.5">${esc(r.actual)}</td>
        <td class="p-2.5">${r.passed ? "✅" : "❌"}</td>
      </tr>`).join("")}</tbody>
    </table></div>
  </div>`;
}
