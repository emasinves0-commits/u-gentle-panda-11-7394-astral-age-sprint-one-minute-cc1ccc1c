import { createHash } from "node:crypto";
import {
  chmodSync,
  copyFileSync,
  existsSync,
  mkdirSync,
  readFileSync,
  statSync,
} from "node:fs";
import { dirname, join, resolve } from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";

const SHEET_FILE_NAME = "keyframes.jpg";
const VIDEO_FILE_NAME = "video.mp4";
const OUTPUT_FILE_NAME = "entry.png";
const OUTPUT_DIR_ENV = "MAKEFUN_OUTPUT_DIR";
const DEFAULT_OUTPUT_DIR = "/output";

const EXPECTED_WIDTH = 1004;
const EXPECTED_HEIGHT = 886;
const GRID_COLUMNS = 4;
const GRID_ROWS = 2;
const GRID_CELL_COUNT = GRID_COLUMNS * GRID_ROWS;

const MAX_SHEET_BYTES = 1048576;
const MIN_VIDEO_BYTES = 1048576;
const OUTPUT_FILE_MODE = 0o644;

const JPEG_MARKER_PREFIX = 0xff;
const JPEG_SOI_SECOND_BYTE = 0xd8;
const JPEG_EOI_SECOND_BYTE = 0xd9;
const JPEG_SOS_SECOND_BYTE = 0xda;
const JPEG_SOF0_SECOND_BYTE = 0xc0;
const JPEG_SOF2_SECOND_BYTE = 0xc2;
const JPEG_TEM_SECOND_BYTE = 0x01;

const EXPECTED_SHEET_SHA256 =
  "0550bc767160c4469ac265dd94d4b95278cd5993aa06c69e3ed4408c791e5a4a";
const EXPECTED_JPEG_PRECISION = 8;

const MIN_DISTINCT_BYTES_PER_CELL = 24;
const MIN_CELL_VARIANCE = 64;
const MAX_SAMPLES_PER_CELL = 4096;

interface JpegInfo {
  width: number;
  height: number;
  precision: number;
  sofMarker: number;
  segmentCount: number;
  scanDataOffset: number;
}

interface CellRect {
  index: number;
  column: number;
  row: number;
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

interface CellStats {
  index: number;
  sampleCount: number;
  distinctBytes: number;
  mean: number;
  variance: number;
  entropyBits: number;
  varied: boolean;
}

interface CheckResult {
  name: string;
  passed: boolean;
  detail: string;
}

function moduleDirectory(): string {
  const modulePath = fileURLToPath(import.meta.url);
  return dirname(modulePath);
}

function assetPath(fileName: string): string {
  return join(moduleDirectory(), fileName);
}

function sheetPath(): string {
  return assetPath(SHEET_FILE_NAME);
}

function videoPath(): string {
  return assetPath(VIDEO_FILE_NAME);
}

function outputDirectory(): string {
  const fromEnv = process.env[OUTPUT_DIR_ENV];
  if (fromEnv !== undefined && fromEnv.trim().length > 0) {
    return resolve(fromEnv.trim());
  }
  return DEFAULT_OUTPUT_DIR;
}

function outputEntryPath(): string {
  return join(outputDirectory(), OUTPUT_FILE_NAME);
}

function formatBytes(byteCount: number): string {
  if (byteCount < 1024) {
    return `${byteCount} B`;
  }
  const kib = byteCount / 1024;
  if (kib < 1024) {
    return `${kib.toFixed(1)} KiB (${byteCount} B)`;
  }
  const mib = kib / 1024;
  return `${mib.toFixed(2)} MiB (${byteCount} B)`;
}

function sha256Hex(data: Buffer): string {
  return createHash("sha256").update(data).digest("hex");
}

function readAssetOrThrow(path: string, label: string): Buffer {
  if (!existsSync(path)) {
    throw new Error(`${label} not found: ${path}`);
  }
  const stats = statSync(path);
  if (!stats.isFile()) {
    throw new Error(`${label} is not a regular file: ${path}`);
  }
  return readFileSync(path);
}

function isStandaloneMarker(secondByte: number): boolean {
  if (secondByte === JPEG_TEM_SECOND_BYTE) {
    return true;
  }
  if (secondByte >= 0xd0 && secondByte <= JPEG_SOI_SECOND_BYTE) {
    return true;
  }
  return secondByte === JPEG_EOI_SECOND_BYTE;
}

function isStartOfFrameMarker(secondByte: number): boolean {
  return (
    secondByte === JPEG_SOF0_SECOND_BYTE ||
    secondByte === JPEG_SOF2_SECOND_BYTE
  );
}

function parseJpegInfo(data: Buffer): JpegInfo {
  if (data.length < 4) {
    throw new Error("JPEG data too short to contain a header");
  }
  if (data[0] !== JPEG_MARKER_PREFIX || data[1] !== JPEG_SOI_SECOND_BYTE) {
    throw new Error("JPEG SOI marker (FFD8) missing at offset 0");
  }

  let offset = 2;
  let segmentCount = 0;
  let found: JpegInfo | null = null;

  while (offset < data.length - 1) {
    if (data[offset] !== JPEG_MARKER_PREFIX) {
      throw new Error(`Expected JPEG marker prefix at offset ${offset}`);
    }
    let marker = data[offset + 1];
    let markerOffset = offset;
    while (marker === JPEG_MARKER_PREFIX && markerOffset + 2 < data.length) {
      markerOffset += 1;
      marker = data[markerOffset + 1];
    }
    offset = markerOffset + 2;
    segmentCount += 1;

    if (marker === JPEG_EOI_SECOND_BYTE) {
      break;
    }
    if (marker === JPEG_SOS_SECOND_BYTE) {
      if (found === null) {
        throw new Error("JPEG scan data started before any SOF segment");
      }
      found.scanDataOffset = offset;
      found.segmentCount = segmentCount;
      return found;
    }
    if (isStandaloneMarker(marker)) {
      continue;
    }
    if (offset + 2 > data.length) {
      throw new Error(`Truncated JPEG segment length at offset ${offset}`);
    }
    const segmentLength = data.readUInt16BE(offset);
    if (segmentLength < 2) {
      throw new Error(`Invalid JPEG segment length ${segmentLength}`);
    }
    if (isStartOfFrameMarker(marker)) {
      if (offset + 7 > data.length) {
        throw new Error("Truncated JPEG SOF segment");
      }
      const precision = data[offset + 2];
      const height = data.readUInt16BE(offset + 3);
      const width = data.readUInt16BE(offset + 5);
      found = {
        width,
        height,
        precision,
        sofMarker: marker,
        segmentCount,
        scanDataOffset: -1,
      };
    }
    offset += segmentLength;
  }

  if (found === null) {
    throw new Error("No SOF0/SOF2 segment found in JPEG data");
  }
  found.segmentCount = segmentCount;
  return found;
}

function jpegEndsWithEoi(data: Buffer): boolean {
  if (data.length < 2) {
    return false;
  }
  return (
    data[data.length - 2] === JPEG_MARKER_PREFIX &&
    data[data.length - 1] === JPEG_EOI_SECOND_BYTE
  );
}

function buildGridCells(width: number, height: number): CellRect[] {
  const cells: CellRect[] = [];
  for (let row = 0; row < GRID_ROWS; row += 1) {
    for (let column = 0; column < GRID_COLUMNS; column += 1) {
      const x0 = Math.floor((column * width) / GRID_COLUMNS);
      const x1 = Math.floor(((column + 1) * width) / GRID_COLUMNS);
      const y0 = Math.floor((row * height) / GRID_ROWS);
      const y1 = Math.floor(((row + 1) * height) / GRID_ROWS);
      cells.push({
        index: row * GRID_COLUMNS + column,
        column,
        row,
        x0,
        y0,
        x1,
        y1,
      });
    }
  }
  return cells;
}

function sampleCellBytes(
  data: Buffer,
  scanStart: number,
  cellIndex: number,
): number[] {
  const scanLength = data.length - scanStart;
  const sliceStart = scanStart + Math.floor((cellIndex * scanLength) / GRID_CELL_COUNT);
  const sliceEnd =
    scanStart + Math.floor(((cellIndex + 1) * scanLength) / GRID_CELL_COUNT);
  const sliceLength = Math.max(0, sliceEnd - sliceStart);
  const stride = Math.max(1, Math.floor(sliceLength / MAX_SAMPLES_PER_CELL));
  const samples: number[] = [];
  for (let pos = sliceStart; pos < sliceEnd; pos += stride) {
    samples.push(data[pos]);
  }
  return samples;
}

function computeCellStats(cellIndex: number, samples: number[]): CellStats {
  const histogram = new Array<number>(256).fill(0);
  let sum = 0;
  for (const value of samples) {
    histogram[value] += 1;
    sum += value;
  }
  const count = samples.length;
  const mean = count === 0 ? 0 : sum / count;
  let squaredDiffSum = 0;
  for (const value of samples) {
    const diff = value - mean;
    squaredDiffSum += diff * diff;
  }
  const variance = count === 0 ? 0 : squaredDiffSum / count;
  let distinctBytes = 0;
  let entropyBits = 0;
  for (const bucket of histogram) {
    if (bucket === 0) {
      continue;
    }
    distinctBytes += 1;
    const probability = bucket / count;
    entropyBits -= probability * Math.log2(probability);
  }
  const varied =
    count > 0 &&
    distinctBytes >= MIN_DISTINCT_BYTES_PER_CELL &&
    variance >= MIN_CELL_VARIANCE;
  return {
    index: cellIndex,
    sampleCount: count,
    distinctBytes,
    mean,
    variance,
    entropyBits,
    varied,
  };
}

function describeCell(cell: CellRect): string {
  const cellWidth = cell.x1 - cell.x0;
  const cellHeight = cell.y1 - cell.y0;
  return `cell ${cell.index} (col ${cell.column}, row ${cell.row}, ${cellWidth}x${cellHeight} at ${cell.x0},${cell.y0})`;
}

function checkVideoHeader(data: Buffer): { ok: boolean; brand: string } {
  if (data.length < 12) {
    return { ok: false, brand: "" };
  }
  const boxType = data.toString("ascii", 4, 8);
  const brand = data.toString("ascii", 8, 12);
  return { ok: boxType === "ftyp", brand };
}

function recordCheck(
  results: CheckResult[],
  name: string,
  passed: boolean,
  detail: string,
): void {
  results.push({ name, passed, detail });
}

function printCheckLine(result: CheckResult): void {
  const status = result.passed ? "PASS" : "FAIL";
  console.log(`[${status}] ${result.name} - ${result.detail}`);
}

function runSelfTest(): number {
  const results: CheckResult[] = [];
  console.log("astral-age-sprint self-test");
  console.log(`sheet: ${sheetPath()}`);
  console.log(`video: ${videoPath()}`);

  let sheetData: Buffer | null = null;
  try {
    sheetData = readAssetOrThrow(sheetPath(), "keyframes sheet");
    recordCheck(results, "sheet exists", true, formatBytes(sheetData.length));
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    recordCheck(results, "sheet exists", false, message);
  }

  if (sheetData !== null) {
    const sizeOk = sheetData.length > 0 && sheetData.length < MAX_SHEET_BYTES;
    recordCheck(
      results,
      "sheet size within limit",
      sizeOk,
      `${formatBytes(sheetData.length)} (limit ${formatBytes(MAX_SHEET_BYTES)})`,
    );

    let info: JpegInfo | null = null;
    try {
      info = parseJpegInfo(sheetData);
      const dimsOk =
        info.width === EXPECTED_WIDTH && info.height === EXPECTED_HEIGHT;
      recordCheck(
        results,
        "jpeg dimensions",
        dimsOk,
        `${info.width}x${info.height}, expected ${EXPECTED_WIDTH}x${EXPECTED_HEIGHT}, SOF marker 0x${info.sofMarker.toString(16)}, ${info.segmentCount} segments`,
      );
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      recordCheck(results, "jpeg dimensions", false, message);
    }

    recordCheck(
      results,
      "jpeg EOI marker",
      jpegEndsWithEoi(sheetData),
      jpegEndsWithEoi(sheetData) ? "ends with FFD9" : "missing FFD9 trailer",
    );

    if (info !== null) {
      const cells = buildGridCells(info.width, info.height);
      const scanStart = info.scanDataOffset > 0 ? info.scanDataOffset : 0;
      let allVaried = cells.length === GRID_CELL_COUNT;
      for (const cell of cells) {
        const samples = sampleCellBytes(sheetData, scanStart, cell.index);
        const stats = computeCellStats(cell.index, samples);
        if (!stats.varied) {
          allVaried = false;
        }
        recordCheck(
          results,
          `grid ${describeCell(cell)}`,
          stats.varied,
          `${stats.sampleCount} samples, ${stats.distinctBytes} distinct bytes, variance ${stats.variance.toFixed(1)}, entropy ${stats.entropyBits.toFixed(2)} bits`,
        );
      }
      recordCheck(
        results,
        "grid 4x2 all cells varied",
        allVaried,
        `${cells.length} cells checked`,
      );
    }

    if (info !== null) {
      recordCheck(
        results,
        "jpeg sample precision",
        info.precision === EXPECTED_JPEG_PRECISION,
        `${info.precision} bits per sample, expected ${EXPECTED_JPEG_PRECISION}`,
      );
    }

    const digest = sha256Hex(sheetData);
    recordCheck(
      results,
      "sheet sha256",
      digest === EXPECTED_SHEET_SHA256,
      digest === EXPECTED_SHEET_SHA256
        ? digest
        : `${digest} (expected ${EXPECTED_SHEET_SHA256})`,
    );
  }

  try {
    const videoData = readAssetOrThrow(videoPath(), "video");
    recordCheck(results, "video exists", true, formatBytes(videoData.length));
    const videoSizeOk = videoData.length > MIN_VIDEO_BYTES;
    recordCheck(
      results,
      "video size above 1 MiB",
      videoSizeOk,
      `${formatBytes(videoData.length)} (minimum ${formatBytes(MIN_VIDEO_BYTES)})`,
    );
    const header = checkVideoHeader(videoData);
    recordCheck(
      results,
      "video ftyp header",
      header.ok,
      header.ok ? `major brand ${header.brand}` : "ftyp box not found at offset 4",
    );
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    recordCheck(results, "video exists", false, message);
  }

  for (const result of results) {
    printCheckLine(result);
  }
  const failed = results.filter((result) => !result.passed);
  const passedCount = results.length - failed.length;
  console.log(`summary: ${passedCount}/${results.length} checks passed`);
  if (failed.length > 0) {
    console.log(`self-test FAILED (${failed.length} failing checks)`);
    return 1;
  }
  console.log("self-test PASSED");
  return 0;
}

function runNormal(): number {
  const source = sheetPath();
  if (!existsSync(source)) {
    throw new Error(`keyframes sheet not found: ${source}`);
  }
  const targetDir = outputDirectory();
  mkdirSync(targetDir, { recursive: true });
  const target = outputEntryPath();
  copyFileSync(source, target);
  chmodSync(target, OUTPUT_FILE_MODE);
  console.log(resolve(target));
  return 0;
}

function printUsage(): void {
  console.log("Usage: node main.ts [--self-test]");
  console.log("  (no args)    copy keyframes.jpg to <MAKEFUN_OUTPUT_DIR>/entry.png");
  console.log("  --self-test  validate sheet and video assets, print report");
}

function main(argv: string[]): number {
  const args = argv.slice(2);
  if (args.length === 0) {
    return runNormal();
  }
  if (args.length === 1 && args[0] === "--self-test") {
    return runSelfTest();
  }
  if (args.length === 1 && (args[0] === "--help" || args[0] === "-h")) {
    printUsage();
    return 0;
  }
  console.error(`error: unrecognized arguments: ${args.join(" ")}`);
  printUsage();
  return 2;
}

try {
  process.exitCode = main(process.argv);
} catch (error) {
  const message = error instanceof Error ? error.message : String(error);
  console.error(`error: ${message}`);
  process.exitCode = 1;
}
