import fs from "node:fs/promises";
import { fuseV5 } from "./src/services/fusion_v5.js";

const sourcePath = "../python_service/fever_rank1_evaluation_300.jsonl";
const gptPath = "./pilot_30_v3_results.jsonl";
const outputPath = "./pilot_30_v5_replay_results.jsonl";

const readJsonl = async (path) =>
  (await fs.readFile(path, "utf8"))
    .split(/\r?\n/)
    .filter(Boolean)
    .map(line => JSON.parse(line.replace(/^\uFEFF/, "")));

const sourceRows = await readJsonl(sourcePath);
const gptRows = await readJsonl(gptPath);

const sourceById = new Map(
  sourceRows.map(row => [String(row.id), row])
);

const seen = new Set();
const replay = [];

for (const saved of gptRows) {
  const id = String(saved.id);

  if (!id || id === "undefined") {
    throw new Error("GPT result is missing an ID.");
  }

  if (seen.has(id)) {
    throw new Error(`Duplicate GPT result ID: ${id}`);
  }

  seen.add(id);

  const source = sourceById.get(id);

  if (!source) {
    throw new Error(`Source ML record not found for ID ${id}`);
  }

  if (!Array.isArray(saved.evidence_assessments)) {
    throw new Error(`Missing evidence assessments for ID ${id}`);
  }

  const evidence = source.api_response?.evidence;
  const ml = source.api_response?.ml;

  if (!Array.isArray(evidence) || !ml?.predictedLabel) {
    throw new Error(`Missing ML/evidence data for ID ${id}`);
  }

  if (saved.gold_label !== source.gold_label) {
    throw new Error(`Gold label mismatch for ID ${id}`);
  }

  const fusion = fuseV5({
    ml,
    gpt: {
      verdict: saved.gpt_prediction,
      confidence: saved.gpt_confidence,
      evidence_assessments: saved.evidence_assessments
    },
    evidence,
    claimComponents: []
  });

  replay.push({
    id: source.id,
    claim: source.claim,
    gold_label: saved.gold_label,
    ml_prediction: saved.ml_prediction,
    gpt_prediction: saved.gpt_prediction,
    old_v3_prediction: saved.v3_prediction,
    replay_v5_prediction: fusion.verdict,
    fusion_details: fusion
  });
}

if (replay.length !== 30) {
  throw new Error(`Expected 30 results, got ${replay.length}`);
}

await fs.writeFile(
  outputPath,
  replay.map(row => JSON.stringify(row)).join("\n") + "\n",
  { flag: "wx" }
);

console.log("V5 Offline replay completed.");
console.log("Claims:", replay.length);
console.log("Unique IDs:", seen.size);
console.log("New GPT API calls: 0");
console.log("Mode: Whole-claim evidence fallback");
console.log("Output:", outputPath);
