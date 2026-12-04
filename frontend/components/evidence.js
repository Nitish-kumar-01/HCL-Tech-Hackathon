// Evidence & Trust Drawer renderer
import { esc } from "./chat.js";

export function sensClass(label) {
  if (label === "Public Internal") return "sens-public";
  if (label === "Internal") return "sens-internal";
  if (label === "Confidential") return "sens-confidential";
  return "sens-high";
}

export function tierBadge(tier) {
  if (tier === "VERIFIED") return "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300";
  if (tier === "CAUTION") return "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300";
  return "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300";
}

export function renderEvidence(ev) {
  if (!ev) return "";
  const pct = Math.round((ev.trust_score ?? 0.6) * 100);
  const barColor = pct >= 80 ? "bg-emerald-600" : pct >= 45 ? "bg-amber-500" : "bg-rose-600";
  const reasons = (ev.caveats || ev.trust_reasons || []);
  const occs = (ev.occurrences || []);

  return `<div class="space-y-4 text-xs">
    <div>
      <div class="flex items-center justify-between gap-2 mb-1">
        <span class="font-semibold text-blue-600">${esc(ev.dept || ev.department)} · ${esc(ev.topic)}</span>
        <span class="px-2 py-0.5 rounded font-medium ${sensClass(ev.sensitivity)}">${esc(ev.sensitivity)}</span>
      </div>
      <div class="font-mono-code text-[11px] text-slate-500">UID: ${esc(ev.uid)}</div>
    </div>

    <div class="p-3 rounded-xl border" style="background:var(--surface); border-color:var(--border);">
      <div class="flex items-center justify-between mb-1.5">
        <span class="font-semibold">Trust Meter</span>
        <span class="px-2 py-0.5 rounded-full font-semibold ${tierBadge(ev.trust || ev.trust_tier)}">${esc(ev.trust || ev.trust_tier)} (${pct}/100)</span>
      </div>
      <div class="w-full h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
        <div class="h-full ${barColor}" style="width:${pct}%"></div>
      </div>
      ${reasons.length ? `<div class="flex flex-wrap gap-1 mt-2">${reasons.map((r) => `<span class="px-2 py-0.5 rounded bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-200 text-[10px]">${esc(r)}</span>`).join("")}</div>` : `<div class="mt-2 text-[11px] text-emerald-600">No quality defects detected.</div>`}
    </div>

    <div class="p-3 rounded-xl border space-y-1" style="background:var(--surface); border-color:var(--border);">
      <div><strong>Record owner:</strong> ${esc(ev.owner || "Not recorded")}</div>
      <div><strong>Review cycle:</strong> ${esc(ev.review_cycle || "Not specified")}</div>
      <div><strong>Statement:</strong> <p class="mt-1 text-slate-600 dark:text-slate-300 leading-relaxed">${esc(ev.text)}</p></div>
    </div>

    <div>
      <div class="font-semibold mb-1.5">Occurrences (${occs.length})</div>
      <div class="space-y-1.5">
        ${occs.map((o) => `<div class="p-2 rounded-lg border font-mono-code text-[11px]" style="background:var(--surface); border-color:var(--border);">
          <div>${esc(o.source)} · ${esc(o.doc_type)}</div>
          <div class="text-slate-500 truncate">${esc(o.title)}</div>
        </div>`).join("")}
      </div>
    </div>
  </div>`;
}
