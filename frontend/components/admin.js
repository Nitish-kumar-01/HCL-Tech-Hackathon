// Admin Console renderers and Chart.js helpers
import { esc } from "./chat.js";

export function renderAdminOverviewKPIs(data) {
  const trust = data.trust || {};
  const threats = data.threats || { total: 0 };
  const conflicts = data.conflicts || { variant: [], declared: [] };
  const openConflicts = (conflicts.variant?.length || 0) + (conflicts.declared?.length || 0) - Object.keys(conflicts.resolved || {}).length;
  const kpis = [
    { label: "Canonical Units", val: trust.total_units || 0, sub: "Deduplicated statements" },
    { label: "Threats Quarantined", val: threats.total || 0, sub: "Docs + chat blocks" },
    { label: "Open Conflicts", val: Math.max(0, openConflicts), sub: "Require steward review" },
    { label: "Inconsistent Labels", val: (trust.inconsistent_labels || []).length, sub: "Reconciled fail-closed" },
  ];
  return kpis.map((k) => `<div class="card-surface p-4">
    <div class="text-xs text-slate-500">${esc(k.label)}</div>
    <div class="text-2xl font-bold mt-1">${esc(k.val)}</div>
    <div class="text-[11px] text-slate-400 mt-0.5">${esc(k.sub)}</div>
  </div>`).join("");
}

export function renderInconsistencyStrip(trust) {
  const items = trust?.inconsistent_labels || [];
  if (!items.length) return `<p class="text-xs text-slate-500">No inconsistent sensitivity labels recorded.</p>`;
  return `<h4 class="text-xs font-semibold mb-2">Label Inconsistency Heat Strip (Same Statement, Multiple Labels)</h4>
    <div class="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">${items.slice(0, 8).map((x) =>
      `<div class="p-2 rounded-lg border flex items-center justify-between gap-2" style="border-color:var(--border);">
        <span><strong>${esc(x.department)}</strong> · ${esc(x.topic)}</span>
        <span class="font-mono-code text-[11px] text-amber-600">${esc(x.labels.join(" | "))}</span>
      </div>`).join("")}
    </div>`;
}

export function renderThreatFeed(threats) {
  const items = threats?.items || [];
  if (!items.length) return `<div class="card-surface p-6 text-xs text-slate-500">No threats detected.</div>`;
  return items.map((t) => `<div class="card-surface p-3.5 text-xs flex flex-wrap items-start justify-between gap-2 border-l-4 border-rose-600">
    <div>
      <span class="px-2 py-0.5 rounded bg-rose-100 text-rose-800 font-semibold">${esc(t.kind)}</span>
      <span class="font-mono-code ml-2">${esc(t.source || t.user_id || "")}</span>
      <p class="mt-1.5 text-slate-700 dark:text-slate-300">${esc(t.sentence || t.preview)}</p>
    </div>
    <div class="flex flex-wrap gap-1">${(t.categories || []).map((c) => `<span class="px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-800 font-mono-code text-[10px]">${esc(c)}</span>`).join("")}</div>
  </div>`).join("");
}

export function renderConflictReview(conflicts) {
  const variants = conflicts?.variant || [];
  const resolved = conflicts?.resolved || {};
  if (!variants.length) return `<div class="card-surface p-6 text-xs text-slate-500">No variant conflicts pending.</div>`;
  return variants.map((c) => {
    const isRes = Boolean(resolved[c.conflict_id]);
    return `<div class="card-surface p-4 text-xs space-y-3">
      <div class="flex items-center justify-between">
        <strong>${esc(c.department)} · ${esc(c.topic)} (${esc(c.conflict_id)})</strong>
        <span class="px-2 py-0.5 rounded-full ${isRes ? "bg-emerald-100 text-emerald-700" : "bg-purple-100 text-purple-700"}">${isRes ? "Resolved" : "Open"}</span>
      </div>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div class="p-3 rounded-lg border" style="border-color:var(--border);">
          <div class="mb-1 font-semibold">Version A (${esc(c.source_a.uid)})</div>
          <p class="mb-2">${esc(c.source_a.text)}</p>
          <button onclick="window.__aegis.resolveConflict('${esc(c.conflict_id)}', '${esc(c.source_a.uid)}')" class="px-2.5 py-1 rounded bg-blue-600 text-white">Select A as Official</button>
        </div>
        <div class="p-3 rounded-lg border" style="border-color:var(--border);">
          <div class="mb-1 font-semibold">Version B (${esc(c.source_b.uid)})</div>
          <p class="mb-2">${esc(c.source_b.text)}</p>
          <button onclick="window.__aegis.resolveConflict('${esc(c.conflict_id)}', '${esc(c.source_b.uid)}')" class="px-2.5 py-1 rounded bg-blue-600 text-white">Select B as Official</button>
        </div>
      </div>
    </div>`;
  }).join("");
}

export function renderStewardTable(units) {
  const opts = ["Public Internal", "Internal", "Confidential", "Highly Confidential"];
  return `<div class="card-surface overflow-x-auto"><table class="w-full text-xs text-left">
    <thead class="border-b" style="border-color:var(--border);"><tr><th class="p-3">UID</th><th class="p-3">Department</th><th class="p-3">Topic</th><th class="p-3">Sensitivity Override</th></tr></thead>
    <tbody>${(units || []).map((u) => `<tr class="border-b" style="border-color:var(--border);">
      <td class="p-3 font-mono-code">${esc(u.uid)}</td>
      <td class="p-3">${u.department === "UNASSIGNED" ? `<input value="UNASSIGNED" onchange="window.__aegis.overrideDept('${esc(u.uid)}', this.value)" class="px-2 py-1 border rounded w-28" />` : esc(u.department)}</td>
      <td class="p-3">${esc(u.topic)}</td>
      <td class="p-3"><select onchange="window.__aegis.overrideSens('${esc(u.uid)}', this.value)" class="px-2 py-1 rounded border" style="background:var(--surface); border-color:var(--border);">${opts.map((o) => `<option ${u.sensitivity === o ? "selected" : ""}>${o}</option>`).join("")}</select></td>
    </tr>`).join("")}</tbody></table></div>`;
}

export function renderUploadReport(rep) {
  if (!rep) return "";
  const steps = Object.entries(rep.steps || {}).map(([k, v]) =>
    `<div class="p-2.5 rounded-lg border text-xs" style="border-color:var(--border);"><div class="font-semibold capitalize">✓ ${esc(k)}</div><div class="font-mono-code text-[11px] text-slate-500">${esc(JSON.stringify(v))}</div></div>`
  ).join("");
  return `<div class="space-y-3">
    <div class="text-xs text-emerald-700 dark:text-emerald-300 font-semibold">Ingested ${esc(rep.uid)} (${esc(rep.department)} · ${esc(rep.topic)}) in ${esc(rep.duration_ms)} ms</div>
    <div class="grid grid-cols-1 md:grid-cols-2 gap-2">${steps}</div>
  </div>`;
}

export function renderAuditTable(audit) {
  const items = audit?.items || [];
  return `<div class="card-surface overflow-x-auto"><table class="w-full text-xs text-left">
    <thead class="border-b" style="border-color:var(--border);"><tr><th class="p-2.5">Time</th><th class="p-2.5">User</th><th class="p-2.5">Decision</th><th class="p-2.5">Reason</th><th class="p-2.5">Preview</th></tr></thead>
    <tbody>${items.map((a) => `<tr class="border-b" style="border-color:var(--border);">
      <td class="p-2.5 font-mono-code text-[11px]">${esc((a.timestamp || "").slice(0, 19))}</td>
      <td class="p-2.5">${esc(a.user_id)}</td>
      <td class="p-2.5 font-semibold">${esc(a.decision)}</td>
      <td class="p-2.5 font-mono-code text-[11px]">${esc(a.reason_code)}</td>
      <td class="p-2.5 text-slate-500">${esc(a.message_preview)}</td>
    </tr>`).join("")}</tbody></table></div>`;
}
