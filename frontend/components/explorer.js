// Knowledge Explorer filtering helpers
export function filterKnowledgeUnits(units, filters) {
  const q = (filters.q || "").trim().toLowerCase();
  return (units || []).filter((u) => {
    if (filters.dept && u.department !== filters.dept) return false;
    if (filters.tier && u.trust_tier !== filters.tier) return false;
    if (filters.sens && u.sensitivity !== filters.sens) return false;
    if (q && !(u.text.toLowerCase().includes(q) || u.topic.toLowerCase().includes(q) || u.uid.toLowerCase().includes(q))) {
      return false;
    }
    return true;
  });
}
