import assert from "node:assert/strict";
import { gptReasonV5 } from "./src/services/gpt_v5.js";

assert.equal(typeof gptReasonV5, "function");

console.log("PASS: GPT V5 service import successful.");
console.log("PASS: Exported function is available.");
console.log("No API request was made.");
