"use strict";
const snapshot = window.FACTORY_SNAPSHOT;
// Escape snapshot text before interpolating it into diagram markup.
const escapeText = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const query = new URLSearchParams(location.search).get("flow");
const flowId = Object.hasOwn(snapshot.orchestrations, query)
  ? query
  : snapshot.orchestration.id;
const { W, R, names, groups, flow, issue, binding, links } = window.phasePlan(
  JSON.parse(
    JSON.stringify(snapshot, (_, value) =>
      typeof value === "string" ? escapeText(value) : value,
    ),
  ),
  flowId,
);
const $ = (s) => document.querySelector(s);
const title = issue ? "Issue to PR" : flow.name;
const viewKey =
  {
    "issue-to-pr-implementation": "journey",
    "pr-to-ready": "ready",
    "pr-to-merge": "merge",
  }[flow.id] ?? "routes-" + flow.id;
$("header .back").href = "index.html?view=" + encodeURIComponent(viewKey);
$("header strong").innerHTML = title;
$("#title").innerHTML = title;
document.title = $("header strong").textContent + " · OSS Factory Explorer";
const colors = ["#197a73", "#2361be", "#8651bc", "#b65a18", "#3159cd"],
  pale = ["#e1f4ef", "#e7f0ff", "#f2eafa", "#fff0df", "#e8eeff"];
const owner = (i) => groups.findIndex((a) => a.includes(i)),
  num = (i) => String(i + 1).padStart(2, "0"),
  style = (i) => 'style="--c:' + colors[i] + ";--p:" + pale[i] + '"';
let phases = new Set([0, 1]),
  workers = new Set(),
  phase = 0,
  work = -1,
  step = -1,
  tab = 0,
  focus = -1,
  save;
const text = [
  "Verify the original GitHub requester and current issue revision. Only write, maintain or admin access can authorize a handoff.",
  "Use the final decision for this repository, issue and revision. A successful scope check must explicitly allow work to proceed.",
  "Check for duplicates and reusable requirements, analysis, designs or PRs. The supervisor chooses the smallest useful next action.",
  "Clarify the outcome and acceptance criteria. Reassess whether the result fits one deliverable.",
  "Investigate an unexplained regression. Reuse sufficient evidence, request a plan or wait for missing facts.",
  "Split independently deliverable work into linked sub-issues. A useful breakdown can complete the parent without a PR.",
  "Post a concrete, testable design. Pass its exact link forward only when current and free of unresolved blockers.",
  "Use the chosen plan to open a linked draft, implement and validate it, then finalize the PR. Opening a draft can start CI independently.",
  "Inspect the current head. Actionable findings need fixes. A marked Paperlens remediation also requires security verification.",
  "Deliver fixes or a patch. A patch needs to be applied before it changes the PR. Review the new head after changes.",
  "Verify the marked Paperlens finding against the current PR head. Recheck the SHA before completion. Stale evidence cannot establish success.",
];
const phasesText = [
  "Before the orchestration",
  "2 workflows",
  "4 alternatives",
  "1 workflow · 8 steps",
  "3 workflows",
];
const summary = [
  "Three GitHub events share one authorization workflow. Only a verified label starts Issue to PR.",
  "Scope runs first. Triage can route to analysis, use an existing plan or send an existing PR directly to review.",
  "These are alternative jobs. The supervisor reassesses the issue after each result and reuses current work.",
  "One workflow carries the design through a draft, implementation, validation and delivery.",
  "Review the exact head, address findings and verify marked remediations. Completion leaves the PR open.",
];
const label = (t) => '<b class="label">◇ ' + escapeText(t) + "</b>";
const handoff = label(snapshot.intake.handoffLabel);
const extra = [
  [
    [handoff, 1],
    [
      "Reopened issue",
      "Skip automatic intake. Require a fresh explicit request after reopening.",
    ],
    [
      "Automatic intake denied",
      "Apply " +
        label(snapshot.intake.reviewLabel) +
        ". Do not start Issue to PR.",
    ],
    ["Command or label denied", "No authorized handoff."],
  ],
  [
    [
      "Verified conflict",
      "Explain and close the out-of-scope issue. End successfully.",
    ],
    [
      "Failed or missing decision",
      "End this instance immediately. Report the blocker. A fresh request is required.",
    ],
    [
      "Uncertain or stale decision",
      "Wait for a maintainer. Do not start triage.",
    ],
    ["Proposal changed", 1],
  ],
  [
    ["Existing implementation PR", 8],
    [
      "Duplicate or no actionable work",
      "Explain and stop. Do not create a second PR.",
    ],
    ["Unsafe or insufficient access", "Stop and report the blocker."],
    [
      "Open question",
      "Wait for a reply, read the latest discussion and resume at the first missing step.",
    ],
  ],
  [
    ["One deliverable", 6],
    ["Several deliverables", 5],
  ],
  [
    ["Needs a design", 6],
    ["Current plan available", 7],
    ["Evidence missing", "Wait for input."],
  ],
  [
    [
      "Usable sub-issues",
      "Finish the parent with an explanation. Each child issue follows its own route.",
    ],
    ["Requirements missing", 3],
    ["Clarification unavailable", "Wait for input."],
  ],
  [["Design blocked", "Wait for the missing decision or stop if unsafe."]],
  [
    [
      "Cannot proceed safely",
      "Explain the blocker. Do not open a duplicate PR.",
    ],
  ],
  [
    [
      "Criteria met · ordinary PR",
      "Complete with a linked PR, summary and validation notes. No merge.",
    ],
  ],
  [
    [
      "Patch pending",
      "Wait for the change to reach the PR before treating it as fixed.",
    ],
  ],
  [
    [
      "Current evidence and checks pass",
      "Complete with evidence linked to the current SHA. Leave the issue and PR open.",
    ],
    ["Findings persist or new blockers", 9],
    ["Stale SHA", 10],
    ["CI pending", "Wait if possible, otherwise stop blocked with links."],
    [
      "Missing credentials, invalid evidence or inaccessible source",
      "Escalate as blocked. Do not loop code fixes.",
    ],
    [
      "No safe remediation",
      "End unsuccessfully with an explanation. Do not close or merge.",
    ],
  ],
];
const edges = (i) =>
  !issue
    ? nextSteps(i)
    : [
        ...R.filter((r) => r[0] === i).map((r) => [
          r[2].replaceAll("-", " "),
          r[1],
          true,
        ]),
        ...extra[i],
      ];
function join(t = "") {
  return (
    '<div class="join ' + (t ? "long" : "") + '"><span>' + t + "</span></div>"
  );
}
const matches = (r) => !$("#filter").value || r.kind === $("#filter").value;
let prior;
function filterSteps() {
  if ($("#filter").value) {
    prior ??= { phases, workers, top: $("#scroll").scrollTop };
    workers = new Set(W.flatMap((w, i) => (w.steps.some(matches) ? [i] : [])));
    phases = new Set([...workers].map(owner));
    if (focus >= 0) {
      phases.add(focus);
      groups[focus].forEach((i) => workers.add(i));
    }
  } else if (prior) {
    ({ phases, workers } = prior);
  }
  set(focus < 0 ? 0 : focus);
  render();
  $("#scroll").scrollTop = $("#filter").value ? 0 : (prior?.top ?? 0);
  if (!$("#filter").value) prior = null;
}
function wf(i) {
  let w = W[i],
    o = workers.has(i),
    count = w.steps.filter(matches).length;
  return (
    '<div id="w' +
    i +
    '" class="unit ' +
    (work === i ? "sel" : "") +
    '"><button class="wf" aria-expanded="' +
    o +
    '" onclick="toggleW(' +
    i +
    ')"><span class="cube">⬡</span>' +
    w.name +
    '<small class="push">' +
    (count === w.steps.length ? "" : count + " / ") +
    w.steps.length +
    (w.steps.length === 1 ? " step" : " steps") +
    '</small><span class="plus">' +
    (o ? "−" : "+") +
    "</span></button>" +
    (o
      ? '<div class="steps">' +
        (count
          ? w.steps
              .map((r, j) =>
                !matches(r)
                  ? ""
                  : '<button class="step ' +
                    (work === i && step === j ? "sel" : "") +
                    '" onclick="inspect(' +
                    i +
                    "," +
                    j +
                    ')"><i>' +
                    num(j) +
                    "</i>" +
                    r.name +
                    '<small class="push">' +
                    r.kind +
                    "</small></button>",
              )
              .join("")
          : '<div class="filtered">No matching steps</div>') +
        "</div>"
      : "") +
    "</div>"
  );
}
function go(i, t) {
  return '<button onclick="jump(' + i + ')">' + t + " ↗</button>";
}
function hold(i, t) {
  return (
    '<button class="hold" onclick="inspect(' +
    i +
    ',-1,true)">' +
    t +
    " ↗</button>"
  );
}
const out = (t, c = "") => '<div class="result ' + c + '">' + t + "</div>",
  sw = (...a) => '<div class="switch">' + a.join("") + "</div>";
function inside(i) {
  if (!issue) return phaseContent(i);
  if (!i)
    return (
      '<div class="mini">' +
      W[0].triggers
        .map((trigger) => {
          const rule = (field) =>
            trigger.conditions?.rules?.find((r) => r.field === field)?.value;
          if (trigger.event === "issue_labeled")
            return label(snapshot.intake.passLabel);
          if (trigger.event === "issue_commented")
            return (
              trigger.command ??
              rule("comment.body")?.match(/\/[a-z0-9-]+/i)?.[0] ??
              "Issue comment"
            );
          return trigger.event === "issue_opened"
            ? "Issue opened"
            : trigger.event.replaceAll("_", " ");
        })
        .map(
          (t) =>
            '<div class="entry"><span class="trigger">ϟ ' + t + "</span></div>",
        )
        .join("") +
      "</div>" +
      join("Check the requester") +
      wf(0) +
      sw(hold(0, "Reopened"), hold(0, "Denied or needs review")) +
      (focus === 0 ? join("Authorized") + out(handoff) : "")
    );
  if (i === 1)
    return (
      wf(1) +
      sw(hold(1, "Out of scope"), hold(1, "Wait"), hold(1, "Failed decision")) +
      join("Verified in scope") +
      wf(2) +
      sw(go(7, "Existing plan"), go(8, "Existing PR"), hold(2, "Wait or stop"))
    );
  if (i === 2)
    return (
      out("Choose one route based on triage") +
      "<div>" +
      [3, 4, 5, 6]
        .map(
          (j, k) =>
            '<div class="branch"><small>' +
            [
              "Unclear acceptance criteria",
              "Unknown cause",
              "Several deliverables",
              "No actionable design",
            ][k] +
            "</small>" +
            wf(j) +
            [
              sw(go(6, "Design"), go(5, "Split")),
              sw(go(6, "Design"), go(7, "Reuse plan"), hold(4, "Wait")),
              sw(hold(5, "Finish parent"), go(3, "Clarify"), hold(5, "Wait")),
              sw(go(7, "Use design"), hold(6, "Blocked")),
            ][k] +
            "</div>",
        )
        .join("") +
      "</div>"
    );
  if (i === 3) return wf(7) + sw(hold(7, "Blocked"), go(8, "PR created"));
  return (
    wf(8) +
    join("Actionable findings") +
    wf(9) +
    sw(hold(9, "Patch pending")) +
    '<div style="height:20px"></div>' +
    out("Only for marked Paperlens remediations") +
    join("After review") +
    wf(10) +
    sw(
      go(9, "Findings persist"),
      go(10, "Stale SHA"),
      hold(10, "CI pending or blocked"),
    ) +
    join("Evidence current") +
    out("Review criteria met · PR stays open", "good")
  );
}
function render(anchor) {
  let old = anchor && $(anchor)?.getBoundingClientRect().top;
  $("#count").textContent =
    focus < 0
      ? "· " +
        groups.length +
        " phases / " +
        flow.allowedWorkflowIds.length +
        " workflows" +
        (binding ? " + intake" : "")
      : " / " + names[focus];
  $("#canvas").innerHTML =
    (focus < 0
      ? ""
      : '<div class="bar"><button class="back" onclick="leave()">← Back to full canvas</button></div>') +
    names
      .map((n, i) => {
        if (focus >= 0 && focus !== i) return "";
        let o = phases.has(i);
        return (
          (i && focus < 0
            ? !issue
              ? phaseJoin(i)
              : i === 1
                ? '<div class="join handoff"><span>' + handoff + "</span></div>"
                : join(
                    [
                      "",
                      "",
                      "Analysis needed",
                      "Actionable design",
                      "Implementation PR",
                    ][i],
                  )
            : "") +
          '<div class="phase ' +
          (o ? "open " : "") +
          (phase === i ? "active" : "") +
          '" id="p' +
          i +
          '" ' +
          style(i) +
          '><button class="ph" aria-expanded="' +
          o +
          '" onclick="toggleP(' +
          i +
          ')"><span class="num">' +
          num(i) +
          "</span><strong>" +
          n +
          '</strong><span class="push">' +
          (issue
            ? phasesText[i]
            : groups[i].length === 1
              ? W[groups[i][0]].steps.length +
                (W[groups[i][0]].steps.length === 1 ? " step" : " steps")
              : groups[i].length + " workflows") +
          '</span><span class="plus">' +
          (o ? "−" : "+") +
          "</span></button>" +
          (o ? '<div class="inside">' + inside(i) + "</div>" : "") +
          "</div>"
        );
      })
      .join("") +
    (issue && focus < 0
      ? join() + '<div class="end">✓ &nbsp; Record outcome · no merge</div>'
      : "");
  side();
  rails();
  if (old !== undefined && anchor && $(anchor))
    $("#scroll").scrollTop += $(anchor).getBoundingClientRect().top - old;
}
function rails() {
  let svg = $("#rails"),
    base = $("#world").getBoundingClientRect(),
    z = base.width / $("#world").offsetWidth;
  let box = (s) => {
    let b = $(s).getBoundingClientRect();
    return {
      l: (b.left - base.left) / z,
      r: (b.right - base.left) / z,
      y: (b.top - base.top) / z + 31,
      b: (b.bottom - base.top) / z,
    };
  };
  let paths =
    '<defs><marker id="tip" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L8 4L0 8" fill="#7187a6"/></marker></defs>';
  function wire(a, b, right, label, c, off = 36, dashed = false) {
    let f = box(a),
      t = box(b),
      sign = right ? 1 : -1,
      x = right ? f.r : f.l,
      end = right ? t.r : t.l,
      xx = x + sign * off,
      y = f.y,
      yy = t.y;
    paths +=
      '<path d="M' +
      x +
      " " +
      y +
      " H" +
      xx +
      " V" +
      yy +
      " H" +
      (end + sign * 2) +
      '" stroke="' +
      c +
      '" fill="none" stroke-width="1.6" stroke-linejoin="round" ' +
      (dashed ? 'stroke-dasharray="5 4"' : "") +
      ' marker-end="url(#tip)"/>';
    let mid = (y + yy) / 2;
    paths +=
      '<g transform="translate(' +
      xx +
      " " +
      mid +
      ") rotate(" +
      (right ? 90 : -90) +
      ')"><rect x="' +
      (-label.length * 3.3 - 5) +
      '" y="-9" width="' +
      (label.length * 6.6 + 10) +
      '" height="18" fill="#f5f8fc" rx="5"/><text text-anchor="middle" y="4" fill="' +
      c +
      '" font-size="12">' +
      label +
      "</text></g>";
  }
  if (issue && focus < 0) {
    wire("#p1", "#p3", false, "Existing plan", "#647997", 38, true);
    wire("#p1", "#p4", true, "Existing PR", "#647997", 40, true);
  }
  if (issue && $("#w8")) {
    wire("#w9", "#w8", true, "New head", "#305dce", 28);
    wire("#w8", "#w10", false, "Marked PR", "#596eaa", 22, true);
    wire("#w8", "#p4 .good", false, "Ordinary PR passes", "#22826e", 43, true);
  }
  svg.setAttribute("width", $("#world").offsetWidth);
  svg.setAttribute("height", $("#world").offsetHeight);
  svg.innerHTML = paths;
}
function side() {
  $(".tabs").innerHTML = ["Inspect", "Outline"]
    .map(
      (n, i) =>
        '<button class="' +
        (tab === i ? "on" : "") +
        '" onclick="tab=' +
        i +
        ';side()">' +
        n +
        "</button>",
    )
    .join("");
  let h = "",
    w = W[work],
    r = w?.steps[step],
    panel = (t) => '<div class="panel"><div class="caps">' + t + "</div>",
    item = (i) =>
      '<button class="jump ' +
      (work === i ? "sel" : "") +
      '" onclick="jump(' +
      i +
      ')"><span style="color:' +
      colors[owner(i)] +
      '">⬡</span>' +
      W[i].name +
      "<small>" +
      W[i].steps.length +
      "</small></button>";
  function exits(i) {
    return (
      '<div class="result">' +
      W[i].name +
      '</div><div class="decision">' +
      edges(i)
        .map(([t, d]) =>
          typeof d === "number"
            ? '<button onclick="jump(' +
              d +
              ')"><small>' +
              t +
              "</small>→ " +
              W[d].name +
              "</button>"
            : "<details><summary>" + t + "</summary><p>" + d + "</p></details>",
        )
        .join("") +
      "</div>"
    );
  }
  if (tab === 1)
    h = names
      .map(
        (n, i) =>
          panel(
            '<button onclick="locate(' +
              i +
              ')">' +
              num(i) +
              " · " +
              n +
              "</button>",
          ) +
          groups[i].map(item).join("") +
          "</div>",
      )
      .join("");
  else {
    h =
      '<div class="bar" style="margin-top:22px"><span class="caps">' +
      num(phase) +
      " / " +
      names[phase] +
      '</span><button class="back push" onclick="' +
      (focus < 0 ? "isolate()" : "leave()") +
      '">' +
      (focus < 0 ? "Focus phase ↗" : "← Full canvas") +
      "</button></div><h2>" +
      (r ? r.name : w ? w.name : names[phase]) +
      "</h2>";
    if (r)
      h +=
        '<div class="key">' +
        r.key +
        " · " +
        r.kind +
        '</div><div class="hint">' +
        r.note +
        "</div><p>Step " +
        (step + 1) +
        " of " +
        w.steps.length +
        " in " +
        w.name +
        "</p>" +
        panel("Execution order") +
        w.steps
          .map((a, j) =>
            !matches(a)
              ? ""
              : '<button class="jump ' +
                (step === j ? "sel" : "") +
                '" onclick="inspect(' +
                work +
                "," +
                j +
                ',false,true)">' +
                num(j) +
                " &nbsp; " +
                a.name +
                "</button>",
          )
          .join("") +
        "</div>";
    h +=
      "<p>" +
      (issue ? (w ? text[work] : summary[phase]) : description()) +
      "</p>";
    if (
      binding &&
      groups[phase].some((i) => W[i].id === "code-review") &&
      (!w || ["code-review", "fix-review-comments"].includes(w.id))
    )
      h += reviewPolicy();
    if (w) {
      if (w.agents.length)
        h +=
          '<div class="hint">Workflow roles · ' +
          w.agents.join(", ") +
          "</div>";
      h += panel("After this workflow") + exits(work) + "</div>";
    } else
      h +=
        panel("Workflows · steps") +
        groups[phase].map(item).join("") +
        "</div>" +
        (!issue
          ? ""
          : panel("Possible outcomes") +
            [
              "Authorized handoff, denied request or fresh request after reopening.",
              "Triage, out-of-scope closure, wait for input or end with a blocker.",
              "Clarify, investigate, split the issue or produce an actionable design.",
              "A linked PR with a summary and validation notes, or a reported blocker.",
              "Complete with a reviewed PR, return to fixes, verify a security fix or report a blocker.",
            ][phase] +
            "</div>");
    h +=
      '<div class="hint">Select a workflow to expand its steps and follow its exits.</div>';
  }
  $("#detail").innerHTML =
    h +
    '<div class="panel muted">' +
    (snapshot.candidate ? "Candidate · Baseline " : "Published snapshot · ") +
    escapeText(snapshot.verifiedAt) +
    "<br>" +
    flow.limits.steps +
    " steps per instance · " +
    flow.limits.repeats +
    " visits per workflow<br>Parallel limit · " +
    flow.limits.parallel +
    " · No live execution</div>";
  $("aside").scrollTop = 0;
}
function set(i, w = -1, j = -1) {
  phase = i;
  work = w;
  step = j;
  tab = 0;
}
function toggleP(i) {
  set(i);
  if (phases.has(i)) phases.delete(i);
  else phases.add(i);
  render("#p" + i);
}
function toggleW(i) {
  set(owner(i), i);
  if (workers.has(i)) workers.delete(i);
  else workers.add(i);
  render("#w" + i);
}
function inspect(i, j, show = false, scroll = false) {
  set(owner(i), i, j);
  render("#w" + i);
  if (show) $(".decision").scrollIntoView({ block: "nearest" });
  if (scroll) reveal("#w" + i + " .step.sel");
}
function reveal(s) {
  let a = $(s).getBoundingClientRect(),
    b = $("#scroll").getBoundingClientRect();
  $("#scroll").scrollTop += a.top - b.top - 35;
}
function locate(i) {
  if (focus !== i && focus >= 0) leave();
  set(i);
  phases.add(i);
  render();
  reveal("#p" + i);
}
function jump(i) {
  view(false);
  if (focus >= 0 && focus !== owner(i)) leave();
  locate(owner(i));
  set(owner(i), i);
  workers.add(i);
  render();
  reveal("#w" + i);
}
function isolate() {
  save = {
    phases: new Set(phases),
    workers: new Set(workers),
    filter: $("#filter").value,
    prior,
    top: $("#scroll").scrollTop,
  };
  prior = null;
  focus = phase;
  phases.add(phase);
  if (issue && phase === 3) workers.add(7);
  render();
  $("#scroll").scrollTop = 0;
}
function leave() {
  if (!save) return;
  focus = -1;
  phases = save.phases;
  workers = save.workers;
  $("#filter").value = save.filter;
  prior = save.prior;
  set(phase);
  render();
  $("#scroll").scrollTop = save.top;
  save = null;
}
function expand(level) {
  phases = new Set(level ? names.map((_, i) => i) : []);
  workers = new Set(level === 2 ? W.map((_, i) => i) : []);
  set(focus < 0 ? 0 : focus);
  render();
  $("#scroll").scrollTop = 0;
}
function scale() {
  $("#world").style.zoom = $("#zoom").value;
  rails();
}
function view(m) {
  history.replaceState(
    null,
    "",
    m ? "#map" : location.pathname + location.search,
  );
  document.body.classList.toggle("map", m);
  $("#train").classList.toggle("on", m);
  $("#nested").classList.toggle("on", !m);
  $("#title").innerHTML = title + (m ? " · Route map" : "");
  if (m) map();
  else rails();
}
window.onresize = () => {
  if (!document.body.classList.contains("map")) rails();
};
const examples = [
  "All routes",
  "Design → PR → review",
  "Reuse a posted plan",
  "Review an existing PR",
  "Clarify requirements",
  "Investigate a regression",
  "Split the parent issue",
  "Review needs fixes",
  "Verify a security fix",
  "Security fix needs work",
  "Stop at scope",
];
$("#examples").innerHTML = (
  issue
    ? examples
    : [
        "All transitions",
        ...links.map(
          ([a, b, when]) =>
            W[a].name + " → " + W[b].name + " · " + when.replaceAll("-", " "),
        ),
      ]
)
  .map((n) => "<option>" + n + "</option>")
  .join("");
function map() {
  if (!issue) return routeMap();
  let e = $("#examples").selectedIndex,
    t = (x, y, s, c = "#c9d9eb", size = 16, a = "middle") =>
      '<text x="' +
      x +
      '" y="' +
      y +
      '" fill="' +
      c +
      '" font-size="' +
      size +
      '" text-anchor="' +
      a +
      '">' +
      s +
      "</text>",
    c = ["#55d7bd", "#6eb3ff", "#caa0ff", "#ffba78", "#8ba4ff"],
    s =
      t(50, 54, "ISSUE TO PR  /  ROUTE MAP", "#9eb4d0", 14, "start") +
      t(
        1370,
        54,
        "Select a station to expand its workflow ↗",
        "#c7d6e8",
        16,
        "end",
      );
  function link(d, i, a) {
    s +=
      '<path d="' +
      d +
      '" fill="none" stroke="' +
      (!e || a.includes(e) ? c[i] : "#34495f") +
      '" stroke-width="' +
      (!e || a.includes(e) ? 6 : 3) +
      '" stroke-linejoin="round" stroke-linecap="round"/>';
  }
  function station(i, x, y, label, dy = -30) {
    let color = c[owner(i)];
    s +=
      '<g role="button" tabindex="0" onclick="jump(' +
      i +
      ')" onkeydown="if(event.key===\'Enter\')this.onclick()"><rect fill="transparent" x="' +
      (x - 39) +
      '" y="' +
      (y + Math.min(-16, dy - 17)) +
      '" width="78" height="' +
      (Math.abs(dy) + 34) +
      '"/><circle cx="' +
      x +
      '" cy="' +
      y +
      '" r="12" fill="#101d2c" stroke="' +
      color +
      '" stroke-width="4"/><circle cx="' +
      x +
      '" cy="' +
      y +
      '" r="5" fill="' +
      color +
      '"/>' +
      t(x, y + dy, label, "white", 17) +
      "</g>";
  }
  names.forEach(
    (n, i) =>
      (s +=
        '<g role="button" tabindex="0" onclick="view(false);locate(' +
        i +
        ')" onkeydown="if(event.key===\'Enter\')this.onclick()"><rect x="' +
        (48 + i * 268) +
        '" y="88" width="251" height="53" rx="9" fill="#1b2e44"/>' +
        t(68 + i * 268, 121, num(i) + "   " + n, c[i], 17, "start") +
        "</g>"),
  );
  link("M85 373H219", 0, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
  link("M219 373H357", 1, [1, 2, 3, 4, 5, 6, 7, 8, 9]);
  link("M219 373V522", 1, [10]);
  link("M357 373L506 224H668L817 373", 2, [4]);
  link("M357 373L449 281H644L736 373", 2, [5]);
  link("M357 373L464 480H575", 2, [6]);
  link("M357 373H817", 2, [1, 7, 8, 9]);
  link("M357 373L534 550H754L931 373", 1, [2]);
  link("M357 373L598 614H842L1083 373", 1, [3]);
  link("M817 373H931", 3, [1, 4, 5, 7, 8, 9]);
  link("M931 373H1083", 4, [1, 2, 4, 5, 7, 8, 9]);
  link("M1083 373L1216 240H1322V373H1083", 4, [7, 9]);
  link("M1083 373L1229 519H1322", 4, [8, 9]);
  link("M1322 519H1374V240H1322", 4, [9]);
  station(0, 85, 373, "Intake");
  station(1, 219, 373, "Scope");
  station(2, 357, 373, "Triage", 44);
  station(3, 584, 224, "Requirements");
  station(4, 545, 281, "Root cause", 43);
  station(5, 575, 480, "Breakdown", 41);
  station(6, 817, 373, "Design", 44);
  station(7, 931, 373, "Create PR");
  station(8, 1083, 373, "Review", 45);
  station(9, 1322, 240, "Fix comments");
  station(10, 1322, 519, "Verify fix", 43);
  s +=
    t(219, 556, "Wait or end") +
    t(644, 541, "Existing plan") +
    t(720, 644, "Existing PR") +
    t(1218, 358, "← New head") +
    t(1246, 475, "Marked PR") +
    t(1280, 603, "↑ Findings persist") +
    t(49, 711, "Example  /  " + examples[e], "#ffffff", 21, "start") +
    t(
      1372,
      711,
      "Select a workflow to see conditions and stops",
      "#aec1db",
      15,
      "end",
    );
  $("#map").innerHTML = '<svg viewBox="0 0 1420 760">' + s + "</svg>";
}

for (const kind of new Set(W.flatMap((w) => w.steps.map((r) => r.kind)))) {
  $("#filter").add(new Option(kind, kind));
}
// The compact views follow allowed workflows and declared routes. Workflow
// order in a phase is visual only. Only an edge indicates a possible dispatch.
function nextSteps(i) {
  const paths = links
    .filter(([a]) => a === i)
    .map(([a, b, when]) => [
      a === 0 && binding ? label(when) : when.replaceAll("-", " "),
      b,
    ]);
  const id = W[i].id;
  if (id === "assess-repository-scope")
    paths.push(
      ["Verified conflict", "End after confirmed closure."],
      [
        "Failed or missing decision",
        "End this instance without downstream work.",
      ],
      ["Uncertain or stale decision", "Wait for a maintainer."],
    );
  if (i === 0)
    paths.push(["Authorization denied", "Stop before downstream work."]);
  if (!binding && i === W.length - 1)
    paths.push([
      "Report result",
      "End the standalone request. No delivery loop starts.",
    ]);
  if (binding && id === "code-review" && flow.id === "pr-to-ready")
    paths.push([
      "No actionable findings",
      "Confirm green checks and review on the same current head. Leave the PR open.",
    ]);
  if (binding && id === "fix-review-comments")
    paths.push([
      "Patch only",
      binding.review.patch === "await-application"
        ? "Wait for application before a fresh review."
        : "Only a qualifying direct fork denial allows isolated delivery. Otherwise stop blocked.",
    ]);
  if (id === "verify-and-merge-pr-to-main")
    paths.push([
      "GitHub confirms a merge SHA",
      "Record the merge commit and PR URL. Otherwise report unresolved blockers.",
    ]);
  if (id === "verify-ci")
    paths.push([
      "Pending or inconclusive",
      "One pending recheck per head. Stop blocked without current green evidence or actionable failed jobs.",
    ]);
  return paths;
}
function reviewPolicy() {
  const policy = binding.review;
  const clean = {
    "check-ready-evidence": "Recheck CI and leave the PR open.",
    "check-issue-completion":
      "Check issue coverage and any required security proof.",
    "verify-and-merge-pr-to-main":
      "Require fresh approval and run the dedicated merge verifier.",
  };
  const budget = {
    "five-combined-ci-and-review": "Five fixes shared across CI and review.",
    "two-review-fixes": "At most two review fixes.",
    "remaining-instance-limits":
      "Stay within the instance and workflow limits.",
  };
  return (
    '<div class="hint"><strong>After a clean review</strong><p>' +
    clean[policy.clean] +
    "</p><strong>After a push</strong><p>" +
    W.find((w) => w.id === policy.pushed).name +
    " on the new head.</p>" +
    budget[policy.fixBudget] +
    "</div>" +
    Object.keys(snapshot.phaseModel.delivery)
      .filter((id) => id !== flowId)
      .map(
        (id) =>
          '<a class="jump back" href="phases.html?flow=' +
          encodeURIComponent(id) +
          '&amp;review=1">Compare · ' +
          escapeText(snapshot.orchestrations[id].name) +
          " ↗</a>",
      )
      .join("")
  );
}
function description() {
  const ids = groups[phase].map((i) => W[i].id);
  if (binding && ids.includes("code-review"))
    return "Review the current head and address only scoped, actionable findings.";
  if (!binding)
    return (
      "One authorized request. Only the selected job may run after intake" +
      (groups.length > 2 ? " and scope" : "") +
      "."
    );
  if (!phase)
    return "Authorization precedes the orchestration. The trusted label starts scope assessment.";
  return "Follow the labeled transitions. A workflow result alone does not authorize the next action.";
}
function phaseJoin(i) {
  const incoming = links.filter(
    ([a, b]) => owner(a) === i - 1 && owner(b) === i,
  );
  if (!incoming.length) return '<div style="height:32px"></div>';
  if (binding && i === 1)
    return (
      '<div class="join handoff"><span>' +
      label(incoming[0][2]) +
      "</span></div>"
    );
  return join(
    incoming.length === 1 && incoming[0][2].length < 36
      ? incoming[0][2].replaceAll("-", " ")
      : "Conditional",
  );
}
function phaseContent(i) {
  const events = binding ? W[0].triggers : flow.entryTriggers;
  const triggers = events.map((t) => {
    const value = (k) => t.conditions?.rules?.find((r) => r.field === k)?.value;
    const command = value("comment.body")?.match(/\/[a-z0-9-]+/i)?.[0];
    return (
      '<span class="trigger">ϟ ' +
      t.event.replaceAll("_", " ") +
      (command ? " · " + command : "") +
      (value("label.added") ? " " + label(value("label.added")) : "") +
      "</span>"
    );
  });
  return (
    (i === 0
      ? '<div class="switch">' +
        triggers.join("") +
        "</div>" +
        join("Verify request")
      : "") +
    groups[i]
      .map((j, k) => {
        const prev = groups[i][k - 1];
        const edge = links.find(([a, b]) => a === prev && b === j);
        return (
          (edge ? join(edge[2].replaceAll("-", " ")) : "") +
          wf(j) +
          sw(
            ...nextSteps(j).map(([condition, d]) =>
              typeof d === "number"
                ? go(d, condition + " → " + W[d].name)
                : hold(j, condition),
            ),
          )
        );
      })
      .join("")
  );
}
function routeMap() {
  const palette = ["#55d7bd", "#6eb3ff", "#caa0ff", "#ffba78", "#8ba4ff"];
  const y = (i) => 110 + 92 * i,
    x = 420;
  const selected = $("#examples").selectedIndex - 1;
  const station = (i) =>
    '<g role="button" tabindex="0" onclick="jump(' +
    i +
    ')" onkeydown="if(event.key===\'Enter\')this.onclick()"><rect x="402" y="' +
    (y(i) - 30) +
    '" width="655" height="68" fill="transparent"/><circle cx="420" cy="' +
    y(i) +
    '" r="13" stroke="' +
    palette[owner(i)] +
    '" stroke-width="5" fill="#101d2c"/><text x="463" y="' +
    (y(i) - 7) +
    '" fill="' +
    palette[owner(i)] +
    '" font-size="14">' +
    names[owner(i)] +
    '</text><text x="463" y="' +
    (y(i) + 21) +
    '" fill="white" font-size="22">' +
    W[i].name +
    "</text></g>";
  const tracks = links.map(([a, b, when], i) => {
    const active = selected < 0 || selected === i;
    const color = active ? palette[owner(a)] : "#354961";
    const lane = 380 - 28 * i;
    const direct = b === a + 1;
    const d = direct
      ? "M420 " + y(a) + "V" + y(b)
      : "M420 " +
        y(a) +
        " L" +
        (x - 25) +
        " " +
        (y(a) - 25) +
        " H" +
        lane +
        " V" +
        (y(b) + 25) +
        " H395 L420 " +
        y(b);
    const arrow = direct
      ? "M413 " + (y(b) - 28) + "l7 12 7 -12Z"
      : "M374 " + (y(b) + 18) + "l12 7 -12 7Z";
    return (
      "<g><title>" +
      W[a].name +
      " → " +
      W[b].name +
      " · " +
      when +
      '</title><path d="' +
      d +
      '" fill="none" stroke="' +
      color +
      '" stroke-width="' +
      (active ? 5 : 2) +
      '" stroke-linejoin="round"/><path d="' +
      arrow +
      '" fill="' +
      color +
      '"/></g>'
    );
  });
  const detail = links[selected];
  if (detail) tracks.push(tracks.splice(selected, 1)[0]);
  $("#map").innerHTML =
    '<svg viewBox="0 0 1180 ' +
    (y(W.length - 1) + 100) +
    '"><text x="60" y="44" fill="#b4c6dc" font-size="17">' +
    (detail
      ? detail[2].replaceAll("-", " ")
      : "Choose a transition above or select a station for details") +
    "</text>" +
    tracks.join("") +
    W.map((_, i) => station(i)).join("") +
    "</svg>";
}

render();
if (location.hash === "#map") view(true);
else if (binding && new URLSearchParams(location.search).has("review"))
  locate(owner(W.findIndex((w) => w.id === "code-review")));
