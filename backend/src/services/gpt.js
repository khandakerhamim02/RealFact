import { config } from "../config.js";
import { checkBudget, addUsage } from "./usage.js";

function formatNliSignal(item) {
  const probs = item?.nli_probabilities;
  if (!probs || typeof probs !== "object") {
    return "NLI auxiliary signal: unavailable";
  }
  const sup = Number(probs.SUPPORTS ?? 0).toFixed(3);
  const ref = Number(probs.REFUTES ?? 0).toFixed(3);
  const nei = Number(probs["NOT ENOUGH INFO"] ?? 0).toFixed(3);
  const pred = item.nli_predicted_label || "UNKNOWN";
  return `NLI auxiliary signal: label=${pred} (SUPPORTS=${sup}, REFUTES=${ref}, NOT ENOUGH INFO=${nei})`;
}

export async function gptReason({ claim, evidence }) {
  if (!config.apiKey) {
    const e = new Error("Set OPENROUTER_API_KEY in backend/.env");
    e.status = 503;
    throw e;
  }

  await checkBudget();

  const evidenceText = evidence
    .map(x => {
      const sourceTag = x.source_type === "live_web_serper"
        ? "LIVE_WEB_SNIPPET"
        : "WIKIPEDIA_BM25";
      const urlLine = x.url ? ` | URL: ${x.url}` : "";
      const timeLine = x.retrieved_at ? ` | Retrieved: ${x.retrieved_at}` : "";
      const snippetNote = x.is_snippet_only
        ? " "
        : "";
      return `[${x.rank}] (${sourceTag}${snippetNote}) ${x.page_title}${urlLine}${timeLine}
${formatNliSignal(x)}
${x.evidence}`;
    })
    .join("\n\n");

    const system = `You are a simple fact-checker. Check the claim against the search results.
- If the web or news results match the main claim (even from short headlines/snippets) and do not contradict it, return SUPPORTS.
- If the results contradict the claim, return REFUTES.
- Only return NOT ENOUGH INFO if no relevant match is found.
Keep the explanation short, simple, and direct (1-2 sentences).
Return ONLY valid JSON:
{"verdict":"SUPPORTS|REFUTES|NOT ENOUGH INFO","confidence":0.9,"explanation":"short simple answer","evidence_assessments":[{"rank":1,"stance":"SUPPORTS|REFUTES|IRRELEVANT|UNCLEAR","reason":"short reason"}]}
Assess every evidence item once using its exact rank number.`;

  const response = await fetch(
    "https://openrouter.ai/api/v1/chat/completions",
    {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${config.apiKey}`,
        "Content-Type": "application/json",
        "HTTP-Referer": config.siteUrl,
        "X-Title": config.appName
      },
      body: JSON.stringify({
        model: config.model,
        temperature: 0,
        max_tokens: config.maxOutput,
        reasoning: { effort: "low" },
        response_format: { type: "json_object" },
        messages: [
          { role: "system", content: system },
          {
            role: "user",
            content: `CLAIM:\n${claim}\n\nEVIDENCE:\n${evidenceText}`
          }
        ]
      }),
      signal: AbortSignal.timeout(90000)
    }
  );

  const body = await response.json().catch(() => ({}));

  if (!response.ok) {
    const e = new Error(
      `OpenRouter ${response.status}: ${body?.error?.message || "request failed"}`
    );
    e.status = response.status === 401 ? 502 : response.status;
    throw e;
  }

  const usage = body.usage || {};
  const cost = (
    (usage.prompt_tokens || 0) * config.inputRate +
    (usage.completion_tokens || 0) * config.outputRate
  ) / 1_000_000;

  // Record usage before parsing so invalid JSON is not silently excluded.
  const totals = await addUsage(usage, cost);

  const choice = body.choices?.[0];
  const raw = choice?.message?.content;
  const finishReason = choice?.finish_reason ?? "unknown";

  if (finishReason === "length") {
    const e = new Error(
      `GPT output was truncated because the token limit was reached. finish_reason=${finishReason}, completion_tokens=${usage.completion_tokens || 0}`
    );
    e.code = "GPT_OUTPUT_TRUNCATED";
    e.usage = {
      promptTokens: usage.prompt_tokens || 0,
      completionTokens: usage.completion_tokens || 0,
      estimatedCostUsd: cost,
      cumulativeEstimatedCostUsd: totals.totalCostUsd
    };
    throw e;
  }

  let parsed;
  try {
    let cleaned = String(raw ?? "").trim()
      .replace(/^```(?:json)?\s*/i, "")
      .replace(/\s*```$/, "");

    try {
      parsed = JSON.parse(cleaned);
    } catch {
      const start = cleaned.indexOf("{");
      const end = cleaned.lastIndexOf("}");

      if (start < 0 || end <= start) throw new Error("No JSON object found.");

      parsed = JSON.parse(cleaned.slice(start, end + 1));
    }
  } catch {
    const e = new Error(
      `GPT response was not valid JSON. Raw response preview: ${String(raw ?? "EMPTY").slice(0, 500)}`
    );
    e.code = "INVALID_GPT_JSON";
    e.usage = {
      promptTokens: usage.prompt_tokens || 0,
      completionTokens: usage.completion_tokens || 0,
      estimatedCostUsd: cost,
      cumulativeEstimatedCostUsd: totals.totalCostUsd
    };
    throw e;
  }

  const allowed = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"];

  if (
    !allowed.includes(parsed.verdict) ||
    !Number.isFinite(Number(parsed.confidence)) ||
    Number(parsed.confidence) < 0 ||
    Number(parsed.confidence) > 1
  ) {
    const e = new Error("GPT returned invalid verdict or confidence.");
    e.code = "INVALID_GPT_OUTPUT";
    e.usage = {
      promptTokens: usage.prompt_tokens || 0,
      completionTokens: usage.completion_tokens || 0,
      estimatedCostUsd: cost,
      cumulativeEstimatedCostUsd: totals.totalCostUsd
    };
    throw e;
  }

  const expectedRanks = evidence.map(item => Number(item.rank));
  const assessments = parsed.evidence_assessments;

  const validStances = ["SUPPORTS", "REFUTES", "IRRELEVANT", "UNCLEAR"];

  if (!Array.isArray(assessments) || assessments.length !== expectedRanks.length) {
    const e = new Error("GPT evidence assessments are missing or incomplete.");
    e.code = "INVALID_GPT_ASSESSMENTS";
    e.usage = {
      promptTokens: usage.prompt_tokens || 0,
      completionTokens: usage.completion_tokens || 0,
      estimatedCostUsd: cost,
      cumulativeEstimatedCostUsd: totals.totalCostUsd
    };
    throw e;
  }

  const receivedRanks = assessments.map(item => Number(item.rank));

  if (
    receivedRanks.some(rank => !Number.isInteger(rank) || !expectedRanks.includes(rank)) ||
    new Set(receivedRanks).size !== expectedRanks.length ||
    expectedRanks.some(rank => !receivedRanks.includes(rank)) ||
    assessments.some(item => !validStances.includes(String(item.stance).toUpperCase()))
  ) {
    const e = new Error("GPT returned invalid, duplicate, or mismatched evidence assessments.");
    e.code = "INVALID_GPT_ASSESSMENTS";
    e.usage = {
      promptTokens: usage.prompt_tokens || 0,
      completionTokens: usage.completion_tokens || 0,
      estimatedCostUsd: cost,
      cumulativeEstimatedCostUsd: totals.totalCostUsd
    };
    throw e;
  }

  return {
    ...parsed,
    confidence: Number(parsed.confidence),
    model: config.model,
    usage: {
      promptTokens: usage.prompt_tokens || 0,
      completionTokens: usage.completion_tokens || 0,
      estimatedCostUsd: cost,
      cumulativeEstimatedCostUsd: totals.totalCostUsd
    }
  };
}

