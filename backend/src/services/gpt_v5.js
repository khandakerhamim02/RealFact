import { config } from "../config.js";
import { checkBudget, addUsage } from "./usage.js";
import { GPT_V5_SYSTEM_PROMPT } from "./gpt_v5_prompt.js";

export async function gptReasonV5({ claim, evidence }) {
  if (!config.apiKey) {
    const e = new Error("Set OPENROUTER_API_KEY in backend/.env");
    e.status = 503;
    throw e;
  }

  if (!claim || !Array.isArray(evidence) || evidence.length === 0) {
    throw new Error("Claim and non-empty evidence are required.");
  }

  await checkBudget();

  const evidenceText = evidence
    .map(x => `[${x.rank}] ${x.page_title}\n${x.evidence}`)
    .join("\n\n");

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
          { role: "system", content: GPT_V5_SYSTEM_PROMPT },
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

  const totals = await addUsage(usage, cost);

  const choice = body.choices?.[0];
  const raw = choice?.message?.content;
  const finishReason = choice?.finish_reason ?? "unknown";

  const usageInfo = {
    promptTokens: usage.prompt_tokens || 0,
    completionTokens: usage.completion_tokens || 0,
    estimatedCostUsd: cost,
    cumulativeEstimatedCostUsd: totals.totalCostUsd
  };

  if (finishReason === "length") {
    const e = new Error("GPT V5 output was truncated.");
    e.code = "GPT_OUTPUT_TRUNCATED";
    e.usage = usageInfo;
    throw e;
  }

  let parsed;

  try {
    const cleaned = String(raw ?? "")
      .trim()
      .replace(/^```(?:json)?\s*/i, "")
      .replace(/\s*```$/, "");

    try {
      parsed = JSON.parse(cleaned);
    } catch {
      const start = cleaned.indexOf("{");
      const end = cleaned.lastIndexOf("}");

      if (start < 0 || end <= start) {
        throw new Error("No JSON object found.");
      }

      parsed = JSON.parse(cleaned.slice(start, end + 1));
    }
  } catch {
    const e = new Error("GPT V5 response was not valid JSON.");
    e.code = "INVALID_GPT_JSON";
    e.usage = usageInfo;
    throw e;
  }

  const allowedVerdicts = [
    "SUPPORTS",
    "REFUTES",
    "NOT ENOUGH INFO"
  ];

  if (
    !allowedVerdicts.includes(parsed.verdict) ||
    !Number.isFinite(Number(parsed.confidence)) ||
    Number(parsed.confidence) < 0 ||
    Number(parsed.confidence) > 1
  ) {
    const e = new Error("GPT V5 returned invalid verdict or confidence.");
    e.code = "INVALID_GPT_OUTPUT";
    e.usage = usageInfo;
    throw e;
  }

  const components = parsed.components;
  const assessments = parsed.component_assessments;

  if (
    !Array.isArray(components) ||
    components.length === 0 ||
    !Array.isArray(assessments) ||
    assessments.length !== components.length
  ) {
    const e = new Error("GPT V5 components or assessments are missing or incomplete.");
    e.code = "INVALID_GPT_COMPONENTS";
    e.usage = usageInfo;
    throw e;
  }

  const componentIds = components.map(item => String(item.id));

  if (
    components.some(item =>
      !item.id ||
      !String(item.text || "").trim() ||
      typeof item.entityResolved !== "boolean"
    ) ||
    new Set(componentIds).size !== componentIds.length
  ) {
    const e = new Error("GPT V5 returned invalid or duplicate component IDs.");
    e.code = "INVALID_GPT_COMPONENTS";
    e.usage = usageInfo;
    throw e;
  }

  const expectedRanks = evidence.map(item => Number(item.rank));

  if (
    expectedRanks.some(rank => !Number.isInteger(rank)) ||
    new Set(expectedRanks).size !== expectedRanks.length
  ) {
    throw new Error("Input evidence contains invalid or duplicate ranks.");
  }

  const allowedStances = ["SUPPORTS", "REFUTES", "UNCLEAR"];

  const receivedIds = assessments.map(
    item => String(item.componentId)
  );

  if (
    assessments.some(item =>
      !componentIds.includes(String(item.componentId)) ||
      !allowedStances.includes(String(item.stance).toUpperCase()) ||
      !Array.isArray(item.evidenceRanks)
    ) ||
    new Set(receivedIds).size !== componentIds.length ||
    componentIds.some(id => !receivedIds.includes(id))
  ) {
    const e = new Error("GPT V5 returned invalid or mismatched component assessments.");
    e.code = "INVALID_GPT_ASSESSMENTS";
    e.usage = usageInfo;
    throw e;
  }

  for (const assessment of assessments) {
    const ranks = assessment.evidenceRanks.map(Number);

    if (
      ranks.some(rank =>
        !Number.isInteger(rank) || !expectedRanks.includes(rank)
      ) ||
      new Set(ranks).size !== ranks.length
    ) {
      const e = new Error("GPT V5 returned invalid evidence ranks.");
      e.code = "INVALID_GPT_ASSESSMENTS";
      e.usage = usageInfo;
      throw e;
    }
  }

  return {
    ...parsed,
    confidence: Number(parsed.confidence),
    component_assessments: assessments.map(item => ({
      ...item,
      componentId: String(item.componentId),
      stance: String(item.stance).toUpperCase(),
      evidenceRanks: item.evidenceRanks.map(Number)
    })),
    model: config.model,
    usage: usageInfo
  };
}
