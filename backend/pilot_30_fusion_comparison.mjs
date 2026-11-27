import fs from "node:fs/promises";
import { fuseV3 } from "./src/services/fusion_v3.js";
import { fuseV4 } from "./src/services/fusion_v4.js";
import { fuseV5 } from "./src/services/fusion_v5.js";

const sourcePath = "../python_service/fever_rank1_evaluation_300.jsonl";
const gptPath = "./pilot_30_v3_results.jsonl";
const outputPath = "./pilot_30_fusion_comparison_results.jsonl";

const readJsonl = async (path) =>
  (await fs.readFile(path, "utf8"))
    .split(/\r?\n/)
    .filter(Boolean)
    .map(line => JSON.parse(line.replace(/^\uFEFF/, "")));

const sourceRows = await readJsonl(sourcePath);
const gptRows = await readJsonl(gptPath);

const sourceById = new Map(sourceRows.map(row => [String(row.id), row]));
const seen = new Set();
const comparison = [];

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

  const gptPayload = {
    verdict: saved.gpt_prediction,
    confidence: saved.gpt_confidence,
    evidence_assessments: saved.evidence_assessments
  };

  const v3 = fuseV3({ ml, gpt: gptPayload, evidence });
  const v4 = fuseV4({ ml, gpt: gptPayload, evidence });
  const v5 = fuseV5({ ml, gpt: gptPayload, evidence });

  comparison.push({
    id: source.id,
    claim: source.claim,
    gold_label: saved.gold_label,
    ml_prediction: saved.ml_prediction,
    gpt_prediction: saved.gpt_prediction,
    v3_prediction: v3.verdict,
    v4_prediction: v4.verdict,
    v5_prediction: v5.verdict,
    v3_reason: v3.reason,
    v4_reason: v4.reason,
    v5_reason: v5.reason,
    v5_diagnostics: v5.diagnostics
  });
}

if (comparison.length !== 30) {
  throw new Error(`Expected 30 results, got ${comparison.length}`);
}

await fs.writeFile(
  outputPath,
  comparison.map(row => JSON.stringify(row)).join("\n") + "\n",
  "utf8"
);

console.log("Offline fusion comparison completed.");
console.log("Claims:", comparison.length);
console.log("Unique IDs:", seen.size);
console.log("New GPT API calls: 0");
console.log("Output:", outputPath);
