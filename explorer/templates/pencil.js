// The build embeds the unmodified font and license so SVGs also work offline.
window.makePencil = function makePencil(svg) {
  const font = /* FONT_DATA */ "";
  const license = /* FONT_LICENSE */ "";
  const paper = "url(#sketch-paper)";
  const ink = "#333333";

  function definitions() {
    const defs = svg("defs");
    defs.append(svg("style", {}, `@font-face{font-family:FactoryHand;src:url(data:font/ttf;base64,${font}) format("truetype")}`));
    defs.append(svg("metadata", {}, license));
    const grain = svg("filter", { id: "sketch-grain", x: 0, y: 0, width: 1, height: 1 });
    grain.append(svg("feTurbulence", { type: "fractalNoise", baseFrequency: ".78", numOctaves: 3, stitchTiles: "stitch" }),
      svg("feColorMatrix", { type: "saturate", values: 0 }));
    const tile = svg("pattern", { id: "sketch-paper", width: 160, height: 160, patternUnits: "userSpaceOnUse" });
    tile.append(svg("rect", { width: 160, height: 160, fill: "#fcfcfc" }),
      svg("rect", { width: 160, height: 160, filter: "url(#sketch-grain)", opacity: .19 }));
    const hatch = svg("pattern", { id: "sketch-hatch", width: 11, height: 11, patternUnits: "userSpaceOnUse" });
    hatch.append(svg("path", { d: "M-2 3L4 -2M-2 9L10 -2M1 12L13 2M6 13L13 7", stroke: ink, "stroke-width": 1.3 }));
    defs.append(grain, tile, hatch);
    return defs;
  }

  // Seed offsets with the node ID. Panning, hovering and re-exporting must
  // never change the shape of a stroke.
  function box(group, n, selected) {
    let seed = 7;
    for (const c of n.id) seed = Math.imul(seed, 31) + c.charCodeAt(0);
    function offset() {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      return Math.round((seed / 2 ** 32 - .5) * 42) / 10;
    }
    const { width: w, height: h } = n;
    function outline() {
      return `M2 ${offset()} Q${w / 2} ${offset()} ${w - 2} ${offset()}
        Q${w + 1} 0 ${w} 4 Q${w + offset()} ${h / 2} ${w + offset()} ${h - 2}
        Q${w} ${h + 1} ${w - 4} ${h} Q${w / 2} ${h + offset()} 2 ${h + offset()}
        Q-1 ${h} 0 ${h - 4} Q${offset()} ${h / 2} ${offset()} 2 Z`;
    }
    group.append(svg("path", { d: outline(), transform: selected ? "translate(6 6)" : "translate(4 4)",
      fill: "url(#sketch-hatch)", opacity: selected ? .95 : .52 }));
    group.append(svg("path", { d: outline(), fill: paper, stroke: ink, "stroke-width": selected ? 3 : 1.6,
      class: "pencil-border", "stroke-linejoin": "round" }));
    group.append(svg("path", { d: outline(), fill: "none", stroke: ink, opacity: .58, "stroke-width": 1 }));
    if (selected) group.append(svg("path", { d: outline(), transform: `translate(-3 -3) scale(${1 + 6/w} ${1 + 6/h})`,
      fill: "none", stroke: ink, "stroke-width": 1.3 }));
  }

  function arrow() {
    return svg("path", { d: "M1 1 Q6 4 10 5.5 L1 10 M2 2 L9 5", stroke: ink,
      "stroke-width": 1.7, "stroke-linecap": "round", fill: "none" });
  }
  return { definitions, box, arrow, paper, ink };
};
