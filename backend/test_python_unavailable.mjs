import express from "express";
import { request } from "node:http";
import verifyRouter from "./src/routes/verify.js";

const app = express();
app.use(express.json());
app.use("/api/verify", verifyRouter);

app.use((err, req, res, next) => {
  res.status(err.status || 500).json({
    error: (err.status || 500) >= 500 ? "Request failed" : err.message,
    ...(process.env.NODE_ENV !== "production" && err.status >= 500
      ? { detail: err.message }
      : {})
  });
});

globalThis.fetch = async () => {
  throw new TypeError("fetch failed");
};

const server = app.listen(0, "127.0.0.1", () => {
  const port = server.address().port;

  const req = request({
    hostname: "127.0.0.1",
    port,
    path: "/api/verify",
    method: "POST",
    headers: { "Content-Type": "application/json" }
  }, (res) => {
    let body = "";
    res.on("data", chunk => body += chunk);
    res.on("end", () => {
      console.log({
        test: "Python service unavailable",
        httpStatus: res.statusCode,
        response: JSON.parse(body),
        result: res.statusCode === 500 ? "PASS - current behavior confirmed" : "CHECK"
      });
      server.close();
    });
  });

  req.on("error", err => {
    console.error(err);
    server.close();
    process.exitCode = 1;
  });

  req.write(JSON.stringify({
    claim: "The Eiffel Tower is located in Paris."
  }));
  req.end();
});
