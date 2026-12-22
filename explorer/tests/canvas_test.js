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
  await openPage("index.html?view=ready&mode=phases&open=2,3,4");
  check(get('[data-route="Recheck CI"]') && get('[data-route="Confirmed push"]') &&
    get('[data-route="Verified fork push"]') && !get('[data-route="New head"]'),"Ready must return through CI");
  await openPage("index.html?view=routes-standalone-review&mode=phases&open=0,1,2");
  check(!get("[data-route]") && !get("#world").textContent.includes("Fix Review Comments"),"Standalone inherited a fix loop");
}

async function run() {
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
  change("#scenario","stale");
  for (let i = 1; i < 9; i++) click("#trace-next");
  change("#highlight","agent");
  click("#all-tracks");
  for (const mode of ["full","map","phases"]) {
    click("#"+mode);
    check(param("node") === "review" && param("step") === "9" && param("example") === "stale","Lost second visit");
    check(param("highlight") === "agent" && param("layers").includes("governance"),"Lost controls");
    const svg = await exported();
    check(svg.querySelector('[data-node="review"]'),"Review missing from export");
  }
  click('[data-part="worker-2"]');
  click('[data-part="step-2-5"]');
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
  await openPage("index.html?view=merge&mode=swim&path=stale&step=9&node=again&expand=1");
  check(param("mode") === "full" && param("node") === "review" && param("step") === "9","Legacy loop");
  await openPage("index.html?view=merge&experimental=1&mode=swim&path=stale&step=9&node=again");
  check(!get("#swim").hidden && param("mode") === "swim","Experimental opt-in");
  click("#phases");
  check(param("node") === "review" && param("step") === "9","Leaving single path");
  click("#full");
  click("#actor");
  check(param("group") === "actor" && param("step") === "9","Experimental actor grouping");
  click("#phases");
  click("#map");
  await new Promise(resolve => {
    frame.onload = resolve;
    frame.contentWindow.history.back();
  });
  check(param("mode") === "phases" && param("step") === "9" && get('[data-part="worker-2"]'),"Browser back");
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
  report.textContent = "PASS " + count + " orchestrations, view changes, traces, exports, legacy links and mobile";
}
run().catch(e => { report.textContent = e.stack; });
