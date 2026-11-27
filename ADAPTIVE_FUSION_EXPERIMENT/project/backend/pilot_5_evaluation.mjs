import fs from "node:fs/promises";
import { gptReason } from "./src/services/gpt.js";
import { fuse } from "./src/services/fusion.js";

const input = "../python_service/fever_rank1_evaluation_300.jsonl";
const output = "./pilot_5_results.jsonl";

const rows = (await fs.readFile(input, "utf8"))
  .trim()
  .split(/\r?\n/)
  .map(line => JSON.parse(line));

const targets = [
  ["SUPPORTS", 2],
  ["REFUTES", 2],
  ["NOT ENOUGH INFO", 1]
];

function stableHash(id) {
  return (Number(id) * 2654435761) >>> 0;
}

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

const file = await fs.open(output, "wx");

try {
  console.log("Pilot claims:", selected.length);
  console.log("GPT calls planned:", selected.length);

  for (let i = 0; i < selected.length; i++) {
    const row = selected[i];

    console.log(`\nProcessing ${i + 1}/${selected.length}: ID ${row.id}`);

    const evidence = row.api_response.evidence;
    const ml = row.api_response.ml;

    if (!evidence?.length || !ml?.probabilities) {
      throw new Error(`Missing evidence or ML output for ID ${row.id}`);
    }

    const gpt = await gptReason({
      claim: row.claim,
      evidence
    });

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
      gpt_usage: gpt.usage
    };

    await file.appendFile(JSON.stringify(result) + "\n");

    console.log("NLI:", result.nli_prediction);
    console.log("GPT:", result.gpt_prediction);
    console.log("Fusion:", result.fusion_prediction);
    console.log("Cost:", gpt.usage.estimatedCostUsd);
  }

  console.log("\nPilot completed.");
  console.log("Results saved:", output);
} finally {
  await file.close();
}
