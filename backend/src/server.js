import express from "express";
import cors from "cors";
import helmet from "helmet";
import { rateLimit } from "express-rate-limit";
import { config } from "./config.js";
import verifyRouter from "./routes/verify.js";
import { getUsage } from "./services/usage.js";

const app = express();
app.use(helmet());
app.use(cors({origin:[/^http:\/\/localhost:\d+$/,/^http:\/\/127\.0\.0\.1:\d+$/],methods:["GET","POST"],allowedHeaders:["Content-Type"]}));
app.use(express.json({limit:"32kb"}));
app.use("/api",rateLimit({windowMs:60000,limit:Number(process.env.MAX_REQUESTS_PER_MINUTE||10)}));

app.get("/api/health",async(req,res)=>{
  let python="offline";
  try { const r=await fetch(`${config.pythonUrl}/health`,{signal:AbortSignal.timeout(2500)});python=r.ok?"online":"error"; } catch {}
  res.json({status:"ok",pythonService:python,openRouterConfigured:Boolean(config.apiKey)});
});
app.get("/api/usage",async(req,res)=>res.json(await getUsage()));
app.use("/api/verify",verifyRouter);
app.use((req,res)=>res.status(404).json({error:"Route not found"}));
app.use((err,req,res,next)=>{
  if((err.status||500)>=500) console.error("[TruthGard]",err.message);
  res.status(err.status||500).json({error:(err.status||500)>=500?"Request failed":err.message,
    ...(process.env.NODE_ENV!=="production"&&err.status>=500?{detail:err.message}:{})});
});
app.listen(config.port,"127.0.0.1",()=>console.log(`TruthGard backend: http://127.0.0.1:${config.port}`));

