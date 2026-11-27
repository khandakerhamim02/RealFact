
import { Router } from "express";
import { z } from "zod";
import { config } from "../config.js";
import { gptReason } from "../services/gpt.js";
import { fuseV3 } from "../services/fusion_v3.js";

const router = Router();

router.post("/", async (req, res, next) => {
  try {
    const parsed = z.object({
      claim: z.string().trim().min(8).max(config.maxClaimChars),
      topK: z.number().int().min(1).max(5).optional().default(5)
    }).safeParse(req.body);

    if (!parsed.success) {
      return res.status(400).json({
        error: "Invalid request",
        details: parsed.error.flatten()
      });
    }

    const { claim, topK } = parsed.data;

    const py = await fetch(`${config.pythonUrl}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ claim, top_k: topK }),
      signal: AbortSignal.timeout(180000)
    });

    const data = await py.json().catch(() => ({}));

    if (!py.ok) {
      const e = new Error(data.detail || "Python service failed");
      e.status = 502;
      throw e;
    }

    if (!data.evidence?.length) {
      return res.json({
        claim,
        verdict: "NOT ENOUGH INFO",
        message: "No evidence retrieved; GPT was not called.",
        evidence: []
      });
    }

    const gpt = await gptReason({ claim, evidence: data.evidence });

    const fusion = fuseV3({
      ml: data.ml,
      gpt,
      evidence: data.evidence
    });

    res.json({
      claim,
      verdict: fusion.verdict,
      explanation: gpt.explanation,
      evidence: data.evidence,
      ml: data.ml,
      gpt,
      fusion,
      disclaimer: "Research prototype. Automated verdicts can be wrong; inspect evidence and disagreements."
    });

  } catch (e) {
    next(e);
  }
});

export default router;
