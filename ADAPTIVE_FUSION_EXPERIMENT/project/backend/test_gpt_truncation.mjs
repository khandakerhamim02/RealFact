import { config } from "./src/config.js";
import { gptReason } from "./src/services/gpt.js";

config.apiKey = "test-key";

globalThis.fetch = async () => new Response(
  JSON.stringify({
    choices: [{
      finish_reason: "length",
      message: { content: '{"verdict":"SUPPORTS"' }
    }],
    usage: { prompt_tokens: 20, completion_tokens: 600 }
  }),
  {
    status: 200,
    headers: { "Content-Type": "application/json" }
  }
);

try {
  await gptReason({
    claim: "The Eiffel Tower is located in Paris.",
    evidence: []
  });

  console.log("FAIL: Expected truncation error");
} catch (e) {
  console.log({
    test: "GPT output truncation",
    code: e.code,
    result: e.code === "GPT_OUTPUT_TRUNCATED" ? "PASS" : "CHECK",
    message: e.message
  });
}
