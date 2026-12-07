// AURELION — The Unfinished Sigil (Astral Age Sprint entry).
//
// The entry hands in keyframes.jpg: the sheet of 8 stills sampled from
// video.mp4 with make.fun's exact ffmpeg commands. This program copies
// that sheet to /output/entry.png and prints the path. The video itself
// was made by make_video.py (see README) and ships in this repository
// as video.mp4.
//
// Run:  node main.ts             (writes /output/entry.png)
//       node main.ts --self-test (validates the sheet, writes nothing)

import { copyFileSync, existsSync, mkdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const SHEET = join(HERE, "keyframes.jpg");
const MAX_BYTES = 1_048_576; // gate cap: 1 MiB
const MAX_DIM = 1024; // gate cap: 1024 x 1024

function fail(message: string): never {
  throw new Error(message);
}

function checkSheetExists(): void {
  if (!existsSync(SHEET)) fail("keyframes.jpg is missing from the repository root");
}

function checkSheetSize(): void {
  const size = statSync(SHEET).size;
  if (size === 0) fail("keyframes.jpg is empty");
  if (size > MAX_BYTES) fail(`keyframes.jpg is ${size} bytes, over the 1 MiB gate cap`);
}

function jpegDimensions(buf: Buffer): { width: number; height: number } {
  if (buf.length < 4 || buf[0] !== 0xff || buf[1] !== 0xd8) {
    fail("keyframes.jpg is not a JPEG (missing FFD8 signature)");
  }
  let i = 2;
  while (i + 9 < buf.length) {
    if (buf[i] !== 0xff) fail("keyframes.jpg has a corrupt JPEG marker stream");
    const marker = buf[i + 1];
    if (marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc) {
      return { height: buf.readUInt16BE(i + 5), width: buf.readUInt16BE(i + 7) };
    }
    i += 2 + buf.readUInt16BE(i + 2);
  }
  fail("keyframes.jpg carries no JPEG frame header");
}

function checkSheetDimensions(): void {
  const { width, height } = jpegDimensions(readFileSync(SHEET));
  if (width > MAX_DIM || height > MAX_DIM) {
    fail(`keyframes.jpg is ${width}x${height}, over the ${MAX_DIM}x${MAX_DIM} gate cap`);
  }
}

function selfTest(): void {
  checkSheetExists();
  checkSheetSize();
  checkSheetDimensions();
  const { width, height } = jpegDimensions(readFileSync(SHEET));
  console.log(`self-test ok: keyframes.jpg ${width}x${height}, ${statSync(SHEET).size} bytes`);
}

function main(): void {
  if (process.argv.includes("--self-test")) {
    selfTest();
    return;
  }
  checkSheetExists();
  checkSheetSize();
  checkSheetDimensions();
  const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";
  mkdirSync(outDir, { recursive: true });
  const out = join(outDir, "entry.png");
  copyFileSync(SHEET, out);
  console.log(out);
}

main();
