// Route map is a schematic of workflow visits. Detailed decisions, parallel
// systems and stop reasons remain in the shared inspector and Full graph.
window.drawRouteMap = function (ctx, {layout,button,label,numbers,route,selectedIndex}) {
  const { root, svg, plan, pencil, pick } = ctx;
  const { W, workers, owner, names, links, issue } = plan;
  const palette = ["#55d7bd","#6eb3ff","#caa0ff","#ffba78","#92adff"];
  const paper = pencil ? "#fffdf6" : "#101d2c";
  const ink = pencil ? "#343434" : "#f4f8ff";
  const faded = pencil ? "#b7b5ac" : "#43566e";
  const tone = i => pencil ? ink : palette[owner(i)];
  const tracing = route.length > 0;
  const visited = (a,b) => route.some((n,j) => a === n && b === route[j+1]);
  layout.width = issue ? 1420 : 700;
  layout.height = issue ? 575 : W.length * 90 + 48;
  root.append(svg("rect",{width:layout.width,height:layout.height,fill:paper}));
  function track(d, a, b, active = visited(a,b), caption = "") {
    const lit = !tracing || active;
    const path = svg("path",{d,fill:"none",stroke:lit ? tone(a) : faded,
      "stroke-width":lit ? 6 : 3,"stroke-linecap":"round","stroke-linejoin":"round"});
    if (caption) path.append(svg("title",{},caption));
    root.append(path);
  }
  function station(i,x,y,name,dy) {
    const active = i === selectedIndex;
    const g = button(root,W[i].name,"station-"+i,() => pick("inspect",i));
    g.setAttribute("aria-pressed", String(active));
    g.setAttribute("data-node",workers[i].id);
    const box = issue ? {x:x-70,y:y-39,width:140,height:83,active} :
      {x:x-25,y:y-32,width:layout.width-x+5,height:64,active};
    layout.boxes.push(box);
    layout.anchors.set(workers[i].id,box);
    const {width,height} = box;
    g.append(svg("rect",{x:box.x,y:box.y,width,height,fill:"transparent",rx:8}));
    if (tracing && !active && !numbers[i].length) g.setAttribute("opacity",".5");
    if (active) g.append(svg("circle",{cx:x,cy:y,r:22,stroke:ink,"stroke-width":2,fill:paper}));
    g.append(svg("circle",{cx:x,cy:y,r:13,stroke:tone(i),"stroke-width":5,fill:active ? tone(i) : paper}));
    const visits = numbers[i].join(" · ");
    if (issue) {
      label(g,x,y+dy,name,ink,21,620,"middle",157);
      if (visits) label(g,x,y+7*(dy<0 ? 6 : -4),"№ "+visits,tone(i),18,650,"middle",116);
    } else {
      label(g,x+38,y-6,names[owner(i)]+(visits ? "   ·   № "+visits : ""),tone(i),14,620);
      label(g,x+38,y+19,name,ink,18,600,"start",layout.width-x-62);
    }
  }
  if (issue) {
    // The Issue guide also explains supervisor shortcuts and security
    // retries. Use the current scenario's ordered visits for every segment.
    const via = i => numbers[i].length > 0;
    track("M85 228H219",0,1);
    track("M219 228H357",1,2);
    track("M219 228V377",1,null,via(1) && !via(2));
    track("M357 228L506 79H668L817 228",4,7,via(4));
    track("M357 228L449 136H478",2,3);
    track("M478 136H644",3,5);
    track("M644 136L736 228H817",5,7,visited(5,7));
    track("M478 136H551L643 228H817",3,7);
    track("M478 136H551L754 339L865 228H931",3,8,visited(3,8));
    track("M644 136L736 228H931",5,8);
    track("M357 228L464 335H575",6,null,via(6));
    track("M357 228H817",2,7);
    track("M357 228L534 405H754L931 228",2,8);
    track("M357 228L598 469H842L1083 228",2,9);
    track("M817 228H931",7,8);
    track("M931 228H1083",8,9);
    track("M1083 228L1216 95H1322",9,10);
    track("M1322 95V228H1083",10,9);
    track("M1083 228L1229 374H1322",9,11);
    track("M1322 374H1374V95H1322",11,10);
    const positions = [
      [85,228,"Intake",-32],[219,228,"Scope",-32],[357,228,"Triage",49],
      [478,136,"Verify bug",46],[584,79,"Requirements",-32],[644,136,"Root cause",46],[575,335,"Breakdown",44],
      [817,228,"Design",49],[931,228,"Create PR",-32],[1083,228,"Review",49],
      [1322,95,"Fix comments",-32],[1322,374,"Verify fix",49],
    ];
    positions.forEach((p,i) => station(i,...p));
    for (const [x,y,text] of [[219,411,"Wait or end"],[644,398,"Existing plan"],[720,502,"Existing PR"],
      [1218,213,"← New head"],[1246,330,"Marked PR"],[1280,464,"↑ Findings persist"]]) {
      label(root,x,y,text,"#afc6e0",18,500,"middle");
    }
    names.forEach((name,i) => {
      const x = 46+i*270;
      const phase = button(root,"Locate "+name,"locate-"+i,() => pick("inspect",plan.groups[i][0]));
      phase.append(svg("rect",{x,y:519,width:248,height:44,rx:10,fill:pencil ? paper : "#1b2e44"}));
      label(phase,x+124,548,"0"+(i+1)+"   "+name,palette[i],20,630,"middle");
    });
  } else {
    const y = i => 68+90*i;
    const x = plan.binding ? 232 : 86;
    let lane = x-28;
    for (const [a,b,when] of links) {
      const direct = b === a+1, up = b <= a;
      if (!direct) lane -= 22;
      const start = up ? -24 : 24, end = up ? 24 : -24;
      const d = direct ? "M"+x+" "+y(a)+"V"+y(b) :
        "M"+x+" "+y(a)+"l-24 "+start+"H"+lane+"V"+(y(b)+end)+"H"+(x-24)+"L"+x+" "+y(b);
      track(d,a,b,visited(a,b),W[a].name+" → "+W[b].name+" · "+when);
      const arrow = direct ? "M"+(x-8)+" "+(y(b)-36)+"l8 10 8 -10" :
        "M"+(x-44)+" "+(y(b)+end-8)+"l10 8 -10 8";
      track(arrow,a,b);
    }
    W.forEach((w,i) => station(i,x,y(i),w.name));
  }
  return layout;
};
