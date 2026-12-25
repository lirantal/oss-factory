const fs = require("node:fs/promises");
const path = require("node:path");
const { createWorker } = require("tesseract.js");
const training = require("@tesseract.js-data/eng");

function dimensions(buffer) {
  if (buffer.length >= 24 && buffer.subarray(0, 8).equals(Buffer.from("89504e470d0a1a0a", "hex"))) {
    return [buffer.readUInt32BE(16), buffer.readUInt32BE(20)];
  }
  if (buffer.length < 4 || buffer.readUInt16BE(0) !== 0xffd8) return [];
  let offset = 2;
  while (offset + 4 < buffer.length && buffer[offset] === 0xff) {
    const marker = buffer[offset + 1];
    if (marker === 0xff) {
      offset++;
      continue;
    }
    const length = buffer.readUInt16BE(offset + 2);
    if (marker === 0xda || marker === 0xd9 || length < 2 || offset + 2 + length > buffer.length) break;
    if ([0xc0, 0xc1, 0xc2].includes(marker) && length >= 7) {
      return [buffer.readUInt16BE(offset + 7), buffer.readUInt16BE(offset + 5)];
    }
    offset += 2 + length;
  }
  return [];
}

async function recognize() {
  const [directory, ...names] = process.argv.slice(2);
  const worker = await createWorker("eng", 1, {
    langPath: training.langPath,
    corePath: path.dirname(require.resolve("tesseract.js-core")),
    cacheMethod: "none",
    gzip: true,
  });
  try {
    for (const name of names) {
      if (!/^image-[1-6]\.(?:png|jpeg|webp)$/.test(name)) throw Error("Unexpected screenshot filename");
      try {
        const image = await fs.readFile(path.join(directory, name));
        const [width, height] = dimensions(image);
        if (!(width > 0 && height > 0 && width * height <= 12_000_000)) continue;
        const { data } = await worker.recognize(image);
        const text = data.text.replace(/\u0000/g, "").trim().slice(0, 4000);
        if (text) {
          const stem = name.split(".")[0];
          await fs.writeFile(path.join(directory, stem + ".ocr.txt"), text, {flag: "wx", mode: 0o600});
        }
      } catch {
        // A corrupt or unsupported image has no usable transcript.
      }
    }
  } finally {
    await worker.terminate();
  }
}

recognize().catch(() => { process.exitCode = 1; });
