export function fuse({ml,gpt}) {
  const mlLabel = ml.predictedLabel;
  const mlConf = Math.max(...Object.values(ml.probabilities));
  const same = mlLabel === gpt.verdict;
  let verdict, rationale;

  if (same) {
    verdict = mlLabel;
    rationale = "NLI and GPT independently returned the same verdict.";
  } else if (mlLabel === "NOT ENOUGH INFO" && gpt.verdict !== "NOT ENOUGH INFO") {
    verdict = gpt.confidence >= 0.80 ? gpt.verdict : "NOT ENOUGH INFO";
    rationale = gpt.confidence >= 0.80
      ? "NLI was inconclusive; GPT supplied a high-confidence verdict. Manual review is recommended."
      : "Systems disagreed and GPT confidence was below the provisional threshold.";
  } else if (gpt.verdict === "NOT ENOUGH INFO" && mlLabel !== "NOT ENOUGH INFO") {
    verdict = mlConf >= 0.85 ? mlLabel : "NOT ENOUGH INFO";
    rationale = mlConf >= 0.85
      ? "GPT was inconclusive; NLI had a high-confidence prediction. Manual review is recommended."
      : "Systems disagreed and NLI confidence was below the provisional threshold.";
  } else {
    verdict = "NOT ENOUGH INFO";
    rationale = "NLI and GPT disagreed between SUPPORTS and REFUTES; fusion abstains.";
  }
  return {
    verdict, rationale, requiresReview:!same, mlConfidence:mlConf,
    gptConfidence:gpt.confidence, method:"provisional_rule_based_fusion_v1",
    warning:"Research prototype: fusion rules require validation on a separate validation set."
  };
}
