import fs from "node:fs";
import { gptReasonV5 } from "./src/services/gpt_v5.js";

const sourcePath = "../python_service/fever_rank1_evaluation_300.jsonl";
const rows = fs.readFileSync(sourcePath, "utf8")
  .trim()
  .split(/\r?\n/)
  .map(JSON.parse);

const source = rows.find(row => String(row.id) === "1076");

if (!source) throw new Error("Claim ID 1076 not found.");
if (!source.api_response?.evidence?.length) {
  throw new Error("Evidence missing for claim 1076.");
}

console.log("Starting ONE GPT V5 live request...");
console.log("Claim ID:", source.id);
console.log("Claim:", source.claim);
console.log("Evidence items:", source.api_response.evidence.length);

try {
  const result = await gptReasonV5({
    claim: source.claim,
    evidence: source.api_response.evidence
  });

  console.log("\n===== GPT V5 LIVE RESULT =====");
  console.log("Verdict:", result.verdict);
  console.log("Confidence:", result.confidence);
  console.log("Components:", result.components.length);
  console.log("Assessments:", result.component_assessments.length);
  console.log("Component details:");
  console.log(JSON.stringify(result.components, null, 2));
  console.log("Evidence assessments:");
  console.log(JSON.stringify(result.component_assessments, null, 2));
  console.log("Usage:", JSON.stringify(result.usage, null, 2));
  console.log("\nLIVE TEST PASSED");
} catch (error) {
  console.error("\nLIVE TEST FAILED:", error.message);
  if (error.usage) {
    console.log("Usage:", JSON.stringify(error.usage, null, 2));
  }
  process.exitCode = 1;
}
