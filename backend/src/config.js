import dotenv from "dotenv";
dotenv.config();

const num = (key, fallback) => {
  const n = Number(process.env[key] ?? fallback);
  if (!Number.isFinite(n) || n < 0) throw new Error(`Invalid ${key}`);
  return n;
};

export const config = {
  port: num("PORT", 5000),
  frontendOrigin: process.env.FRONTEND_ORIGIN || "http://localhost:5173",
  pythonUrl: process.env.PYTHON_SERVICE_URL || "http://127.0.0.1:8001",
  apiKey: process.env.OPENROUTER_API_KEY || "",
  model: process.env.OPENROUTER_MODEL || "openai/gpt-6-luna",
  siteUrl: process.env.OPENROUTER_SITE_URL || "http://localhost:5173",
  appName: process.env.OPENROUTER_APP_NAME || "TruthGard",
  serperApiKey: process.env.SERPER_API_KEY || "",
  serperTopK: Math.min(10, Math.max(1, Math.floor(num("SERPER_TOP_K", 5)))),
  serperTimeoutMs: Math.max(1000, num("SERPER_TIMEOUT_MS", 10000)),
  inputRate: num("MODEL_INPUT_USD_PER_MILLION", 0.10),
  outputRate: num("MODEL_OUTPUT_USD_PER_MILLION", 0.50),
  maxOutput: Math.min(800, num("MAX_OUTPUT_TOKENS", 450)),
  maxClaimChars: Math.min(3000, num("MAX_CLAIM_CHARS", 1200)),
  maxCost: num("MAX_API_COST_USD", 3.90),
  usageFile: process.env.USAGE_FILE || "./usage.json"
};
