import express from "express";
import { request } from "node:http";
import verifyRouter from "./src/routes/verify.js";

const app = express();
app.use(express.json());
app.use("/api/verify", verifyRouter);

globalThis.fetch = async () => new Response(
  JSON.stringify({ evidence: [], ml: null }),
  { status: 200, headers: { "Content-Type": "application/json" } }
);

const server = app.listen(0, "127.0.0.1", () => {
  const req = request({
    hostname: "127.0.0.1",
    port: server.address().port,
    path: "/api/verify",
    method: "POST",
    headers: { "Content-Type": "application/json" }
  }, res => {
    let body = "";
    res.on("data", chunk => body += chunk);
    res.on("end", () => {
      const data = JSON.parse(body);
      console.log({
        test: "No evidence returned",
        httpStatus: res.statusCode,
        verdict: data.verdict,
        message: data.message,
        result: res.statusCode === 200 &&
          data.verdict === "NOT ENOUGH INFO" &&
          data.evidence.length === 0
          ? "PASS" : "CHECK"
      });
      server.close();
    });
  });

  req.write(JSON.stringify({
    claim: "The Eiffel Tower is located in Paris."
  }));
  req.end();
});
