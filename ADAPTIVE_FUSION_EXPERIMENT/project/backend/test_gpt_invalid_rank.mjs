import { config } from "./src/config.js";
import { gptReason } from "./src/services/gpt.js";

config.apiKey = "test-key";

globalThis.fetch = async () => new Response(
  JSON.stringify({
    choices: [{
      finish_reason: "stop",
      message: {
        content: JSON.stringify({
          verdict: "SUPPORTS",
          confidence: 0.9,
          explanation: "The claim is supported.",
          evidence_assessments: [{ rank: 99, stance: "SUPPORTS" }]
        })
      }
    }],
    usage: { prompt_tokens: 30, completion_tokens: 40 }
  }),
  {
    status: 200,
    headers: { "Content-Type": "application/json" }
  }
);

try {
  await gptReason({
    claim: "The Eiffel Tower is located in Paris.",
    evidence: [{
      rank: 1,
      page_title: "Eiffel Tower",
      sentence: "The Eiffel Tower is located in Paris."
    }]
  });

  console.log("FAIL: Missing evidence assessment was accepted");
} catch (e) {
  console.log({
    test: "Missing evidence assessment",
    code: e.code,
    status: e.status,
    result: "ERROR_CAUGHT",
    message: e.message
  });
}




