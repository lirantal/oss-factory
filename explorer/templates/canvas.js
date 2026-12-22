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
  const blue = "#214eab", lightBlue = "#e6efff", gray = "#edf1f7", amber = "#fff1dc", green = "#e2f4ee";
  const color = c => pencil ? (c === "white" || pale.includes(c) || ["#f8faff",lightBlue,gray,amber,green].includes(c) ? "#fffdf6" :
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
    return t;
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
  const layout = { width:732, height:0, boxes, anchors };
  if (mode === "map") return window.drawRouteMap(ctx, {
    layout, button, label, numbers, route, selectedIndex:external ? null : selectedIndex,
  });
  const selectedPhase = state.phase ?? owner(selectedIndex);
  const hits = ctx.nodes.filter(match);
  const center = layout.width/2, phaseX = 68, cardX = 120;
  const phaseWidth = layout.width-2*phaseX, cardWidth = layout.width-2*cardX;
  const visited = (a,b) => route.some((n,j) => a === n && b === route[j+1]);
  const initialCap = s => s.charAt(0).toUpperCase()+s.slice(1);
  const workerHeaders = new Map(), phaseHeaders = [];
  let y = 10;

  // Measure using the actual SVG font. The hidden diagram is measured
  // again before exporting from the mobile list.
  function measure(text, size, mono = false) {
    const t = svg("text", {"font-size":size, "font-weight":500}, text);
    if (mono) t.setAttribute("font-family","Menlo, monospace");
    root.append(t);
    const width = t.getComputedTextLength();
    t.remove();
    return Math.ceil(width || text.length*size*.62);
  }
  function githubLabel(parent, x, top, text) {
    const name = "◇ " + text;
    const width = measure(name,12.5,true)+16;
    rect(parent,x,top,width,24,"white","#8499b7",5).setAttribute("stroke-dasharray","3 2");
    label(parent,x+8,top+16,name,"#385178",12.5).setAttribute("font-family","Menlo, monospace");
  }
  function triggers(parent) {
    const entries = plan.binding ? W[0].triggers : plan.flow.entryTriggers;
    const multiple = entries.filter(t => t.event.endsWith("_commented")).length > 1;
    const chips = entries.map((t,i) => {
      const rule = key => t.conditions?.rules?.find(r => r.field === key)?.value;
      const command = t.command || rule("comment.body")?.match(/\/[a-z0-9-]+/i)?.[0];
      const tag = rule("label.added");
      const suffix = command && multiple ? (t.event.startsWith("issue") ? " · issue" : " · PR") : "";
      const name = tag || (command ? command + suffix : initialCap(t.event.replaceAll("_"," ")));
      const entry = ctx.nodes.find(n => n.trigger === t) ?? ctx.nodes.filter(n => n.trigger)[i];
      const width = tag ? measure("◇ "+tag,12.5,true)+46 : measure(name,14)+34;
      return { name, entry, width, tag, category:tag ? "label" : command ? "command" : "event" };
    });
    const total = chips.reduce((sum,c) => sum+c.width,0);
    const gap = chips.length > 1 ? Math.max(8,(cardWidth-total)/(chips.length-1)) : 0;
    let x = chips.length === 1 ? center-total/2 : cardX;
    chips.forEach(({name,entry,width,tag,category},i) => {
      if (x + width > cardX+cardWidth+1) { x = cardX; y += 38; }
      const g = button(parent,"Trigger · "+name,"entry-"+i,() => pick("node",entry?.id ?? workers[0].id));
      g.setAttribute("data-trigger",category);
      if (entry && highlight !== "all" && !match(entry)) g.setAttribute("opacity",".55");
      if (entry) anchors.set(entry.id,{x,y,width,height:32});
      rect(g,x,y,width,32,lightBlue,entry?.id === selected ? blue : "none",6);
      g.append(svg("path",{ d:"M"+(x+14)+" "+(y+9)+"l-4 7h7l-4 7", fill:"none",
        stroke:color(blue),"stroke-width":1.7,"stroke-linecap":"round","stroke-linejoin":"round" }));
      if (tag) githubLabel(g,x+22,y+4,tag);
      else label(g,x+23,y+21,name,blue,14);
      x += width+gap;
    });
    y += 32;
    join(parent,plan.issue ? "Check the requester" : "Verify request");
  }
  function join(parent, caption, tag = false, active = false) {
    const length = tag ? 40 : 34, stroke = color(active ? "#245dbe" : "#8fa4bf");
    const g = svg("g",{"data-condition":caption});
    parent.append(g);
    g.append(svg("path",{d:"M"+center+" "+y+"v"+(length-6),stroke,"stroke-width":active ? 2.4 : 1.4}),
      svg("path",{d:"M"+center+" "+(y+length)+"l-4 -7h8Z",fill:stroke}));
    if (tag) githubLabel(g,center+12,y+8,caption);
    else label(g,center+12,y+21,caption,active ? blue : muted,13,active ? 650 : 500,"start",274);
    y += length;
  }
  function banner(parent, text, success = false) {
    const box = {x:cardX,y,width:cardWidth,height:37};
    const g = svg("g",{"data-result":success ? "outcome" : "condition"});
    parent.append(g);
    rect(g,cardX,y,cardWidth,37,success ? green : gray,"none",7);
    label(g,center,y+23,text,success ? "#12654f" : "#405676",13.5,530,"middle",cardWidth-20);
    y += 37;
    return box;
  }
  function choices(parent,i,left) {
    const options = ctx.details.choices(i);
    if (!options.length) return;
    let x = left;
    y += 8;
    options.forEach(({text,target,matches},j) => {
      const stop = target === null, name = text+" ↗";
      const width = Math.min(cardX+cardWidth-left,measure(name,13)+18);
      if (x+width > cardX+cardWidth) { x = left; y += 34; }
      const description = stop ? "Inspect · "+text : text+" → "+W[target].name;
      const g = button(parent,description,"choice-"+i+"-"+j,
        () => stop ? pick("outcome",i,text) : pick("inspect",target));
      g.setAttribute("data-choice",stop ? "stop" : "jump");
      g.append(svg("title",{},stop ? matches.map(([reason]) => reason).join(" · ") : description));
      const active = stop ? selectedIndex === i && state.outcome === text : visited(i,target);
      const textColor = stop ? "#854b05" : "#455e81";
      rect(g,x,y,width,27,stop ? amber : gray,active ? textColor : "none",6);
      label(g,x+9,y+18,name,textColor,13,500,"start",width-16);
      x += width+6;
    });
    y += 27;
  }

  // Draw from the recorded header positions, never from the bottom of an
  // expanded card. Step rows can change height without disconnecting a loop.
  function rail(from,to,side,offset,text,stroke,dashed,active) {
    const right = side === 1;
    const x = from.x+(right ? from.width : 0), end = to.x+(right ? to.width : 0);
    const lane = x+side*offset, startY = from.y+from.height/2, endY = to.y+to.height/2;
    const mid = (startY+endY)/2;
    const ink = color(active ? "#245dbe" : stroke);
    const g = svg("g",{"data-route":text,"pointer-events":"none"});
    const path = svg("path",{ d:"M"+x+" "+startY+"H"+lane+"V"+endY+"H"+(end+side*9),
      fill:"none", stroke:ink, "stroke-width":active ? 2.6 : 1.6, "stroke-linejoin":"round" });
    if (dashed) path.setAttribute("stroke-dasharray","5 4");
    const head = svg("path",{d:"M"+(end+side)+" "+endY+"l"+(side*9)+" -5v10Z",fill:ink});
    const caption = svg("g",{transform:"translate("+lane+" "+mid+") rotate("+(side*90)+")"});
    const size = Math.min(measure(text,13)+12,Math.abs(endY-startY)-10);
    rect(caption,-size/2,-9,size,18,"#f8faff","none",4);
    label(caption,0,4,text,ink,13,active ? 650 : 500,"middle",size-6);
    g.append(path,head,caption);
    root.append(g);
  }

  function workflow(parent,i,tone,tint,indent) {
    const w = W[i], node = workers[i], expanded = state.workers.has(i);
    const active = !external && i === selectedIndex && state.phase === null;
    const x = cardX+indent, width = cardWidth-indent, right = x+width;
    const top = y, height = 56;
    const item = svg("g");
    parent.append(item);
    if (!active && (highlight !== "all" ? !match(node) : route.length && !numbers[i].length)) {
      item.setAttribute("opacity",".53");
    }
    const frame = rect(item,x,y,width,height,"white",active ? tone : line,9,active ? 1.8 : 1.2);
    const row = button(item,w.name,"worker-"+i,() => pick("worker",i),expanded);
    row.setAttribute("data-node",node.id);
    rect(row,x+2,y+2,width-4,height-4,active ? tint : "white","none",8);
    label(row,x+15,y+34,"⬡",tone,18,650);
    label(row,x+40,y+33,w.name,ink,15,600,"start",width-180);
    const visits = numbers[i].join(" · ");
    label(row,right-44,y+33,visits ? "№ "+visits : plural(w.steps.length,"step"),
      visits ? tone : muted,13,visits ? 650 : 480,"end",120);
    label(row,right-23,y+35,expanded ? "−" : "+",tone,20,600,"middle");
    const anchor = {x,y,width,height,active};
    boxes.push(anchor);
    workerHeaders.set(i,anchor);
    anchors.set(node.id,anchor);
    y += height;
    if (expanded) {
      y += 5;
      w.steps.forEach((s,j) => {
        const isDetail = active && state.detail === s.key;
        const step = button(item,s.name,"step-"+i+"-"+j,() => pick("step",i,s.key));
        rect(step,x+9,y,width-18,36,isDetail || ctx.stepMatch(s) ? tint : "white",isDetail ? tone : "none",6);
        if (j) step.append(svg("path",{d:"M"+(x+30)+" "+(y-8)+"v15",stroke:color("#adbed6")}));
        rect(step,x+18,y+7,24,22,"white",line,5);
        label(step,x+30,y+22,String(j+1).padStart(2,"0"),tone,12,600,"middle");
        label(step,x+53,y+23,s.name,ink,13.5,500,"start",width-208);
        label(step,right-19,y+23,s.kind.replaceAll("-"," "),muted,12,500,"end",134);
        if (isDetail) anchors.set(node.id,{x,y,width,height:36,active});
        y += 37;
      });
      y += 9;
      frame.setAttribute("height",y-top);
    }
    choices(parent,i,x);
    anchor.contentHeight = y-top;
  }

  function inside(parent,phase,group,tone,tint) {
    const alternatives = plan.issue && phase === 2;
    if (!phase) triggers(parent);
    if (alternatives) banner(parent,"Choose one route based on triage");
    let spine = y;
    for (const [index,i] of group.entries()) {
      const previous = group[index-1];
      if (alternatives) {
        const condition = links.find(([a,b]) => a === 2 && b === i);
        const branch = cardX+5, mid = y+22;
        parent.append(svg("path",{d:"M"+branch+" "+spine+"V"+mid+"h13",fill:"none",stroke:color("#ab99c4")}));
        label(parent,cardX+25,y+26,initialCap(condition[2].replaceAll("-"," ")),tone,13,530,"start",cardWidth-26);
        spine = mid;
        y += 36;
      } else if (plan.issue && W[i].id === "snyk-evo-verify-security-fix") {
        y += 20;
        banner(parent,"Only for marked Paperlens remediations");
        join(parent,"After review",false,visited(8,i));
      } else if (index) {
        const edge = links.find(([a,b]) => a === previous && b === i);
        if (edge) join(parent,initialCap(edge[2].replaceAll("-"," ")),false,visited(previous,i));
        else y += 14;
      }
      workflow(parent,i,tone,tint,alternatives ? 24 : 0);
    }
    // Only declared returns become solid lines. In Ready a fix goes back
    // through CI. It must never appear to jump directly to another review.
    for (const [a,b] of links) {
      if (owner(a) !== phase || owner(b) !== phase || b >= a) continue;
      const name = W[b].id === "verify-ci" ? "Recheck CI" : "New head";
      rail(workerHeaders.get(a),workerHeaders.get(b),1,28,name,tone,false,visited(a,b));
    }
    if (plan.issue && phase === 4) {
      join(parent,"Evidence current",false,sequence.includes("done") && numbers[10].length);
      const result = banner(parent,"Review criteria met · PR stays open",true);
      rail(workerHeaders.get(8),workerHeaders.get(10),-1,21,"Marked PR","#5068a5",true,visited(8,10));
      rail(workerHeaders.get(8),result,-1,42,"Ordinary PR passes","#197b66",true,
        sequence.includes("done") && !numbers[10].length);
    }
    y += 18;
  }

  groups.forEach((group,phase) => {
    const tone = tones[phase], tint = pale[phase], open = state.phases.has(phase);
    const focused = phase === selectedPhase;
    const onRoute = sequence.some(id => owner(station(id)) === phase);
    const count = hits.filter(n => owner(station(n.id)) === phase).length;
    const top = y, container = svg("g");
    root.append(container);
    const background = open ? "#f8faff" : "white";
    const band = rect(container,phaseX,y,phaseWidth,56,background,
      focused || open || onRoute ? tone : "#b9c8da",13,focused ? 1.8 : 1.2);
    const header = button(container,names[phase]+" phase","phase-"+phase,() => pick("phase",phase),open);
    rect(header,phaseX+2,y+2,phaseWidth-4,52,background,"none",11);
    rect(header,phaseX+19,y+14,33,27,tint,"none",7);
    label(header,phaseX+35.5,y+32,String(phase+1).padStart(2,"0"),tone,13,700,"middle")
      .setAttribute("font-family","Menlo, monospace");
    label(header,phaseX+65,y+34,names[phase],ink,17.5,670);
    const totals = plan.issue && phase === 2 ? plural(group.length,"alternative") :
      group.length === 1 ? "1 workflow · "+plural(W[group[0]].steps.length,"step") : plural(group.length,"workflow");
    const right = phaseX+phaseWidth;
    label(header,right-49,y+33,highlight === "all" ? totals : count+(count === 1 ? " match" : " matches"),
      count && highlight !== "all" ? tone : muted,13.5,500,"end");
    label(header,right-28,y+35,open ? "−" : "+",tone,20,550,"middle");
    const head = {x:phaseX,y,width:phaseWidth,height:56,active:focused};
    phaseHeaders.push(head);
    boxes.push(head);
    anchors.set("phase-"+phase,head);
    for (const i of group) anchors.set(workers[i].id,head);
    if (!focused && (highlight !== "all" ? !count : route.length && !onRoute)) {
      container.setAttribute("opacity",".52");
    }
    y += 56;
    if (open) inside(container,phase,group,tone,tint);
    // Surface decisions, waits and events when requested, without turning
    // every phase into a second copy of the detailed graph.
    if (open && highlight !== "all") {
      const related = hits.filter(n => owner(station(n.id)) === phase &&
        !n.context && !plan.direct.has(n.id) && !anchors.has(n.id));
      for (const n of related) {
        const link = button(container,n.title,"related-"+n.id,() => pick("node",n.id));
        rect(link,cardX,y,cardWidth,30,tint,n.id === selected ? tone : "none",6);
        label(link,cardX+15,y+20,n.title,tone,13,570,"start",385);
        label(link,cardX+cardWidth-15,y+20,"Inspect →",tone,12,550,"end");
        anchors.set(n.id,{x:cardX,y,width:cardWidth,height:30});
        y += 38;
      }
    }
    for (const layer of ctx.layers.filter(l => l.phase === phase)) {
      const track = button(container, layer.label, "layer-" + layer.id, () => pick("layer", layer.id));
      const active = layer.ids.includes(selected);
      const traced = sequence.some(id => layer.ids.includes(id));
      const matched = hits.some(n => layer.ids.includes(n.id));
      if (!active && (highlight === "all" ? sequence.length && !traced : !matched)) track.setAttribute("opacity",".5");
      rect(track, cardX, y, cardWidth, 32, tint, active || traced ? tone : "none", 6, active ? 2 : 1);
      label(track, cardX+14, y+21, "↗  " + layer.label, tone, 13, 600);
      label(track, cardX+cardWidth-15, y+21, "Full graph →", tone, 12, 550, "end");
      for (const id of layer.ids) anchors.set(id,{x:cardX,y,width:cardWidth,height:32});
      y += 42;
    }
    band.setAttribute("height",y-top);
    head.contentHeight = y-top;
    if (phase === groups.length-1) return;
    const incoming = links.filter(([a,b]) => owner(a) === phase && owner(b) === phase+1);
    if (!incoming.length) { y += 32; return; }
    const tag = phase === 0 && !!plan.binding;
    const when = incoming[0][2];
    const title = plan.issue ? [when,"Analysis needed","Actionable design","Implementation PR"][phase] :
      tag ? when : when === "ci-green" ? "CI green" :
      when.startsWith("fresh-approval-") ? "Fresh approval on this head" : initialCap(when.replaceAll("-"," "));
    join(root,title,tag,incoming.some(([a,b]) => visited(a,b)));
  });
  if (plan.issue) {
    rail(phaseHeaders[1],phaseHeaders[3],-1,38,"Existing plan","#607796",true,visited(2,7));
    rail(phaseHeaders[1],phaseHeaders[4],1,39,"Existing PR","#607796",true,visited(2,8));
    join(root,"");
    banner(root,"✓   Record outcome · no merge",true);
  } else if (plan.binding) {
    for (const [a,b,when] of links) {
      if (owner(a) <= owner(b)) continue;
      const fork = when === "verified-fork-push";
      const caption = fork ? "Verified fork push" : when === "head-changed" ? "New head" : "Confirmed push";
      rail(phaseHeaders[owner(a)],phaseHeaders[owner(b)],fork ? -1 : 1,39,caption,"#607796",true,visited(a,b));
    }
  }
  layout.height = y+12;
  return layout;
};
