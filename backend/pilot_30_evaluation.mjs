import fs from "node:fs/promises";
import { gptReason } from "./src/services/gpt.js";
import { fuse } from "./src/services/fusion.js";

const input = "../python_service/fever_rank1_evaluation_300.jsonl";
const oldPilot = "./pilot_5_results.jsonl";
const output = "./pilot_30_results.jsonl";

function stableHash(id) {
  return (Number(id) * 2654435761) >>> 0;
}

const rows = (await fs.readFile(input, "utf8"))
  .trim()
  .split(/\r?\n/)
  .map(line => JSON.parse(line));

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

const sourceById = new Map(selected.map(r => [String(r.id), r]));
const selectedIds = new Set(sourceById.keys());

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

let completed = new Map();

async function loadExisting() {
  try {
    const content = await fs.readFile(output, "utf8");

    for (const line of content.split(/\r?\n/)) {
      if (!line.trim()) continue;

      const result = JSON.parse(line);
      const id = String(result.id);

      if (!selectedIds.has(id)) {
        throw new Error(`Unexpected ID in output: ${id}`);
      }

      if (completed.has(id)) {
        throw new Error(`Duplicate ID in output: ${id}`);
      }

      completed.set(id, result);
    }
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
  }
}

await loadExisting();

const oldResults = (await fs.readFile(oldPilot, "utf8"))
  .trim()
  .split(/\r?\n/)
  .filter(Boolean)
  .map(line => JSON.parse(line));

for (const old of oldResults) {
  const id = String(old.id);

  if (!selectedIds.has(id)) {
    throw new Error(`Old pilot ID ${id} is not in the 30-claim sample.`);
  }

  if (!completed.has(id)) {
    const source = sourceById.get(id);

    const reused = {
      ...old,
      gold_evidence_hit_at_5: evidenceHitAt5(source)
    };

    await fs.appendFile(output, JSON.stringify(reused) + "\n");
    completed.set(id, reused);
  }
}

console.log("Total selected claims:", selected.length);
console.log("Existing results reused:", completed.size);
console.log("New GPT calls planned:", selected.length - completed.size);

for (const [label] of targets) {
  const count = selected.filter(r => r.gold_label === label).length;
  console.log(`${label}: ${count}`);
}

for (const row of selected) {
  const id = String(row.id);

  if (completed.has(id)) {
    console.log(`SKIP ID ${id} — already completed`);
    continue;
  }

  console.log(`\nProcessing ${completed.size + 1}/30: ID ${id}`);

  const evidence = row.api_response?.evidence;
  const ml = row.api_response?.ml;

  if (!evidence?.length || !ml?.probabilities) {
    throw new Error(`Missing evidence or ML output for ID ${id}`);
  }

  let gpt;

  try {
    gpt = await gptReason({
      claim: row.claim,
      evidence
    });
  } catch (error) {
    const failure = {
      id: row.id,
      claim: row.claim,
      gold_label: row.gold_label,
      error_code: error.code || "GPT_REQUEST_ERROR",
      error: error.message,
      usage: error.usage || null,
      failed_at: new Date().toISOString()
    };

    await fs.appendFile(
      "./pilot_30_failures.jsonl",
      JSON.stringify(failure) + "\n"
    );

    console.log("FAILED ID:", row.id);
    console.log("Reason:", error.message);
    console.log("Failure saved. Continuing to next claim.");
    continue;
  }

  const fusion = fuse({ ml, gpt });

  const result = {
    id: row.id,
    claim: row.claim,
    gold_label: row.gold_label,
    nli_prediction: ml.predictedLabel,
    gpt_prediction: gpt.verdict,
    gpt_confidence: gpt.confidence,
    fusion_prediction: fusion.verdict,
    fusion_rationale: fusion.rationale,
    gpt_usage: gpt.usage,
    gold_evidence_hit_at_5: evidenceHitAt5(row)
  };

  await fs.appendFile(output, JSON.stringify(result) + "\n");
  completed.set(id, result);

  console.log("NLI:", result.nli_prediction);
  console.log("GPT:", result.gpt_prediction);
  console.log("Fusion:", result.fusion_prediction);
  console.log("Gold evidence Hit@5:", result.gold_evidence_hit_at_5);
  console.log("Cost:", gpt.usage.estimatedCostUsd);
}

console.log("\n30-claim experiment completed.");
console.log("Saved:", output);
console.log("Completed results:", completed.size);
