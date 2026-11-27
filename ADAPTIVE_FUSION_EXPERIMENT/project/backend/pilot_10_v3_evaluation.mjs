import fs from "node:fs/promises";
import { gptReason } from "./src/services/gpt.js";
import { fuseV3 } from "./src/services/fusion_v3.js";

const samplePath = "./pilot_10_claims.jsonl";
const mlPath = "../python_service/fever_rank1_evaluation_300.jsonl";
const outputPath = "./pilot_10_v3_results.jsonl";
const failurePath = "./pilot_10_v3_failures.jsonl";

const samples = (await fs.readFile(samplePath, "utf8"))
  .split(/\r?\n/).filter(Boolean)
  .map(line => JSON.parse(line.replace(/^\uFEFF/, "")));

const mlRows = (await fs.readFile(mlPath, "utf8"))
  .split(/\r?\n/).filter(Boolean)
  .map(line => JSON.parse(line.replace(/^\uFEFF/, "")));

if (samples.length !== 10) throw new Error("Expected exactly 10 claims.");

const mlById = new Map(mlRows.map(r => [String(r.id), r]));
const completed = new Set();

for (const s of samples) {
  const source = mlById.get(String(s.id));
  if (!source) throw new Error(`Missing ML result: ${s.id}`);
  if (source.gold_label !== s.label) throw new Error(`Gold mismatch: ${s.id}`);
  if (!source.api_response?.evidence?.length) throw new Error(`Missing evidence: ${s.id}`);
}

try {
  const old = (await fs.readFile(outputPath, "utf8"))
    .split(/\r?\n/).filter(Boolean);

  for (const line of old) {
    const r = JSON.parse(line);
    if (completed.has(String(r.id))) throw new Error(`Duplicate ID: ${r.id}`);
    completed.add(String(r.id));
  }
} catch (e) {
  if (e.code !== "ENOENT") throw e;
}

const usage = JSON.parse(await fs.readFile("./usage.json", "utf8"));

console.log("\n===== V3 PILOT PREFLIGHT =====");
console.log("Claims:", samples.length);
console.log("Already completed:", completed.size);
console.log("New GPT calls:", samples.length - completed.size);
console.log("Current estimated usage: $" + usage.totalCostUsd);

const answer = await new Promise(resolve => {
  process.stdin.setEncoding("utf8");
  process.stdout.write("\nProceed? Type YES: ");
  process.stdin.once("data", data => resolve(data.trim()));
});

if (answer !== "YES") {
  console.log("Cancelled. No API calls made.");
  process.exit(0);
}

for (const s of samples) {
  const id = String(s.id);
  if (completed.has(id)) {
    console.log("SKIP:", id);
    continue;
  }

  const source = mlById.get(id);
  const evidence = source.api_response.evidence;
  const ml = source.api_response.ml;

  console.log(`\nProcessing ${id}`);

  try {
    const gpt = await gptReason({ claim: s.claim, evidence });
    const fusion = fuseV3({ ml, gpt, evidence });

    const result = {
      id: s.id,
      claim: s.claim,
      gold_label: s.label,
      ml_prediction: ml.predictedLabel,
      gpt_prediction: gpt.verdict,
      gpt_confidence: gpt.confidence,
      evidence_assessments: gpt.evidence_assessments,
      v3_prediction: fusion.verdict,
      fusion_details: fusion,
      gpt_usage: gpt.usage
    };

    await fs.appendFile(outputPath, JSON.stringify(result) + "\n");
    completed.add(id);

    console.log("ML:", result.ml_prediction);
    console.log("GPT:", result.gpt_prediction);
    console.log("V3:", result.v3_prediction);
    console.log("Assessments saved:", gpt.evidence_assessments?.length ?? 0);
  } catch (error) {
    await fs.appendFile(failurePath, JSON.stringify({
      id: s.id,
      claim: s.claim,
      error: error.message,
      code: error.code || "REQUEST_ERROR"
    }) + "\n");

    console.log("FAILED:", id, error.message);
  }
}

console.log("\n===== V3 PILOT FINISHED =====");
console.log("Successful:", completed.size);
console.log("Results:", outputPath);