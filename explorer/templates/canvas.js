// Both compact views draw into the app's SVG. Pan, focus, export and list
// mode therefore use the same geometry and selection as the detailed graph.
window.drawFactoryCanvas = function (ctx) {
  const { root, svg, plan, state, selected, sequence, pencil, mode, highlight, match, pick } = ctx;
  const { groups, names, W, owner, workers, station, links } = plan;
  const { numbers, route } = plan.visits(sequence);
  const tones = ["#08796b", "#245dbe", "#7942b2", "#a34b11", "#3159c9"];
  const pale = ["#e0f5f0", "#e6efff", "#f0e8fd", "#fff0df", "#e9edff"];
  const ink = "#182f50", muted = "#526681", line = "#cbd7e6";
  const boxes = [], anchors = new Map();
  const selectedIndex = station(selected);
  const external = plan.layers.some(l => l.ids.includes(selected));
  const color = c => pencil ? (c === "white" || pale.includes(c) || c === "#f8faff" ? "#fffdf6" :
    c === line ? "#b7b5ac" : "#343434") : c;
  const rect = (parent, x, y, width, height, fill, stroke = "none", radius = 9, weight = 1) => {
    const shape = svg("rect", { x, y, width, height, rx:radius, fill:color(fill),
      stroke:stroke === "none" ? stroke : color(stroke), "stroke-width":weight });
    parent.append(shape);
    return shape;
  };
  function label(parent, x, y, value, fill, size = 14, weight = 500, anchor = "start", space = 0) {
    const t = svg("text", { x, y, fill:color(fill), "font-size":size, "font-weight":weight,
      "text-anchor":anchor, "pointer-events":"none" }, value);
    parent.append(t);
    if (space && t.getComputedTextLength() > space) {
      t.setAttribute("textLength", space);
      t.setAttribute("lengthAdjust", "spacingAndGlyphs");
    }
  }
  function button(parent, name, key, fn, open) {
    const g = svg("g", { role:"button", tabindex:0, "aria-label":name, "data-part":key,
      class:"canvas-item", cursor:"pointer" });
    if (open !== undefined) g.setAttribute("aria-expanded", String(open));
    g.addEventListener("click", () => { if (!ctx.suppressed()) fn(); });
    g.addEventListener("keydown", e => {
      if (e.key !== "Enter" && e.key !== " ") return;
      e.preventDefault();
      fn();
      [...root.querySelectorAll("[data-part]")].find(n => n.dataset.part === key)?.focus({preventScroll:true});
    });
    parent.append(g);
    return g;
  }
  const plural = (n, word) => n + " " + word + (n === 1 ? "" : "s");
  const layout = { width:680, height:0, boxes, anchors };
  if (mode === "map") return window.drawRouteMap(ctx, {
    layout, button, label, numbers, route, selectedIndex:external ? null : selectedIndex,
  });
  const selectedPhase = state.phase ?? owner(selectedIndex);
  const hits = ctx.nodes.filter(match);
  let y = 12;
  groups.forEach((group, phase) => {
    const tone = tones[phase], tint = pale[phase], open = state.phases.has(phase);
    const focused = phase === selectedPhase;
    const onRoute = sequence.some(id => owner(station(id)) === phase);
    const count = hits.filter(n => owner(station(n.id)) === phase).length;
    const top = y, container = svg("g");
    root.append(container);
    const band = rect(container, 14, y, 652, 58, open ? "#f8faff" : "white",
      focused || open || onRoute ? tone : line, 13, focused ? 2 : 1.2);
    const header = button(container, names[phase] + " phase", "phase-" + phase,
      () => pick("phase", phase), open);
    rect(header, 16, y+2, 648, 54, open ? "#f8faff" : "white");
    rect(header, 32, y+13, 40, 32, tint, "none", 7);
    label(header, 52, y+35, String(phase+1).padStart(2,"0"), tone, 15, 700, "middle");
    label(header, 86, y+35, names[phase], ink, 18, 680);
    const totals = plural(group.length, "workflow") + " · " + plural(group.reduce((n,i) => n+W[i].steps.length,0), "step");
    label(header, 609, y+34, highlight === "all" ? totals : count + (count === 1 ? " match" : " matches"),
      count && highlight !== "all" ? tone : muted, 14, 550, "end");
    label(header, 635, y+36, open ? "−" : "+", tone, 22, 550, "middle");
    const head = { x:14, y, width:652, height:58, active:focused };
    boxes.push(head);
    anchors.set("phase-" + phase, head);
    if (!focused && ((highlight !== "all" && !count) || (highlight === "all" && route.length && !onRoute))) {
      container.setAttribute("opacity", ".52");
    }
    y += 58;
    if (open && phase === 0) {
      const entries = plan.binding ? W[0].triggers : plan.flow.entryTriggers;
      const width = 592 / entries.length;
      const distinguishComments = entries.filter(t => t.event.endsWith("_commented")).length > 1;
      entries.forEach((t, i) => {
        const rule = name => t.conditions?.rules?.find(r => r.field === name)?.value;
        const text = t.command || rule("comment.body")?.match(/\/[a-z0-9-]+/i)?.[0] ||
          rule("label.added") || t.event.replaceAll("_"," ");
        const entry = ctx.nodes.find(n => n.trigger === t) ??
          ctx.nodes.filter(n => n.trigger)[i];
        const x = 44 + i*width;
        const caption = distinguishComments && t.event.endsWith("_commented") ?
          text + (t.event.startsWith("issue") ? " · issue" : " · PR") : text;
        const trigger = button(container, "Entry · " + caption, "entry-" + i,
          () => pick("node", entry?.id ?? workers[0].id));
        if (entry && highlight !== "all" && !match(entry)) trigger.setAttribute("opacity",".55");
        if (entry) anchors.set(entry.id,head);
        rect(trigger, x, y+1, width-6, 30, tint, entry?.id === selected ? tone : "none", 6);
        label(trigger, x+(width-6)/2, y+21, "↳  " + caption, tone, 13, 600, "middle", width-22);
      });
      y += 44;
    }
    for (const i of group) {
      const w = W[i], node = workers[i], active = !external && i === selectedIndex && state.phase === null;
      anchors.set(node.id, head);
      if (!open) continue;
      const expanded = state.workers.has(i);
      const note = plan.issue && phase === 2 ? ["Clarify requirements","Investigate a regression",
        "Split the work","Prepare a design"][group.indexOf(i)] : null;
      if (note) {
        label(container, 51, y+15, "↳  " + note, tone, 13, 570);
        y += 24;
      }
      const item = svg("g");
      container.append(item);
      if (!active && (highlight !== "all" ? !match(node) : route.length && !numbers[i].length)) {
        item.setAttribute("opacity", ".53");
      }
      const frame = rect(item, 44, y, 592, 46, "white", active ? tone : line, 9, active ? 2 : 1);
      const row = button(item, w.name, "worker-" + i, () => pick("worker", i), expanded);
      row.setAttribute("data-node", node.id);
      rect(row, 46, y+2, 588, 42, active ? tint : "white");
      label(row, 61, y+29, "⬡", tone, 19, 650);
      label(row, 87, y+29, w.name, ink, 15, 620, "start", 345);
      const visits = numbers[i].join(" · ");
      label(row, 578, y+28, visits ? "№ " + visits : plural(w.steps.length, "step"), visits ? tone : muted, 13, 550, "end", 136);
      label(row, 611, y+30, expanded ? "−" : "+", tone, 19, 550, "middle");
      const anchor = {x:44,y,width:592,height:46,active};
      boxes.push(anchor);
      anchors.set(node.id, anchor);
      y += 46;
      if (expanded) {
        w.steps.forEach((s, j) => {
          const isDetail = active && state.detail === s.key;
          const step = button(item, s.name, "step-" + i + "-" + j, () => pick("step", i, s.key));
          const matchStep = ctx.stepMatch(s);
          rect(step, 54, y, 570, 36, isDetail || matchStep ? tint : "white", isDetail ? tone : "none", 6);
          label(step, 71, y+23, String(j+1).padStart(2,"0"), tone, 12, 650);
          label(step, 100, y+23, s.name, ink, 14, 500, "start", 360);
          label(step, 613, y+23, s.kind.replaceAll("-", " "), muted, 12, 530, "end");
          if (isDetail) anchors.set(node.id,{x:54,y,width:570,height:36,active});
          y += 37;
        });
        y += 7;
        frame.setAttribute("height", y - Number(frame.getAttribute("y")));
      }
      y += 11;
      if (expanded || active) {
        const exits = ctx.details.edges(i);
        if (exits.length) {
          const more = button(container, "Inspect outcomes for " + w.name, "outcomes-" + i, () => pick("inspect", i));
          rect(more, 49, y-6, 577, 26, tint, "none", 5);
          label(more, 61, y+12, "↳  " + exits.slice(0,2).map(([t]) => t).join("  ·  ") +
            (exits.length>2 ? "   +" + (exits.length-2) : ""), tone, 12.5, 560, "start", 546);
          y += 30;
        }
      }
    }
    // Surface decisions, waits and events when requested, without turning
    // every phase into a second copy of the detailed graph.
    if (open && highlight !== "all") {
      const related = hits.filter(n => owner(station(n.id)) === phase &&
        !n.context && !plan.direct.has(n.id) && !anchors.has(n.id));
      for (const n of related) {
        const link = button(container,n.title,"related-"+n.id,() => pick("node",n.id));
        rect(link,44,y,592,30,tint,n.id === selected ? tone : "none",6);
        label(link,59,y+20,n.title,tone,13,570,"start",445);
        label(link,619,y+20,"Inspect →",tone,12,550,"end");
        anchors.set(n.id,{x:44,y,width:592,height:30});
        y += 38;
      }
    }
    if (open) y += 4;
    for (const layer of ctx.layers.filter(l => l.phase === phase)) {
      const track = button(container, layer.label, "layer-" + layer.id, () => pick("layer", layer.id));
      const active = layer.ids.includes(selected);
      const traced = sequence.some(id => layer.ids.includes(id));
      const matched = hits.some(n => layer.ids.includes(n.id));
      if (!active && (highlight === "all" ? sequence.length && !traced : !matched)) track.setAttribute("opacity",".5");
      rect(track, 44, y, 592, 32, tint, active || traced ? tone : "none", 6, active ? 2 : 1);
      label(track, 58, y+21, "↗  " + layer.label, tone, 13, 600);
      label(track, 619, y+21, "Full graph →", tone, 12, 550, "end");
      for (const id of layer.ids) anchors.set(id,{x:44,y,width:592,height:32});
      y += 42;
    }
    band.setAttribute("height", y-top);
    if (phase < groups.length-1) {
      const incoming = links.filter(([a,b]) => owner(a) === phase && owner(b) === phase+1);
      if (incoming.length) {
        const title = incoming.length === 1 ? incoming[0][2].replaceAll("-", " ") : "Conditional";
        root.append(svg("path", {d:"M340 "+y+"v28m-4 -5l4 5 4 -5", fill:"none",
          stroke:color("#8195af"), "stroke-width":1.6}));
        label(root, 353, y+20, phase===0 && plan.binding ? incoming[0][2] : title, muted, 12, 500, "start", 292);
      }
      y += 32;
    }
  });
  layout.height = y+14;
  return layout;
};
