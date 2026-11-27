export function fuseV5({ ml, gpt, evidence = [] }) {
  const validVerdicts = ["SUPPORTS", "REFUTES", "NOT ENOUGH INFO"];
  const allowedStances = ["SUPPORTS", "REFUTES", "IRRELEVANT", "UNCLEAR"];

  const mlPrediction = ml?.predictedLabel ?? ml?.verdict;
  const mlVerdict = validVerdicts.includes(mlPrediction)
    ? mlPrediction
    : "NOT ENOUGH INFO";

  const rawGptVerdict = gpt?.verdict;
  const gptVerdict = validVerdicts.includes(rawGptVerdict)
    ? rawGptVerdict
    : "NOT ENOUGH INFO";

  const mlConflict =
    mlVerdict !== "NOT ENOUGH INFO" &&
    gptVerdict !== "NOT ENOUGH INFO" &&
    mlVerdict !== gptVerdict;

  const expectedRanks = evidence.map(item => Number(item.rank));
  const expectedRankSet = new Set(expectedRanks);
  const assessments = Array.isArray(gpt?.evidence_assessments)
    ? gpt.evidence_assessments
    : [];

  // Validate strict one-to-one rank coverage
  const seenRanks = new Set();
  const validAssessments = [];
  let hasInvalidOrDuplicateAssessment = false;

  for (const item of assessments) {
    const rank = Number(item?.rank);
    const stance = String(item?.stance ?? "").toUpperCase();
    if (
      !Number.isInteger(rank) ||
      !expectedRankSet.has(rank) ||
      seenRanks.has(rank) ||
      !allowedStances.includes(stance)
    ) {
      hasInvalidOrDuplicateAssessment = true;
      continue;
    }
    seenRanks.add(rank);
    validAssessments.push({ ...item, rank, stance });
  }

  const completeOneToOne =
    evidence.length > 0 &&
    !hasInvalidOrDuplicateAssessment &&
    validAssessments.length === expectedRanks.length;

  const matchingAssessments = validAssessments.filter(
    item => item.stance === gptVerdict
  );

  const supportingCount = validAssessments.filter(a => a.stance === "SUPPORTS").length;
  const refutingCount = validAssessments.filter(a => a.stance === "REFUTES").length;
  const irrelevantCount = validAssessments.filter(a => a.stance === "IRRELEVANT").length;
  const unclearCount = validAssessments.filter(a => a.stance === "UNCLEAR").length;

  let verdict = "NOT ENOUGH INFO";
  let reason = "GPT found insufficient evidence";
  let gatePassed = false;

  if (!validVerdicts.includes(rawGptVerdict)) {
    verdict = "NOT ENOUGH INFO";
    reason = "Invalid GPT verdict; abstained";
  } else if (gptVerdict === "NOT ENOUGH INFO") {
    verdict = "NOT ENOUGH INFO";
    reason = "GPT returned NOT ENOUGH INFO";
    gatePassed = completeOneToOne;
  } else if (!completeOneToOne) {
    verdict = "NOT ENOUGH INFO";
    reason = "Incomplete or invalid one-to-one evidence rank assessments; abstained";
  } else if (matchingAssessments.length === 0) {
    verdict = "NOT ENOUGH INFO";
    reason = "No evidence assessment aligned with GPT's definitive verdict";
  } else {
    verdict = gptVerdict;
    gatePassed = true;
    reason = mlConflict
      ? "GPT-led verdict passed evidence gate (ML disagreement recorded as diagnostic only)"
      : "GPT-led verdict passed evidence gate";
  }

  const wikiCount = evidence.filter(e => e.source_type === "wikipedia_bm25").length;
  const liveWebCount = evidence.filter(e => e.source_type === "live_web_serper").length;

  return {
    verdict,
    method: "gpt_led_evidence_gated_fusion_v5",
    requiresReview: mlConflict || verdict === "NOT ENOUGH INFO" || !gatePassed,
    reason,
    rationale: reason,
    diagnostics: {
      mlVerdict,
      gptVerdict,
      mlConflict,
      nliVetoApplied: false,
      completeOneToOneAssessments: completeOneToOne,
      gatePassed,
      evidenceCount: evidence.length,
      wikipediaEvidenceCount: wikiCount,
      liveWebEvidenceCount: liveWebCount,
      validAssessments: validAssessments.length,
      matchingAssessments: matchingAssessments.length,
      stanceCounts: {
        SUPPORTS: supportingCount,
        REFUTES: refutingCount,
        IRRELEVANT: irrelevantCount,
        UNCLEAR: unclearCount
      }
    },
    warning: "Research prototype fusion v5. GPT-led with evidence gating; NLI disagreement is diagnostic only."
  };
}
