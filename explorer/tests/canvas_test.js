// Inspect the rendered UI, URLs and downloaded SVGs without running the factory.
const frame = document.querySelector("iframe"), report = document.querySelector("pre");
const doc = () => frame.contentDocument;
const get = selector => doc().querySelector(selector);
const all = selector => [...doc().querySelectorAll(selector)];
const url = () => new URL(frame.contentWindow.location.href);
const param = key => url().searchParams.get(key);
let error;
function check(test, reason) {
  if (!test || error) throw new Error((error ?? reason) + " in " + url().search);
}
function click(selector) {
  const item = typeof selector === "string" ? get(selector) : selector;
  check(item, "Missing " + selector);
  item.dispatchEvent(new MouseEvent("click",{bubbles:true}));
  check(!error,"Click failed");
}
function change(selector,value) {
  const item = get(selector);
  item.value = value;
  check(item.value === value,"Missing option " + value);
  item.dispatchEvent(new Event("change",{bubbles:true}));
  check(!error,"Change failed");
}
async function openPage(path) {
  await new Promise(resolve => {
    frame.onload = () => {
      if (url().pathname.endsWith("index.html")) resolve();
    };
    frame.src = path;
  });
  check(get("#world").childElementCount,"Empty diagram");
  frame.contentWindow.addEventListener("error", e => { error = e.message; });
}
async function exported() {
  const win = frame.contentWindow;
  // Read the actual blob without writing anything to Downloads.
  const xml = await new Promise(resolve => {
    win.HTMLAnchorElement.prototype.click = function () { resolve(fetch(this.href).then(r => r.text())); };
    click("#export");
  });
  const svg = new DOMParser().parseFromString(xml,"image/svg+xml");
  check(svg.documentElement.localName === "svg" && svg.querySelector("text") &&
    !svg.querySelector("script,[tabindex]") && !xml.includes("NaN"),"Invalid SVG");
  return svg;
}
function checkStartZoom() {
  check(get("#zoom-level").textContent === "85%" &&
    get("#world").getAttribute("transform").includes("scale(0.85)"),"Unexpected Phases zoom");
}
async function checkPhases() {
  await openPage("index.html?view=journey&mode=phases&open=0,1,3,4&node=review&workers=9");
  // A deep link with a tall diagram starts at the same zoom as a short one.
  await new Promise(resolve => setTimeout(resolve,100));
  checkStartZoom();
  click("#fit");
  check(parseInt(get("#zoom-level").textContent,10) < 85,"Manual Fit did not shrink a tall diagram");
  check(all(".legend span").length === 7 && get(".legend").textContent.includes("Conditional path"),"Legend");
  check(all("[data-trigger]").map(n => n.dataset.trigger).join() === "event,command,label","Intake triggers");
  check(get('[data-trigger="label"] [stroke-dasharray]') && get('[data-trigger="command"]').textContent.includes("/issue-to-pr"),"Intake badges");
  check(get('[data-condition="Verified in scope"]') && get('[data-condition="Actionable findings"]'),"Missing workflow arrows");
  check(get('[data-condition="Evidence current"]') && get('[data-result="outcome"]').textContent.includes("stays open"),"Review outcome");

  function route(name,from,to,dashed) {
    const line = get('[data-route="'+name+'"] path');
    check(line && line.hasAttribute("stroke-dasharray") === dashed, "Path style for " + name);
    const center = selector => {
      const box = get(selector).getBBox();
      return box.y + box.height/2;
    };
    const start = line.getPointAtLength(0), end = line.getPointAtLength(line.getTotalLength());
    check(Math.abs(start.y-center(from)) < 2 && Math.abs(end.y-center(to)) < 2,"Misaligned " + name);
  }
  function checkRails() {
    route("Existing plan",'[data-part="phase-1"]','[data-part="phase-3"]',true);
    route("Existing PR",'[data-part="phase-1"]','[data-part="phase-4"]',true);
    route("New head",'[data-part="worker-9"]','[data-part="worker-8"]',false);
    route("Marked PR",'[data-part="worker-8"]','[data-part="worker-10"]',true);
    route("Ordinary PR passes",'[data-part="worker-8"]','[data-result="outcome"]',true);
  }
  checkRails();
  click('[data-part="worker-8"]');
  click('[data-part="phase-2"]');
  checkRails();
  const drawing = await exported();
  check(drawing.querySelectorAll("[data-route]").length === 5 && drawing.querySelectorAll("[data-choice]").length > 10,"Incomplete SVG");
  click('[data-part="choice-9-0"]');
  check(get("#node-kind").textContent === "Wait or stop" && get("#detail").textContent.includes("Wait for the change"),"Patch inspector");
  await openPage(url().href);
  check(get("#detail h2").textContent === "Patch pending","Lost selected stop");
  click('[data-part="choice-2-0"]');
  check(param("node") === "create","Existing plan jump");
  click('[data-part="choice-2-1"]');
  check(param("node") === "review","Existing PR jump");
  const beforeCollapse = get("#zoom-level").textContent;
  click("#collapse");
  check(get("#zoom-level").textContent === beforeCollapse,"Collapse changed the zoom");
  click('[data-part="phase-4"]');
  await new Promise(resolve => setTimeout(resolve,100));
  click(all("#detail button").find(n => n.textContent === "Fit this phase"));
  await new Promise(resolve => setTimeout(resolve,100));
  const viewport = get("#graph").getBoundingClientRect();
  const review = get('[data-part="phase-4"]').parentElement.getBoundingClientRect();
  check(review.height > viewport.height*.78,"Fit this phase did not zoom in "+review.height+" / "+viewport.height);
  check(viewport.top <= review.top && viewport.bottom >= review.bottom,"Phase cropped");
  const zoom = get("#zoom-level").textContent;
  click('[data-part="choice-9-0"]');
  await new Promise(resolve => setTimeout(resolve,100));
  check(get("#zoom-level").textContent === zoom,"Inspecting a stop reset the zoom");
  click('[data-part="phase-4"]');
  check(!get('[data-route="New head"]') && get('[data-route="Existing PR"]'),"Stale or missing route after collapse");
  for (const view of ["ready", "merge"]) {
    await openPage("index.html?view="+view+"&mode=phases&open=2,3,4");
    check(get('[data-route="Recheck CI"]') && get('[data-route="Confirmed push"]') &&
    get('[data-route="Verified fork push"]') && !get('[data-route="New head"]'),view+" must return through CI");
  }
  await openPage("index.html?view=routes-standalone-review&mode=phases&open=0,1,2");
  check(!get("[data-route]") && !get("#world").textContent.includes("Fix Review Comments"),"Standalone inherited a fix loop");
}

async function checkAgents() {
  await openPage("index.html");
  const snapshot = frame.contentWindow.FACTORY_SNAPSHOT;
  const agents = Object.entries(snapshot.agents);
  const choose = id => click('[data-agent="' + id + '"]');
  const search = value => {
    get("#finder").value = value;
    get("#finder").dispatchEvent(new Event("input",{bubbles:true}));
  };
  check(!get("#agent-group").open && all("#agent-list button").length === agents.length,"Agent inventory");
  click("#agent-group summary");
  check(get("#agent-group").open,"Expand agents");
  click("#agent-group summary");
  search("CoDE RevieWer");
  check(get("#agent-group").open && get("#agent-count").textContent === "1","Search agents");
  get("#finder").dispatchEvent(new KeyboardEvent("keydown",{key:"Enter",bubbles:true}));
  check(param("agent") === "code-reviewer" && get("#detail h2").textContent === "Code Reviewer","Keyboard selection");
  search("missing-agent");
  check(get("#agent-count").textContent === "0" && get("#agent-list .nav-empty"),"No agents match");
  search("");
  check(!get("#agent-group").open && get("#orchestration-group").open && !get("#workflow-group").open,"Restore groups");
  click("#agent-group summary");
  check(all(".agent-steps").length === 1 && all(".agent-steps li").map(li => li.value).join() === "4,5,6","Step positions");
  const membership = all(".membership").map(n => n.textContent);
  check(membership[0] === "Solo session" && membership[1] === "Solo" && membership[2].startsWith("Shared with ") &&
    all(".membership .agent-link").map(b => b.textContent).join() === "Senior Developer,Technical Writer","Step participants");
  check(all(".usage-path").length === 4,"Review callers");
  click(".usage-title");
  check(!param("agent") && param("node") === "review" && get("#detail h2").textContent === "Code Review","Open workflow");
  click(all(".agent-link").find(b => b.textContent === "Code Reviewer"));
  click(all(".usage-title").find(b => b.textContent === "Standalone Code Review"));
  check(!param("agent") && param("view") === "routes-standalone-review","Standalone link");
  await new Promise(resolve => {
    frame.onload = resolve;
    frame.contentWindow.history.back();
  });
  check(param("agent") === "code-reviewer" && get('#agent-list [aria-current=true]').dataset.agent === "code-reviewer","Back to agent");
  click(".membership .agent-link");
  check(param("agent") === "senior-developer" && all(".agent-steps").length === 4,"Shared agent link");
  const issue = all(".usage-title").filter(b => b.textContent === "Issue to PR Implementation");
  check(issue.length === 1 && issue[0].parentElement.querySelectorAll(".usage-path").length === 4,"Grouped paths");
  click(".agent-back");
  check(!param("agent") && get("#detail h2").textContent === "Code Review","Restore inspector");

  // Walk each configured path and verify the destination, including shared workflows.
  for (const [id, agent] of agents) {
    choose(id);
    check(get("#detail h2").textContent === agent.name && all(".agent-steps").length === agent.usedBy.length,"Assignments for " + id);
    if (!agent.usedBy.length) {
      check(!get(".usage-card") && get("#detail").textContent.includes("No workflows are assigned"),"Unassigned " + id);
    }
    const paths = all(".usage-path").map(link => ({
      parent: link.parentElement.querySelector(".usage-title").textContent,
      workflow: link.lastChild.textContent
    }));
    for (const [index, path] of paths.entries()) {
      choose(id);
      click(all(".usage-path")[index]);
      const parent = Object.values(snapshot.orchestrations).find(q => q.name === path.parent);
      const key = {"issue-to-pr-implementation":"journey","pr-to-merge":"merge","pr-to-ready":"ready"}[parent.id] ?? "routes-" + parent.id;
      check(param("view") === key && !param("agent") && get("#detail h2").textContent === path.workflow,"Path to " + path.workflow);
    }
  }
  await openPage("index.html?agent=unknown");
  check(!param("agent") && get("#node-kind").textContent !== "Agent","Unknown agent fallback");
  frame.width = 960;
  await openPage("index.html?agent=devops-engineer");
  check(get("#panel-toggle").getAttribute("aria-expanded") === "true" && get("#detail h2").textContent === "DevOps Engineer","Agent drawer");
  click("#drawer-close");
  choose("code-reviewer");
  check(get("#panel-toggle").getAttribute("aria-expanded") === "true","Reopen agent drawer");
  frame.width = 1440;
}
async function run() {
  await openPage("index.html?view=ready&mode=phases&node=review");
  check(get("#detail .summary").textContent.includes("MINOR and NIT"),"Ready severity scope");
  click("#full");
  click('.map-node[data-node="fix"]');
  check(get("#detail .summary").textContent.includes("MINOR and NIT"),"Fix selection");
  check(get("#detail .summary").textContent.includes("without another edit"),"Ready fork inspection");
  await openPage("index.html?view=merge&mode=phases&node=review");
  check(get("#detail .summary").textContent.includes("MINOR and NIT"),"Missing shared Merge eligibility");
  check(get("#detail .summary").textContent.includes("Check earlier open threads"),"Missing Merge policy");
  click("#full");
  click('.map-node[data-node="fix"]');
  check(get("#detail .summary").textContent.includes("without another edit"),"Merge fork inspection");
  await checkAgents();
  await checkPhases();
  await openPage("index.html");
  check(param("mode") === "phases" && get("#swim").hidden && get("#grouping").hidden,"Default controls");
  const count = all("#views button").length;
  check(count === 14,"Missing orchestrations");
  for (let i = 0; i < count; i++) {
    click(all("#views button")[i]);
    checkStartZoom();
    click("#open-steps");
    const workflows = all('[data-part^="worker-"]').length;
    check(workflows && all('[data-part^="step-"]').length >= workflows,"Missing steps");
    const member = all('[data-part^="worker-"]').at(-1).dataset.node;
    click(all('[data-part^="step-"]').at(-1));
    check(param("node") === member && param("detail"),"Step selection");
    click("#full");
    check(get('.map-node[data-node="'+member+'"]') && param("node") === member,"Full graph selection");
    click("#map");
    check(all('[data-part^="station-"]').length === workflows && get(".tools-row").hidden,"Station membership");
    click('[data-part="station-0"]');
    click("#phases");
    checkStartZoom();
    check(get('[data-part="worker-0"]').dataset.node === param("node"),"Station selection");
  }
  await openPage("index.html?view=journey");
  change("#highlight","decision");
  click("#open-phases");
  check(get('[data-part="related-decide"]'),"Hidden decision");
  click('[data-part="related-decide"]');
  check(param("node") === "decide","Decision inspector");
  click("#collapse");
  check(!get('[data-part^="worker-"]'),"Collapse all");
  click('[data-part="phase-4"]');
  check(get("#detail").textContent.includes("Compare"),"Missing review policy");
  click("#map");
  click("#pencil");
  const pencil = await exported();
  check(pencil.querySelector("style") && pencil.querySelector('[data-part="station-8"]'),"Pencil export");
  await openPage("index.html?view=merge");
  change("#scenario","ciFork");
  for (let i = 1; i < 12; i++) click("#trace-next");
  change("#highlight","agent");
  click("#all-tracks");
  for (const mode of ["full","map","phases"]) {
    click("#"+mode);
    check(param("node") === "review" && param("step") === "12" && param("example") === "ciFork","Lost review after CI repair");
    check(param("highlight") === "agent" && param("layers").includes("governance"),"Lost controls");
    const svg = await exported();
    check(svg.querySelector('[data-node="review"]'),"Review missing from export");
  }
  click('[data-part="worker-4"]');
  click('[data-part="step-4-5"]');
  check(get("#detail").textContent.includes("Technical Writer"),"Missing participants");
  await openPage(url().href);
  check(get("#detail").textContent.includes("Technical Writer"),"Lost step on reload");
  click('[data-part="layer-ci"]');
  check(param("node") === "ci" && param("mode") === "full","Layer drill-down");
  change("#scenario","changed");
  click("#map");
  click("#trace-next");
  click("#phases");
  check(param("example") === "changed" && param("step") === "2","Lost CI example");
  await openPage("phases.html?flow=pr-to-ready&review=1");
  check(param("mode") === "phases" && param("view") === "ready" && param("node") === "review","Legacy Review");
  click([...all("#detail button")].find(n => n.textContent.includes("Compare") && n.textContent.includes("Merge")));
  check(param("view") === "merge" && param("node") === "review","Review comparison");
  await openPage("phases.html?flow=standalone-review#map");
  check(param("mode") === "map" && all('[data-part^="station-"]').length === 3,"Standalone map");
  change("#scenario","deny0");
  click("#trace-next");
  click("#full");
  check(param("example") === "deny0" && param("step") === "2","Standalone trace");
  await openPage("index.html?view=merge&mode=swim&path=ciFork&step=12&node=again&expand=1");
  check(param("mode") === "full" && param("node") === "review" && param("step") === "12","Legacy loop");
  await openPage("index.html?view=merge&experimental=1&mode=swim&path=ciFork&step=12&node=again");
  check(!get("#swim").hidden && param("mode") === "swim","Experimental opt-in");
  click("#phases");
  check(param("node") === "review" && param("step") === "12","Leaving single path");
  click("#full");
  click("#actor");
  check(param("group") === "actor" && param("step") === "12","Experimental actor grouping");
  click("#phases");
  click("#map");
  await new Promise(resolve => {
    frame.onload = resolve;
    frame.contentWindow.history.back();
  });
  check(param("mode") === "phases" && param("step") === "12" && get('[data-part="worker-4"]'),"Browser back");
  frame.width = 390;
  frame.height = 844;
  await openPage("index.html?view=routes-standalone-review");
  check(get("#outline").textContent.includes("/review"),"Missing standalone trigger");
  change("#highlight","trigger");
  check(get("#match-count").textContent === "2 matches","Missing trigger highlights");
  check(doc().documentElement.scrollWidth <= 390,"Mobile standalone overflow");
  await openPage("index.html?view=ready");
  check(!get("#outline").hidden,"Mobile outline");
  click("#layout");
  checkStartZoom();
  change("#scenario","ciFix");
  for (const mode of ["phases","full","map"]) {
    click("#"+mode);
    check(doc().documentElement.scrollWidth <= 390,"Mobile page overflow");
  }
  click("#menu");
  click("#agent-group summary");
  click('[data-agent="code-reviewer"]');
  check(!get("#navigation").classList.contains("open") && get("#detail h2").textContent === "Code Reviewer","Mobile agent");
  check(doc().documentElement.scrollWidth <= 390,"Mobile agent overflow");
  report.textContent = "PASS " + count + " orchestrations, agent relationships, view changes, traces, exports, legacy links and mobile";
}
run().catch(e => { report.textContent = e.stack; });
