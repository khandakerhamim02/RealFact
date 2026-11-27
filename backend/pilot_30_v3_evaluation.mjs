import fs from "node:fs/promises";
import { gptReason } from "./src/services/gpt.js";
import { fuseV3 } from "./src/services/fusion_v3.js";

const inputPath = "../python_service/fever_rank1_evaluation_300.jsonl";
const outputPath = "./pilot_30_v3_results.jsonl";
const failurePath = "./pilot_30_v3_failures.jsonl";

function stableHash(id) {
  return (Number(id) * 2654435761) >>> 0;
}

const rows = (await fs.readFile(inputPath, "utf8"))
  .split(/\r?\n/).filter(Boolean)
  .map(line => JSON.parse(line.replace(/^\uFEFF/, "")));

const targets = [
  ["SUPPORTS", 10],
  ["REFUTES", 10],
  ["NOT ENOUGH INFO", 10]
];

const selected = [];

for (const [label, count] of targets) {
  const candidates = rows
    .filter(r => r.gold_label === label)
    .sort((a, b) => stableHash(a.id) - stableHash(b.id));

  if (candidates.length < count) {
    throw new Error(`Not enough claims for ${label}`);
  }

  selected.push(...candidates.slice(0, count));
}

const selectedIds = new Set(selected.map(r => String(r.id)));

for (const row of selected) {
  if (!row.api_response?.evidence?.length) {
    throw new Error(`Missing evidence for ID ${row.id}`);
  }
  if (!row.api_response?.ml?.probabilities) {
    throw new Error(`Missing ML probabilities for ID ${row.id}`);
  }
}

const completed = new Set();

try {
  const old = (await fs.readFile(outputPath, "utf8"))
    .split(/\r?\n/).filter(Boolean);

  for (const line of old) {
    const result = JSON.parse(line);
    const id = String(result.id);

    if (!selectedIds.has(id)) throw new Error(`Unexpected ID: ${id}`);
    if (completed.has(id)) throw new Error(`Duplicate ID: ${id}`);

    completed.add(id);
  }
} catch (error) {
  if (error.code !== "ENOENT") throw error;
}

const usage = JSON.parse(await fs.readFile("./usage.json", "utf8"));

console.log("\n===== PILOT 30 V3 PREFLIGHT =====");
console.log("Selected claims:", selected.length);
console.log("Existing completed:", completed.size);
console.log("New GPT calls planned:", selected.length - completed.size);
console.log("Current estimated usage: $" + usage.totalCostUsd);

for (const [label] of targets) {
  console.log(`${label}: ${selected.filter(r => r.gold_label === label).length}`);
}

console.log("Output:", outputPath);
console.log("Failures:", failurePath);
console.log("No API calls have been made.");

const answer = await new Promise(resolve => {
  process.stdin.setEncoding("utf8");
  process.stdout.write("\nProceed? Type YES: ");
  process.stdin.once("data", data => resolve(data.trim()));
});

if (answer !== "YES") {
  console.log("Cancelled. No API calls made.");
  process.exit(0);
}

for (const row of selected) {
  const id = String(row.id);

  if (completed.has(id)) {
    console.log("SKIP:", id);
    continue;
  }

  const evidence = row.api_response.evidence;
  const ml = row.api_response.ml;

  console.log(`\nProcessing ID ${id}`);

  try {
    const gpt = await gptReason({ claim: row.claim, evidence });
    const fusion = fuseV3({ ml, gpt, evidence });

    const result = {
      id: row.id,
      claim: row.claim,
      gold_label: row.gold_label,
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
    console.log("Assessments saved:", gpt.evidence_assessments.length);
  } catch (error) {
    await fs.appendFile(failurePath, JSON.stringify({
      id: row.id,
      claim: row.claim,
      gold_label: row.gold_label,
      error_code: error.code || "REQUEST_ERROR",
      error: error.message,
      usage: error.usage || null,
      failed_at: new Date().toISOString()
    }) + "\n");

    console.log("FAILED:", id, error.message);
  }
}

console.log("\n===== PILOT 30 V3 FINISHED =====");
console.log("Successful:", completed.size);
console.log("Failed:", selected.length - completed.size);
console.log("Results:", outputPath);
