import fs from "node:fs/promises";
import path from "node:path";
import { config } from "../config.js";

const file = path.resolve(process.cwd(), config.usageFile);
async function read() {
  try { return JSON.parse(await fs.readFile(file, "utf8")); }
  catch { return { totalCostUsd: 0, requests: 0, promptTokens: 0, completionTokens: 0 }; }
}
export async function checkBudget() {
  if (config.maxCost > 0 && (await read()).totalCostUsd >= config.maxCost) {
    const e = new Error("Local estimated development budget reached; GPT request blocked.");
    e.status = 402; throw e;
  }
}
export async function addUsage(usage, cost) {
  const old = await read();
  const next = {
    totalCostUsd: Number((old.totalCostUsd + cost).toFixed(8)),
    requests: old.requests + 1,
    promptTokens: old.promptTokens + (usage.prompt_tokens || 0),
    completionTokens: old.completionTokens + (usage.completion_tokens || 0),
    updatedAt: new Date().toISOString()
  };
  await fs.mkdir(path.dirname(file), {recursive:true});
  await fs.writeFile(file, JSON.stringify(next, null, 2));
  return next;
}
export const getUsage = read;
