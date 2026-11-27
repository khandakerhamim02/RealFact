import fs from "node:fs/promises";
import { gptReason } from "./src/services/gpt.js";
import { fuseV2 } from "./src/services/fusion_v2.js";

const samplePath = "./pilot_10_claims.jsonl";
const mlPath = "../python_service/fever_rank1_evaluation_300.jsonl";
const outputPath = "./pilot_10_results.jsonl";
const failurePath = "./pilot_10_failures.jsonl";

const samples = (await fs.readFile(samplePath, "utf8"))
  .split(/\r?\n/).filter(Boolean).map(line => JSON.parse(line.replace(/^\uFEFF/, "")));

const mlRows = (await fs.readFile(mlPath, "utf8"))
  .split(/\r?\n/).filter(Boolean).map(line => JSON.parse(line.replace(/^\uFEFF/, "")));

if (samples.length !== 10) throw new Error("Expected exactly 10 claims.");

const mlById = new Map(mlRows.map(r => [String(r.id), r]));
const selectedIds = new Set(samples.map(r => String(r.id)));

const completed = new Map();

try {
  const old = (await fs.readFile(outputPath, "utf8"))
    .split(/\r?\n/).filter(Boolean).map(line => JSON.parse(line.replace(/^\uFEFF/, "")));

  for (const r of old) {
    if (!selectedIds.has(String(r.id))) throw new Error(`Unexpected ID: ${r.id}`);
    if (completed.has(String(r.id))) throw new Error(`Duplicate ID: ${r.id}`);
    completed.set(String(r.id), r);
  }
} catch (e) {
  if (e.code !== "ENOENT") throw e;
}

for (const s of samples) {
  const source = mlById.get(String(s.id));

  if (!source) throw new Error(`Missing ML result for ${s.id}`);
  if (source.gold_label !== s.label) throw new Error(`Gold label mismatch for ${s.id}`);
  if (!source.api_response?.evidence?.length) throw new Error(`Missing evidence for ${s.id}`);
  if (!source.api_response?.ml?.probabilities) throw new Error(`Missing ML probabilities for ${s.id}`);
}

const usage = JSON.parse(await fs.readFile("./usage.json", "utf8"));

console.log("\n===== PILOT 10 PRE-FLIGHT =====");
console.log("Claims:", samples.length);
console.log("Already completed:", completed.size);
console.log("New GPT calls planned:", samples.length - completed.size);
console.log("Local estimated usage so far: $" + usage.totalCostUsd);
console.log("Gold labels will NOT be sent to GPT.");

const answer = await new Promise(resolve => {
  process.stdout.write("\nProceed with the planned API calls? Type YES: ");
  process.stdin.setEncoding("utf8");
  process.stdin.once("data", data => resolve(data.trim()));
});

if (answer !== "YES") {
  console.log("Cancelled. No API calls made.");
  process.exit(0);
}

function evidenceHitAt5(source) {
  const groups = source.gold_evidence || [];
  if (!groups.length) return null;

  const retrieved = new Set(
    (source.api_response.evidence || []).map(e =>
      `${e.page_id}|${String(e.sentence_id)}`
    )
  );

  return groups.some(group =>
    group.every(item =>
      retrieved.has(`${item[2]}|${String(item[3])}`)
    )
  );
}

for (const s of samples) {
  const id = String(s.id);

  if (completed.has(id)) {
    console.log(`SKIP ${id} — already completed`);
    continue;
  }

  const source = mlById.get(id);
  const evidence = source.api_response.evidence;
  const ml = source.api_response.ml;

  console.log(`\nProcessing ${completed.size + 1}/10 — ID ${id}`);

  try {
    const gpt = await gptReason({ claim: s.claim, evidence });
    const fusion = fuseV2({ ml, gpt, evidence });

    const result = {
      id: s.id,
      claim: s.claim,
      gold_label: s.label,
      nli_prediction: ml.predictedLabel,
      gpt_prediction: gpt.verdict,
      gpt_confidence: gpt.confidence,
      fusion_prediction: fusion.verdict,
      fusion_details: fusion,
      gpt_usage: gpt.usage,
      gold_evidence_hit_at_5: evidenceHitAt5(source)
    };

    await fs.appendFile(outputPath, JSON.stringify(result) + "\n");
    completed.set(id, result);

    console.log("ML:", result.nli_prediction);
    console.log("GPT:", result.gpt_prediction);
    console.log("Fusion V2:", result.fusion_prediction);
    console.log("Estimated call cost:", gpt.usage?.estimatedCostUsd ?? "Unavailable");
  } catch (error) {
    const failure = {
      id: s.id,
      claim: s.claim,
      error_code: error.code || "REQUEST_ERROR",
      error: error.message,
      failed_at: new Date().toISOString()
    };

    await fs.appendFile(failurePath, JSON.stringify(failure) + "\n");
    console.log("FAILED:", id, error.message);
  }
}

console.log("\n===== PILOT 10 FINISHED =====");
console.log("Successful:", completed.size);
console.log("Results:", outputPath);

