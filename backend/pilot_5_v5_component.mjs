import fs from "node:fs/promises";
import { gptReasonV5 } from "./src/services/gpt_v5.js";
import { fuseV5 } from "./src/services/fusion_v5.js";

const pilotPath = "./pilot_30_v3_results.jsonl";
const sourcePath = "../python_service/fever_rank1_evaluation_300.jsonl";
const outputPath = "./pilot_5_v5_component_results.jsonl";

const readJsonl = async path =>
  (await fs.readFile(path, "utf8"))
    .split(/\r?\n/)
    .filter(Boolean)
    .map(line => JSON.parse(line.replace(/^\uFEFF/, "")));

if (await fs.access(outputPath).then(() => true).catch(() => false)) {
  throw new Error(`Output already exists: ${outputPath}. Refusing to overwrite.`);
}

const [pilotRows, sourceRows] = await Promise.all([
  readJsonl(pilotPath),
  readJsonl(sourcePath)
]);

const sourceById = new Map(
  sourceRows.map(row => [String(row.id), row])
);

const selected = pilotRows.slice(0, 5);

if (selected.length !== 5) {
  throw new Error(`Expected 5 pilot claims, found ${selected.length}`);
}

const seen = new Set();

for (const row of selected) {
  const id = String(row.id);

  if (seen.has(id)) throw new Error(`Duplicate ID: ${id}`);
  seen.add(id);

  const source = sourceById.get(id);

  if (!source) throw new Error(`Source not found for ID ${id}`);
  if (source.gold_label !== row.gold_label) {
    throw new Error(`Gold label mismatch for ID ${id}`);
  }
  if (!source.api_response?.evidence?.length) {
    throw new Error(`Evidence missing for ID ${id}`);
  }
}

await fs.writeFile(outputPath, "", { flag: "wx" });

console.log("V5 COMPONENT PILOT STARTED");
console.log("Claims:", selected.length);
console.log("Mode: Sequential, one GPT request per claim");
console.log("Output:", outputPath);

let success = 0;
let failed = 0;

for (let i = 0; i < selected.length; i++) {
  const saved = selected[i];
  const source = sourceById.get(String(saved.id));

  console.log(`\n[${i + 1}/5] Claim ID: ${saved.id}`);
  console.log("Claim:", source.claim);

  try {
    const gpt = await gptReasonV5({
      claim: source.claim,
      evidence: source.api_response.evidence
    });

    const fusion = fuseV5({
      ml: source.api_response.ml,
      gpt,
      evidence: source.api_response.evidence,
      claimComponents: gpt.components
    });

    const result = {
      id: source.id,
      claim: source.claim,
      gold_label: source.gold_label,
      ml_prediction: source.api_response.ml.predictedLabel,
      old_gpt_prediction: saved.gpt_prediction,
      gpt_v5_prediction: gpt.verdict,
      gpt_v5_confidence: gpt.confidence,
      components: gpt.components,
      component_assessments: gpt.component_assessments,
      fusion_prediction: fusion.verdict,
      fusion_details: fusion,
      usage: gpt.usage,
      status: "SUCCESS"
    };

    await fs.appendFile(outputPath, JSON.stringify(result) + "\n");

    success++;
    console.log("GPT V5:", gpt.verdict);
    console.log("Components:", gpt.components.length);
    console.log("Fusion:", fusion.verdict);
    console.log("Cost:", gpt.usage.estimatedCostUsd);
    console.log("Status: SUCCESS");

  } catch (error) {
    const result = {
      id: source.id,
      claim: source.claim,
      gold_label: source.gold_label,
      status: "FAILED",
      error: error.message,
      usage: error.usage || null
    };

    await fs.appendFile(outputPath, JSON.stringify(result) + "\n");

    failed++;
    console.error("Status: FAILED");
    console.error("Reason:", error.message);
  }
}

console.log("\n===== PILOT SUMMARY =====");
console.log("Total:", selected.length);
console.log("Successful:", success);
console.log("Failed:", failed);
console.log("Output:", outputPath);
console.log("New GPT calls attempted:", selected.length);
