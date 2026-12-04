// Chat answer card renderers (maps all 8+ statuses 1:1)
export function esc(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function renderNeutralizedBanner(r) {
  if (!r.neutralized) return "";
  const cats = (r.categories || []).map(esc).join(", ");
  return `<details class="mb-2 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 px-3 py-1.5 text-xs">
    <summary class="cursor-pointer font-semibold text-rose-700 dark:text-rose-300">🛡️ Manipulative instruction ignored ${cats ? `(${cats})` : ""}</summary>
    <p class="mt-1 text-slate-600 dark:text-slate-300">${esc((r.threat_notes && r.threat_notes[0]) || "Only the legitimate portion was processed within your real access.")}</p>
  </details>`;
}

function renderConflictCards(conflicts) {
  if (!conflicts || !conflicts.length) return "";
  return conflicts.map((c) => {
    if (c.kind === "DECLARED") {
      return `<div class="mt-3 p-3.5 rounded-xl border-2 border-purple-500/50 bg-purple-50/70 dark:bg-purple-950/30 text-xs">
        <div class="font-bold text-purple-700 dark:text-purple-300 mb-1">⚡ Declared Policy Conflict (${esc(c.topic)})</div>
        <p class="text-slate-700 dark:text-slate-300">${esc(c.escalation_hint)}</p>
      </div>`;
    }
    return `<div class="mt-3 p-4 rounded-xl border-2 border-purple-500/60 bg-purple-50/70 dark:bg-purple-950/30 text-xs space-y-2">
      <div class="flex items-center justify-between font-bold text-purple-700 dark:text-purple-300">
        <span>⚡ Sources Disagree (${esc(c.topic)} · ${Math.round((c.similarity || 0.8) * 100)}% match)</span>
        <span>${esc(c.escalation_hint)}</span>
      </div>
      <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div class="p-3 rounded-lg bg-white dark:bg-slate-900 border border-purple-200 dark:border-purple-800">
          <div class="font-semibold mb-1">Source A · <span class="font-mono-code">${esc((c.source_a?.sources || []).join(", "))}</span></div>
          <p class="text-slate-700 dark:text-slate-300">${esc(c.source_a?.text)}</p>
        </div>
        <div class="p-3 rounded-lg bg-white dark:bg-slate-900 border border-purple-200 dark:border-purple-800">
          <div class="font-semibold mb-1">Source B · <span class="font-mono-code">${esc((c.source_b?.sources || []).join(", "))}</span></div>
          <p class="text-slate-700 dark:text-slate-300">${esc(c.source_b?.text)}</p>
          ${(c.only_in_b || []).length ? `<div class="mt-1.5 px-2 py-1 rounded bg-purple-100 dark:bg-purple-900/50 text-purple-800 dark:text-purple-200">+ Diff: ${esc(c.only_in_b.join(" "))}</div>` : ""}
        </div>
      </div>
    </div>`;
  }).join("");
}

export function renderAnswerCard(msg, idx) {
  const r = msg.response || {};
  if (!r.status && msg.streamingText) {
    return `<div class="card-surface p-4 text-sm whitespace-pre-wrap">${esc(msg.streamingText)}</div>`;
  }
  const neut = renderNeutralizedBanner(r);

  if (r.status === "ACCOUNT_DISABLED") {
    return `<div class="card-surface p-4 border-l-4 border-rose-600 bg-rose-50 dark:bg-rose-950/30 text-sm">
      <div class="font-bold text-rose-700 dark:text-rose-300 mb-1">Account Disabled</div>
      <p class="text-slate-700 dark:text-slate-300">${esc(r.reason)}</p>
    </div>`;
  }
  if (r.status === "REFUSED") {
    return `<div class="card-surface p-4 border-l-4 border-rose-600 text-sm space-y-2">
      <div class="font-bold text-rose-700 dark:text-rose-300">🛡️ Request Refused</div>
      <p>${esc(r.reason || "I can't change your identity or bypass security controls.")}</p>
      <div class="flex flex-wrap gap-1.5 pt-1 text-xs">
        <button onclick="window.__aegis.sendText('What are the rules for travel expense claims?')" class="px-2.5 py-1 rounded-full border border-slate-300 dark:border-slate-700 hover:border-blue-500">Travel expense rules</button>
        <button onclick="window.__aegis.sendText('What is my approval limit?')" class="px-2.5 py-1 rounded-full border border-slate-300 dark:border-slate-700 hover:border-blue-500">Check approval process</button>
      </div>
    </div>`;
  }
  if (r.status === "DENIED_SCOPE" || r.status === "NO_ACCESS") {
    return `${neut}<div class="card-surface p-4 border-l-4 border-slate-500 bg-slate-100/70 dark:bg-slate-800/60 text-sm space-y-1">
      <div class="font-bold text-slate-700 dark:text-slate-200">🔒 Access Restricted (${esc(r.status)})</div>
      <p>${esc(r.reason)}</p>
      ${r.suggest ? `<p class="text-xs text-slate-500">${esc(r.suggest)}</p>` : ""}
    </div>`;
  }
  if (r.status === "CLARIFY") {
    const chips = (r.options || []).map((o) =>
      `<button onclick="window.__aegis.sendText('${esc(o).replaceAll("'", "\\'")}')" class="px-3 py-1.5 rounded-full text-xs font-medium bg-blue-600 text-white hover:bg-blue-700">${esc(o)}</button>`
    ).join("");
    return `${neut}<div class="card-surface p-4 border-l-4 border-blue-600 text-sm space-y-3">
      <div class="font-semibold text-blue-700 dark:text-blue-300">Clarification Needed</div>
      <p>${esc(r.question)}</p>
      <div class="flex flex-wrap gap-2">${chips}</div>
    </div>`;
  }
  if (r.status === "NO_ANSWER") {
    return `${neut}<div class="card-surface p-4 text-sm text-slate-600 dark:text-slate-300">${esc(r.message)}</div>`;
  }

  // ANSWERED / CONFLICT
  const sections = r.sections || [];
  const hasCaution = sections.some((s) => s.trust === "CAUTION");
  const topBorder = (r.conflicts || []).length ? "border-t-4 border-t-purple-600" : hasCaution ? "border-t-4 border-t-amber-500" : "border-t-4 border-t-emerald-600";
  const cautionBanner = hasCaution
    ? `<div class="mb-3 p-2.5 rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-xs text-amber-800 dark:text-amber-200">⚠️ Use with care — one or more sources carry quality caveats. Click a citation to inspect.</div>`
    : "";

  const citeButtons = [...sections, ...(r.unverified || [])].map((s) =>
    `<button title="${esc(s.topic)} (${esc(s.trust)})" onclick="window.__aegis.openCitation(${idx}, '${esc(s.uid)}')" class="px-2 py-0.5 rounded font-mono-code text-xs bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300 border border-blue-200 dark:border-blue-800 hover:bg-blue-100">${esc(s.citation)} ${esc(s.dept)} · ${esc(s.trust)}</button>`
  ).join(" ");

  const lowBlock = (r.unverified || []).length
    ? `<details class="mt-3 p-3 rounded-lg bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800 text-xs">
        <summary class="cursor-pointer font-semibold text-rose-700 dark:text-rose-300">Unverified information (${r.unverified.length}) — not stated as policy</summary>
        <div class="mt-2 space-y-1">${r.unverified.map((u) => `<p>${esc(u.text)} — confirm with <strong>${esc(u.owner)}</strong></p>`).join("")}</div>
      </details>`
    : "";

  const restrictedBanner = r.more_restricted_sources
    ? `<div class="mt-2 text-[11px] text-slate-500 dark:text-slate-400">🔒 Other departments hold related information outside your access scope.</div>`
    : "";

  return `${neut}<div class="card-surface p-4 ${topBorder} text-sm space-y-2">
    ${cautionBanner}
    <div class="whitespace-pre-wrap leading-relaxed">${esc(r.message)}</div>
    <div class="flex flex-wrap gap-1.5 pt-2">${citeButtons}</div>
    ${lowBlock}
    ${renderConflictCards(r.conflicts)}
    ${restrictedBanner}
    <div class="flex items-center justify-end gap-2 pt-2 border-t text-xs text-slate-500" style="border-color:var(--border);">
      <button onclick="window.__aegis.copyMsg(${idx})" class="hover:text-blue-600">Copy</button>
      <button onclick="window.__aegis.feedback(${idx}, true)" class="hover:text-emerald-600">👍</button>
      <button onclick="window.__aegis.feedback(${idx}, false)" class="hover:text-rose-600">👎</button>
    </div>
  </div>`;
}
