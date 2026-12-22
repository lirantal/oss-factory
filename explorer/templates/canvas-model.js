// The delivery graph owns node IDs and ordered visits. The two projections
// group the same nodes without inventing additional execution transitions.
window.factoryCanvas = (() => {
  function initialMode(params) {
    const mode = params.get("mode");
    if (["phases", "full", "map"].includes(mode)) return mode;
    if (mode === "swim" && params.get("experimental") === "1") return "swim";
    return ["node", "section", "layers", "path", "group"].some(k => params.has(k)) ||
      mode === "swim" ? "full" : "phases";
  }

  function model(snapshot, id, graph) {
    const plan = window.phasePlan(snapshot, id);
    const { W, groups } = plan;
    const workers = W.map(w => graph.nodes.find(n => !n.triggerEntry && n.workflow?.id === w.id));
    if (workers.some(n => !n)) throw new Error("Missing graph workflow for " + id);
    const owner = i => groups.findIndex(group => group.includes(i));
    const direct = new Map(workers.map((n, i) => [n.id, i]));
    // Prefer the producing workflow for evidence, stop and decision nodes.
    // Entry events precede intake. Parallel tracks are summarized separately.
    const nearest = new Map(direct);
    const layers = [
      ["ci", "ci", "Repository CI", plan.issue ? "create" : direct.has("verifyCI") ? "verifyCI" : "mergeVerify"],
      ["governance", "rules", "GitHub governance", "review"],
      ["post", "landed", "After merge", workers.at(-1).id],
    ].map(([key,id,label,anchor]) => {
      const ids = graph.nodes.filter(n => n.track === key).map(n => n.id);
      const index = direct.get(anchor);
      for (const node of ids) nearest.set(node,index);
      return { id, label, ids, phase:owner(index) };
    }).filter(layer => layer.ids.length);
    for (const n of graph.nodes) {
      if (n.trigger || n.triggerEntry) nearest.set(n.id, 0);
    }
    for (let pass = 0; pass < graph.nodes.length; pass++) {
      const before = new Map(nearest);
      for (const {from, to} of graph.edges) {
        if (before.has(from) && !nearest.has(to)) nearest.set(to, before.get(from));
      }
      if (nearest.size === before.size) break;
    }
    const station = node => nearest.get(node) ?? 0;
    const visits = sequence => {
      const numbers = W.map(() => []);
      const route = [];
      sequence.forEach((node, i) => {
        const index = direct.get(node);
        if (index === undefined) return;
        numbers[index].push(i + 1);
        route.push(index);
      });
      return { numbers, route };
    };
    return { ...plan, owner, workers, direct, station, visits, layers };
  }

  function expansion(plan, params) {
    const indexes = (key, list, defaults) => new Set(params.has(key)
      ? list.flatMap((_, i) => params.get(key).split(",").includes(String(i)) ? [i] : [])
      : defaults);
    return {
      phases: indexes("open", plan.groups, [0]),
      workers: indexes("workers", plan.W, []),
      phase: null, detail: null, outcome: null,
    };
  }

  return { initialMode, model, expansion };
})();
