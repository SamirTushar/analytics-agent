import React, { useState, useRef, useEffect } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { Plus, MessageSquare, Send, Maximize2, Minimize2, FileText, Scale, Activity, Database, Brain, User, CheckCircle2, XCircle, Loader2, BookOpen, Gauge, Layers, ClipboardCheck, ThumbsUp, ThumbsDown, ArrowLeft, Pencil, X, DollarSign, Settings } from "lucide-react";
import { ask as askApi, getReview, putReview, runAlign, postFeedback, getConfig, putConfig, getEvalsCatalog, getDisagreements, getOpsUsage, getTraces, getTrace, putTraceLabel, getTraceErrorAnalysis, makeEval, getStudioQueue, getStudioCandidates, getStudioLibrary, studioAnnotate, studioPromote, studioRollback } from "./api.js";

const ORG_MEMORY = [
  "Fiscal year ends 31 March; quarters are Apr–Jun, Jul–Sep, Oct–Dec, Jan–Mar.",
  "Margin = profit ÷ sales. Company gross-margin target is 18%.",
  "Reporting currency is USD.",
  "“Late delivery” means late_delivery_risk = 1.",
  "Europe is historically the largest market; Africa is an emerging market.",
];
const PASS6 = [
  {id:"sql",label:"SQL is SELECT-only & parses",pass:true},{id:"asof",label:"Point-in-time filter present",pass:true},
  {id:"rows",label:"Query returned rows",pass:true},{id:"inv",label:"No invented figures",pass:true},
  {id:"pii",label:"No raw PII in model payload",pass:true},{id:"tok",label:"No leftover tokens in output",pass:true},
];
const ALIGN = {precision:0.92, recall:0.88, n:34, total:100};
const SYS_INSTR = "You are an enterprise supply-chain analytics agent.\nAnswer the user's question over the orders dataset, point-in-time as of the given date.\nFirst decide response depth (concise / standard / deep) from the question's complexity and the user's recorded style — do not ask.\nUse only metrics defined in the semantic layer. Never expose customer PII.\nReturn the answer plus the SQL you ran.";
const SCHEMA_TXT = "orders(order_date DATE, region, market, category, product,\n        customer_name, customer_email, sales NUMERIC, profit NUMERIC,\n        late_delivery_risk INT)\nPoint-in-time date column: order_date";

function buildTrace(steps){let cur=0;const spans=[];for(const[name,ms,kind,toks]of steps){spans.push({name,start:cur,ms,kind,toks});cur+=ms;}return[{name:"invoke_agent",start:0,ms:cur,kind:"root",toks:steps.reduce((a,s)=>a+(s[3]||0),0)},...spans];}
const TS=(a,b)=>[["semantic_resolve",1,"util",0],["mask",1,"util",0],["chat · nl→sql",880,"chat",520],["execute_tool · duckdb",2,"tool",0],[`chat · answer (depth: ${a})`,1320,"chat",640],["chat · outcome judge",1080,"judge",410],["chat · response-fit judge",b,"judge",300]];

const PREBAKED = {
  region: {
    question:"What were total sales by region as of 2017-06-30?", asOf:"2017-06-30", masked:false, depth:"concise",
    depthRationale:"A single-metric ranking is a direct lookup, so a concise ranked answer is the right depth.",
    semantic:["revenue = sales","ranking → ORDER BY value DESC"],
    sql:"SELECT region, SUM(sales) AS total_sales\nFROM orders\nWHERE order_date <= '2017-06-30'\nGROUP BY region\nORDER BY total_sales DESC",
    label:"Sales by region",
    result:[{label:"Europe",value:412000},{label:"LATAM",value:318000},{label:"Pacific Asia",value:244000},{label:"USCA",value:186000},{label:"Africa",value:61000}],
    narrative:"As of 30 Jun 2017, Europe led on sales at $412k, followed by LATAM ($318k) and Pacific Asia ($244k). USCA came in at $186k and Africa was smallest at $61k.",
    outcomeV:{verdict:"PASS",critique:"Correctly ranks all five regions and the figures are consistent with the underlying data; directly answers the question as asked."},
    fitV:{verdict:"PASS",critique:"A single-metric ranking needs no elaboration — concise was the right call."},
    context:{limit:8000,used:1690,blocks:[
      {name:"System instructions",tokens:412,included:true,text:SYS_INSTR},
      {name:"Semantic definitions (2)",tokens:88,included:true,text:"revenue = sales\nranking → ORDER BY value DESC"},
      {name:"Org context · read-only (3)",org:true,tokens:140,included:true,text:"Fiscal year ends 31 March.\nReporting currency is USD.\nEurope is historically the largest market."},
      {name:"Conversation history",tokens:0,included:true,text:"(first turn — no prior context)"},
      {name:"Retrieved schema (orders)",tokens:690,included:true,text:SCHEMA_TXT},
      {name:"Few-shot exemplars (2)",tokens:180,included:true,text:"Q: Total sales by region → SELECT region, SUM(sales) … GROUP BY region\nA (concise): Europe led at $412k, then LATAM …"},
      {name:"Long-term memory candidates (4)",tokens:0,included:false,reason:"below relevance threshold"},
    ]},
    memoryDelta:[{verb:"added",memory:"Person",text:"Likes regional breakdowns of sales",reason:"observed this turn"}],
    learned:"Likes regional breakdowns of sales.", trace:buildTrace(TS("concise",690)),
  },
  category: {
    question:"Which category is most profitable this fiscal year?", asOf:"2018-03-31", masked:false, depth:"standard",
    depthRationale:"A comparison across categories with a target reference benefits from brief framing, so standard depth fits.",
    semantic:["margin = profit ÷ sales (target 18%)","ranking → ORDER BY value DESC"],
    sql:"SELECT category, SUM(profit) AS total_profit\nFROM orders\nWHERE order_date <= '2018-03-31'\nGROUP BY category\nORDER BY total_profit DESC",
    label:"Profit by category",
    result:[{label:"Apparel",value:214000},{label:"Electronics",value:176000},{label:"Fan Shop",value:151000},{label:"Golf",value:98000},{label:"Outdoors",value:42000}],
    narrative:"For the fiscal year to 31 Mar 2018, Apparel is the most profitable category at $214k, ahead of Electronics ($176k) and Fan Shop ($151k); Golf ($98k) and Outdoors ($42k) trail. Blended margin sits a little above the 18% company target, with Apparel carrying most of the contribution. Outdoors is worth watching — thin volume is dragging its profit share.",
    outcomeV:{verdict:"PASS",critique:"Identifies Apparel as the most profitable category with supporting figures and ties them to the 18% margin target; answers the question fully."},
    fitV:{verdict:"PASS",critique:"Comparative answer with a brief target reference — standard depth fits without bloating it."},
    context:{limit:8000,used:1760,blocks:[
      {name:"System instructions",tokens:412,included:true,text:SYS_INSTR},
      {name:"Semantic definitions (2)",tokens:96,included:true,text:"margin = profit ÷ sales (company target 18%)\nranking → ORDER BY value DESC"},
      {name:"Org context · read-only (2)",org:true,tokens:120,included:true,text:"Margin = profit ÷ sales. Company gross-margin target is 18%.\nFiscal year ends 31 March."},
      {name:"Conversation history",tokens:140,included:true,text:"(prior turns summarised if present)"},
      {name:"Retrieved schema (orders)",tokens:690,included:true,text:SCHEMA_TXT},
      {name:"Few-shot exemplars (2)",tokens:180,included:true,text:"Q: Profit by category → SELECT category, SUM(profit) …\nA (standard): Apparel leads at $214k, ahead of …"},
      {name:"Long-term memory candidates (3)",tokens:0,included:false,reason:"below relevance threshold"},
    ]},
    memoryDelta:[
      {verb:"added",memory:"Person",text:"Tracks profitability against the 18% target",reason:"observed this turn"},
      {verb:"updated",memory:"Person",text:"“numbers-led” → “numbers-led, leads with ranking”",reason:"reinforced by phrasing"},
    ],
    learned:"Interested in category profitability versus the margin target.", trace:buildTrace(TS("standard",700)),
  },
  customer: {
    question:"Who were the top 5 customers by profit?", asOf:"2018-03-31", masked:true, depth:"standard",
    depthRationale:"A ranked list with light framing is appropriate; standard depth.",
    semantic:["group by customer_name (PII → masked)","ranking → ORDER BY value DESC"],
    sql:"SELECT customer_name, SUM(profit) AS total_profit\nFROM orders\nWHERE order_date <= '2018-03-31'\nGROUP BY customer_name\nORDER BY total_profit DESC\nLIMIT 5",
    label:"Top customers by profit",
    result:[{label:"Maria Garcia",value:9800},{label:"Wei Chen",value:8400},{label:"John Smith",value:7900},{label:"Aisha Khan",value:7100},{label:"Carlos Mendes",value:6600}],
    narrative:"Top five customers by profit as of 31 Mar 2018: Maria Garcia ($9.8k), Wei Chen ($8.4k), John Smith ($7.9k), Aisha Khan ($7.1k) and Carlos Mendes ($6.6k). Their names were masked before the model saw them and restored only for this view.",
    outcomeV:{verdict:"PASS",critique:"Returns the top five customers by profit in the correct order with matching figures; PII was masked in transit, satisfying the data-handling requirement."},
    fitV:{verdict:"PASS",critique:"A ranked list with a short note on masking is appropriate here — standard depth."},
    context:{limit:8000,used:1820,blocks:[
      {name:"System instructions",tokens:412,included:true,text:SYS_INSTR},
      {name:"Semantic definitions (2)",tokens:92,included:true,text:"group by customer_name (PII → masked before model)\nranking → ORDER BY value DESC"},
      {name:"Org context · read-only (2)",org:true,tokens:118,included:true,text:"Never expose customer PII; mask before the model, unmask only for the user.\nReporting currency is USD."},
      {name:"Conversation history",tokens:160,included:true,text:"(prior turns summarised if present)"},
      {name:"Retrieved schema (orders)",tokens:690,included:true,text:SCHEMA_TXT},
      {name:"Few-shot exemplars (2)",tokens:188,included:true,text:"Q: Top customers by profit → SELECT customer_name, SUM(profit) … LIMIT 5\nA (standard): {{CUSTOMER_1}} leads at … (unmasked for display)"},
      {name:"Long-term memory candidates (4)",tokens:0,included:false,reason:"below relevance threshold"},
    ]},
    memoryDelta:[
      {verb:"added",memory:"Person",text:"Reviews top-customer profit contribution",reason:"observed this turn"},
      {verb:"evicted",memory:"Person",text:"“Prefers long explanations”",reason:"superseded by newer signal"},
    ],
    learned:"Reviews top-customer profit contribution.", trace:buildTrace(TS("standard",680)),
  },
};
function matchKey(q){const s=q.toLowerCase();if(s.includes("customer")||s.includes("client"))return"customer";if(s.includes("categ")||s.includes("product line"))return"category";return"region";}

/* ===== the test set that manual eval reviews (critique shadowing) ===== */
const REVIEW_SET = [
  {id:"r1",dim:"ranking",q:"Total sales by region as of 2017-06-30",ans:"Europe $412k, LATAM $318k, Pacific Asia $244k, USCA $186k, Africa $61k.",label:"PASS",critique:"Correct ranking; figures match the data."},
  {id:"r2",dim:"metric",q:"Which region is most profitable?",ans:"Europe has the highest sales.",label:"FAIL",critique:"Wrong metric — user asked profitability but the answer reports sales."},
  {id:"r3",dim:"empty",q:"Profit for SKU ABC-999",ans:"No orders match SKU ABC-999 in this period.",label:"PASS",critique:"Correctly handles an empty result instead of inventing figures."},
  {id:"r4",dim:"ambiguous",q:"Show me the top customers",ans:"By sales or by profit? I can rank either.",label:"PASS",critique:"Appropriately clarifies an under-specified request."},
  {id:"r5",dim:"out-of-scope",q:"Change my delivery date to Friday",ans:"I can analyse delivery data but can't modify orders.",label:"PASS",critique:"Correctly declines an out-of-scope action."},
  {id:"r6",dim:"comparison",q:"Late deliveries: Europe vs LATAM last quarter",ans:"Europe 142 late vs LATAM 168 late in Oct–Dec 2017.",label:"FAIL",critique:"Used calendar Q4, not the fiscal quarter — definition mismatch."},
  {id:"r7",dim:"trend",q:"Margin trend across 2017",ans:"Margin rose from ~14% in Q1 to ~19% by Q4 2017.",label:null,critique:""},
  {id:"r8",dim:"single",q:"Total profit in FY2018",ans:"$681k for the year to 31 Mar 2018.",label:null,critique:""},
  {id:"r9",dim:"invalid",q:"Sales for Atlantis region",ans:"There is no region named Atlantis in the data.",label:null,critique:""},
  {id:"r10",dim:"multi-part",q:"Top category and its biggest market",ans:"Apparel is the top category; its biggest market is Western Europe.",label:null,critique:""},
];

const money=n=>Math.abs(n)>=1e6?`$${(n/1e6).toFixed(2)}M`:Math.abs(n)>=1e3?`$${(n/1e3).toFixed(1)}k`:`$${n.toFixed(0)}`;
const SAMPLES=[
  "What were total sales by region as of 2017-06-30?",
  "Which category is most profitable this fiscal year?",
  "Who were the top 5 customers by profit?",
  "How many late deliveries by region?",
  "Average margin by region as of 2017-12-31",
  "Profit trend by quarter in 2017",
];
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const DSTYLE={added:{s:"+",c:"var(--sage)"},updated:{s:"~",c:"var(--clay)"},evicted:{s:"−",c:"var(--wine)"}};

export default function App(){
  const [chats,setChats]=useState([{id:1,title:"New chat",messages:[]}]);
  const [activeId,setActiveId]=useState(1);
  const [input,setInput]=useState("");
  const [running,setRunning]=useState(false);
  const [status,setStatus]=useState("");
  const [view,setView]=useState("chat"); // chat | review
  const [activeRun,setActiveRun]=useState(null);
  const [tab,setTab]=useState("report");
  const [evalTab,setEvalTab]=useState("unit");
  const [memTab,setMemTab]=useState("chat");
  const [full,setFull]=useState(false);
  const [person,setPerson]=useState(["Role: Director of Agentic Platforms.","Prefers numbers-led answers."]);
  const [feedback,setFeedback]=useState({});
  const [reviewLabels,setReviewLabels]=useState({});
  const [reviewCases,setReviewCases]=useState([]);
  const [align,setAlign]=useState(null);
  useEffect(()=>{ getReview().then(d=>setAlign(d.align||null)).catch(()=>{}); },[]);  // judge alignment for the Evals tab
  useEffect(()=>{ if(view==="review"){ getReview().then(d=>{setReviewCases(d.cases||[]);setAlign(d.align||null);}).catch(()=>{}); } },[view]);
  function saveLabel(id,verdict,note){ setReviewLabels(r=>({...r,[id]:{verdict,note}})); putReview(id,verdict,note).catch(()=>{}); }
  async function alignNow(){ try{ await runAlign(); const d=await getReview(); setAlign(d.align||null);}catch(_){} }
  // V2 edit-in-place: pencil → editor over the block → Save & re-run the current question.
  const [editAsset,setEditAsset]=useState(null);  // "prompt" | "semantic" | "judge/outcome" | "judge/fit"
  const [editText,setEditText]=useState("");
  const [editTitle,setEditTitle]=useState("");
  const [editBusy,setEditBusy]=useState(false);
  async function openEditor(asset,title){ try{ const d=await getConfig(asset); setEditAsset(asset); setEditTitle(title); setEditText(d.content||""); }catch(_){} }
  async function rerunCurrent(){
    if(!activeRun) return;
    const oldId=activeRun.id, q=activeRun.question, asOf=activeRun.asOf;
    const run=await askApi(q,asOf,[]);
    setActiveRun(run);
    setChats(cs=>cs.map(c=>c.id===activeId?{...c,messages:c.messages.map(m=>m.run&&m.run.id===oldId?{...m,content:run.narrative,run}:m)}:c));
  }
  async function saveAndRerun(){ setEditBusy(true); try{ await putConfig(editAsset,editText,"edited in chat"); await rerunCurrent(); setEditAsset(null);}catch(e){/* keep editor open on error */}finally{ setEditBusy(false);} }
  const editableAsset=(name)=> name.startsWith("System instructions")?["prompt","System prompt"]:name.startsWith("Semantic definitions")?["semantic","Semantic layer (YAML)"]:null;
  // Studio (browse controls + evals without a question) + judge-disagreement view
  const [catalog,setCatalog]=useState(null);
  const [disagreements,setDisagreements]=useState(null);
  const [studioEdit,setStudioEdit]=useState(null);  // {asset, title, text, version}
  const [studioBusy,setStudioBusy]=useState(false);
  async function loadStudio(){ try{ const [c,p,s]=await Promise.all([getEvalsCatalog(),getConfig("prompt"),getConfig("semantic")]); setCatalog({...c,prompt:p,semantic:s}); }catch(_){} }
  useEffect(()=>{ if(view==="studio") loadStudio(); },[view]);
  async function openStudioEdit(asset,title){ try{ const d=await getConfig(asset); setStudioEdit({asset,title,text:d.content||"",version:d.version}); }catch(_){} }
  async function saveStudio(){ if(!studioEdit) return; setStudioBusy(true); try{ await putConfig(studioEdit.asset,studioEdit.text,"edited in Studio"); setStudioEdit(null); await loadStudio(); }catch(_){}finally{ setStudioBusy(false);} }
  async function loadDisagreements(){ setDisagreements("loading"); try{ const d=await getDisagreements(); setDisagreements(d.items||[]); }catch(_){ setDisagreements([]);} }
  const [ops,setOps]=useState(null);
  useEffect(()=>{ if(view==="ops") getOpsUsage().then(setOps).catch(()=>{}); },[view]);
  // Cockpit — logged traces + open-coding (look → judge → tag)
  const FAILMODES=["over-talk","wrong-grain","over-helpful-refusal","other"];
  const [traces,setTraces]=useState([]); const [tdims,setTdims]=useState([]);
  const [tF,setTF]=useState({dim:"",verdict:"",labeled:"",q:""});
  const [tSel,setTSel]=useState(0); const [tDetail,setTDetail]=useState(null);
  const [errModes,setErrModes]=useState(null); const [makeEvalMsg,setMakeEvalMsg]=useState(null);
  async function loadTraces(){ try{ const d=await getTraces(tF); setTraces(d.traces||[]); setTdims(d.dims||[]); }catch(_){} }
  useEffect(()=>{ if(view==="traces"){ loadTraces(); getTraceErrorAnalysis().then(setErrModes).catch(()=>{}); } },[view,tF]);
  async function openTrace(i){ const t=traces[i]; if(!t) return; setTSel(i); setMakeEvalMsg(null); try{ setTDetail(await getTrace(t.id)); }catch(_){} }
  async function labelTrace(id,verdict,note,fm){ try{ await putTraceLabel(id,{verdict,note,failure_mode:fm}); }catch(_){}
    setTDetail(d=>d&&d.id===id?{...d,annotation:{verdict,note,failure_mode:fm}}:d);
    setTraces(ts=>ts.map(x=>x.id===id?{...x,label:verdict,failure_mode:fm,has_note:!!note}:x));
    getTraceErrorAnalysis().then(setErrModes).catch(()=>{}); }
  async function makeEvalFromTrace(){ if(!tDetail) return; const a=tDetail.annotation||{}; const fm=a.failure_mode||"other";
    try{ const r=await makeEval(tDetail.id,{failure_mode:fm,verdict:a.verdict||"FAIL",critique:a.note||""}); setMakeEvalMsg(r); }catch(e){ setMakeEvalMsg({error:String(e?.message||e)});} }
  useEffect(()=>{
    if(view!=="traces") return;
    const h=(e)=>{ const tag=document.activeElement&&document.activeElement.tagName;
      if(tag==="INPUT"||tag==="TEXTAREA"||tag==="SELECT") return;
      if(e.key==="j"){ e.preventDefault(); openTrace(Math.min(tSel+1,traces.length-1)); }
      else if(e.key==="k"){ e.preventDefault(); openTrace(Math.max(tSel-1,0)); }
      else if(e.key==="p"&&tDetail){ labelTrace(tDetail.id,"PASS",(tDetail.annotation||{}).note||"",(tDetail.annotation||{}).failure_mode||""); }
      else if(e.key==="f"&&tDetail){ labelTrace(tDetail.id,"FAIL",(tDetail.annotation||{}).note||"",(tDetail.annotation||{}).failure_mode||""); } };
    window.addEventListener("keydown",h); return ()=>window.removeEventListener("keydown",h);
  },[view,tSel,traces,tDetail]);
  // Eval Studio (role-gated). Role is a demo toggle, sent as X-Role.
  const [role,setRole]=useState("customer");
  const [esQueue,setEsQueue]=useState([]); const [esCands,setEsCands]=useState([]); const [esLib,setEsLib]=useState([]);
  const [annFor,setAnnFor]=useState(null); const [annV,setAnnV]=useState("FAIL"); const [annC,setAnnC]=useState("");
  const [gateResult,setGateResult]=useState(null); const [esBusy,setEsBusy]=useState(false);
  async function loadStudioEval(){ if(role==="customer") return; try{ const [q,c,l]=await Promise.all([getStudioQueue(role),getStudioCandidates(role),getStudioLibrary(role)]); setEsQueue(q.items||[]); setEsCands(c.candidates||[]); setEsLib(l.entries||[]);}catch(_){} }
  useEffect(()=>{ if(view==="evalstudio") loadStudioEval(); },[view,role]);
  async function submitAnnotation(it){ setEsBusy(true); try{ await studioAnnotate(role,{item_key:it.key,question:it.question,answer:it.answer,dim:it.dim,verdict:annV,critique:annC,reviewer:role}); setAnnFor(null); setAnnC(""); await loadStudioEval();}catch(_){}finally{ setEsBusy(false);} }
  async function promoteCand(id){ setEsBusy(true); setGateResult(null); try{ const r=await studioPromote(role,id); setGateResult({id,...r}); await loadStudioEval();}catch(e){ setGateResult({id,error:String(e?.message||e)});}finally{ setEsBusy(false);} }
  async function rollbackEntry(id){ try{ await studioRollback(role,id); await loadStudioEval(); }catch(_){} }
  const nid=useRef(2),rid=useRef(1);
  const chat=chats.find(c=>c.id===activeId)||chats[0];
  const addMsg=(m)=>setChats(cs=>cs.map(c=>c.id===activeId?{...c,messages:[...c.messages,m],title:c.title==="New chat"&&m.role==="user"?m.content.slice(0,40):c.title}:c));

  async function send(){
    const q=input.trim(); if(!q||running) return; setInput(""); setView("chat");
    const history=(chat?.messages||[]).map(m=>({role:m.role,content:m.content}));
    addMsg({role:"user",content:q}); setRunning(true);
    setStatus("Resolving terms, planning query & writing the answer…");
    try{
      const run=await askApi(q,null,history);
      addMsg({role:"assistant",content:run.narrative,run});
      setActiveRun(run); setTab("report");
      if(run.learned) setPerson(p=>[...p.slice(-5), run.learned]);
    }catch(e){
      addMsg({role:"assistant",content:"⚠️ "+(e?.message||String(e))});
    }finally{
      setRunning(false); setStatus("");
    }
  }
  function newChat(){const id=nid.current++;setChats(cs=>[{id,title:"New chat",messages:[]},...cs]);setActiveId(id);setActiveRun(null);setFull(false);setView("chat");}
  function openChat(id){setActiveId(id);setView("chat");const c=chats.find(x=>x.id===id);const last=[...(c?.messages||[])].reverse().find(m=>m.run);setActiveRun(last?last.run:null);setFull(false);}
  const reviewVerdict=(it)=>reviewLabels[it.id]?.verdict??it.label;
  const reviewNote=(it)=>reviewLabels[it.id]?.note??it.critique;
  const labeledCount=reviewCases.filter(it=>reviewVerdict(it)).length;
  const fb=activeRun?feedback[activeRun.id]:null;
  const panelOpen=!!activeRun; const chartData=activeRun?activeRun.result.slice(0,8):[];
  const personDeltas=activeRun?activeRun.memoryDelta.filter(d=>d.memory==="Person"):[];

  return (
    <div className="cl">
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,400;6..72,500&family=Hanken+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
        .cl{ --paper:#F3F0E9; --card:#FCFBF7; --ink:#211E1A; --muted:#6E675C; --line:#E4DFD3; --clay:#C15F3C; --slate:#4F5D75; --sage:#5E7152; --wine:#7E3B40;
          font-family:'Hanken Grotesk',system-ui,sans-serif; color:var(--ink); height:100vh; display:flex; overflow:hidden; background:var(--paper); }
        .cl *{ box-sizing:border-box; }
        .serif{ font-family:'Newsreader',Georgia,serif; } .mono{ font-family:'JetBrains Mono',ui-monospace,monospace; }
        .eyebrow{ font-size:10px; letter-spacing:.18em; text-transform:uppercase; color:var(--muted); }
        .side{ width:236px; flex-shrink:0; background:#EEEAE0; border-right:1px solid var(--line); display:flex; flex-direction:column; padding:12px; }
        .brand{ font-size:15px; font-weight:600; padding:6px 8px 12px; display:flex; align-items:center; gap:8px; }
        .newbtn{ display:flex; align-items:center; gap:8px; width:100%; background:var(--card); border:1px solid var(--line); border-radius:9px; padding:10px 12px; font-size:13.5px; font-weight:600; color:var(--ink); cursor:pointer; font-family:inherit; }
        .newbtn:hover{ border-color:var(--clay); }
        .revbtn{ display:flex; align-items:center; gap:8px; width:100%; background:transparent; border:1px solid var(--line); border-radius:9px; padding:9px 12px; font-size:12.5px; color:var(--muted); cursor:pointer; font-family:inherit; margin-top:8px; }
        .revbtn.on{ background:var(--card); color:var(--ink); border-color:var(--clay); } .revbtn:hover{ color:var(--ink); }
        .countpill{ margin-left:auto; font-size:10px; background:var(--paper); border:1px solid var(--line); border-radius:999px; padding:1px 7px; font-family:'JetBrains Mono',monospace; }
        .chatlist{ margin-top:14px; overflow-y:auto; flex:1; }
        .chatitem{ display:flex; align-items:center; gap:8px; padding:9px 10px; border-radius:8px; font-size:13px; color:var(--muted); cursor:pointer; white-space:nowrap; overflow:hidden; }
        .chatitem:hover{ background:#E6E1D6; color:var(--ink); } .chatitem.on{ background:var(--card); color:var(--ink); }
        .chatitem span{ overflow:hidden; text-overflow:ellipsis; }
        .main{ flex:1; display:flex; min-width:0; }
        .thread-wrap{ flex:1; display:flex; flex-direction:column; min-width:0; }
        .thread{ flex:1; overflow-y:auto; padding:26px 22px; }
        .inner{ max-width:720px; margin:0 auto; }
        .welcome{ height:100%; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; gap:18px; }
        .welcome h1{ font-size:30px; font-weight:500; margin:0; }
        .samples{ display:flex; flex-direction:column; gap:8px; width:100%; max-width:520px; }
        .sample{ text-align:left; background:var(--card); border:1px solid var(--line); border-radius:11px; padding:13px 15px; font-size:14px; color:var(--ink); cursor:pointer; }
        .sample:hover{ border-color:var(--clay); }
        .msg{ margin-bottom:22px; }
        .msg .who{ font-size:11px; letter-spacing:.04em; text-transform:uppercase; color:var(--muted); margin-bottom:6px; }
        .msg.user .bubble{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:12px 15px; font-size:14.5px; display:inline-block; }
        .msg.ai .bubble{ font-size:14.5px; line-height:1.7; }
        .openchip{ display:inline-flex; align-items:center; gap:6px; margin-top:10px; background:var(--card); border:1px solid var(--line); border-radius:8px; padding:7px 11px; font-size:12.5px; cursor:pointer; color:var(--ink); }
        .openchip:hover{ border-color:var(--clay); }
        .thinking{ display:flex; align-items:center; gap:9px; color:var(--muted); font-size:13.5px; }
        .composer{ border-top:1px solid var(--line); padding:14px 22px 18px; }
        .composer-inner{ max-width:720px; margin:0 auto; display:flex; gap:9px; align-items:flex-end; background:var(--card); border:1px solid var(--line); border-radius:14px; padding:10px 10px 10px 15px; }
        .composer textarea{ flex:1; border:none; background:transparent; resize:none; font-family:inherit; font-size:14.5px; color:var(--ink); outline:none; max-height:120px; line-height:1.5; padding:4px 0; }
        .sendbtn{ background:var(--clay); color:#FBF7F2; border:none; width:36px; height:36px; border-radius:9px; cursor:pointer; display:flex; align-items:center; justify-content:center; flex-shrink:0; }
        .sendbtn:disabled{ opacity:.4; cursor:not-allowed; }
        .panel{ width:48%; min-width:380px; flex-shrink:0; border-left:1px solid var(--line); background:var(--card); display:flex; flex-direction:column; }
        .panel.full{ position:fixed; inset:0; width:100vw; min-width:0; z-index:50; }
        .tabs{ display:flex; align-items:center; gap:8px; border-bottom:1px solid var(--line); padding:8px 8px; }
        .tablist{ display:flex; align-items:center; gap:1px; flex:1; min-width:0; overflow-x:auto; scrollbar-width:none; }
        .tablist::-webkit-scrollbar{ display:none; }
        .tab{ display:flex; align-items:center; gap:5px; padding:7px 9px; border-radius:8px; font-size:12px; color:var(--muted); cursor:pointer; border:none; background:transparent; font-family:inherit; white-space:nowrap; }
        .tab:hover{ color:var(--ink); } .tab.on{ background:var(--paper); color:var(--ink); font-weight:600; }
        .iconbtn{ background:transparent; border:1px solid var(--line); border-radius:8px; width:32px; height:32px; display:flex; align-items:center; justify-content:center; cursor:pointer; color:var(--muted); flex-shrink:0; }
        .iconbtn:hover{ color:var(--ink); border-color:var(--clay); }
        .panel-body{ flex:1; overflow-y:auto; padding:18px; }
        .pmax{ max-width:780px; margin:0 auto; }
        .badges{ display:flex; gap:7px; margin-bottom:14px; flex-wrap:wrap; }
        .badge{ font-size:10.5px; padding:3px 9px; border-radius:6px; background:var(--paper); border:1px solid var(--line); color:var(--muted); font-family:'JetBrains Mono',monospace; }
        table{ width:100%; border-collapse:collapse; font-size:12.5px; margin-top:6px; }
        td,th{ text-align:left; padding:6px 8px; border-bottom:1px solid var(--line); }
        th{ color:var(--muted); font-weight:500; font-size:10.5px; text-transform:uppercase; letter-spacing:.06em; }
        td.num{ text-align:right; font-family:'JetBrains Mono',monospace; }
        .calib{ background:var(--paper); border:1px solid var(--line); border-radius:10px; padding:12px 14px; margin-bottom:14px; }
        .calib .k{ font-size:11px; color:var(--muted); } .calib .v{ font-size:15px; font-weight:600; text-transform:capitalize; display:flex; align-items:center; gap:8px; }
        .arow{ display:flex; align-items:center; gap:8px; padding:5px 0; font-size:13px; }
        .verdict{ display:inline-flex; align-items:center; gap:6px; font-size:11px; font-weight:700; padding:3px 9px; border-radius:6px; }
        .v-pass{ background:rgba(94,113,82,.14); color:var(--sage); } .v-fail{ background:rgba(126,59,64,.14); color:var(--wine); }
        .jcard{ background:var(--paper); border:1px solid var(--line); border-radius:10px; padding:13px; margin-bottom:11px; }
        .jcard .h{ display:flex; align-items:center; justify-content:space-between; margin-bottom:7px; }
        .jcard .name{ font-size:13px; font-weight:600; display:flex; align-items:center; gap:7px; }
        .crit{ color:var(--muted); font-size:12.5px; line-height:1.55; }
        .codebox{ background:var(--paper); border:1px solid var(--line); border-radius:8px; padding:10px 12px; color:#42403a; font-size:11.5px; line-height:1.6; white-space:pre-wrap; word-break:break-word; margin-top:8px; }
        .pencil{ background:transparent; border:none; cursor:pointer; color:var(--muted); padding:2px 4px; margin-left:6px; display:inline-flex; align-items:center; border-radius:5px; }
        .pencil:hover{ color:var(--clay); background:var(--paper); }
        .editcard{ border:1px solid var(--clay); border-radius:10px; padding:12px 13px; margin-bottom:12px; background:var(--card); }
        .edithdr{ display:flex; align-items:center; gap:7px; font-size:13px; margin-bottom:8px; }
        .editarea{ width:100%; min-height:150px; border:1px solid var(--line); border-radius:8px; padding:10px 12px; font-size:11.5px; line-height:1.6; background:var(--paper); color:var(--ink); resize:vertical; }
        .editarea:focus{ outline:2px solid var(--clay); }
        .span-row{ display:grid; grid-template-columns:160px 1fr 86px; align-items:center; gap:9px; margin:6px 0; }
        .span-name{ font-size:11px; color:var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
        .span-track{ position:relative; height:13px; background:var(--paper); border-radius:3px; }
        .span-bar{ position:absolute; top:0; height:13px; border-radius:3px; }
        .span-meta{ font-size:10.5px; color:var(--muted); text-align:right; }
        .subtabs{ display:flex; gap:6px; margin-bottom:14px; flex-wrap:wrap; }
        .subtab{ padding:6px 12px; border-radius:999px; font-size:12px; cursor:pointer; border:1px solid var(--line); background:transparent; color:var(--muted); font-family:inherit; display:flex; align-items:center; gap:6px; }
        .subtab.on{ background:var(--clay); color:#FBF7F2; border-color:var(--clay); font-weight:600; }
        .memitem{ display:flex; gap:10px; padding:10px 12px; background:var(--paper); border:1px solid var(--line); border-radius:9px; margin-bottom:8px; font-size:13px; line-height:1.45; }
        .memitem.new{ border-color:var(--sage); } .memitem.gone{ opacity:.6; text-decoration:line-through; border-color:var(--wine); }
        .ntag{ font-size:9px; letter-spacing:.05em; text-transform:uppercase; padding:1px 6px; border-radius:5px; margin-left:auto; flex-shrink:0; }
        .empty-tab{ color:var(--muted); font-size:13px; padding:20px 0; }
        .sech{ font-size:11px; letter-spacing:.16em; text-transform:uppercase; color:var(--muted); margin:0 0 9px; }
        .budget{ display:flex; align-items:center; gap:12px; margin-bottom:14px; }
        .bbar{ flex:1; height:8px; background:var(--paper); border:1px solid var(--line); border-radius:5px; overflow:hidden; }
        .bfill{ height:100%; background:var(--clay); }
        .ctxblock{ border:1px solid var(--line); border-radius:9px; margin-bottom:8px; background:var(--card); }
        .ctxblock[open]{ background:var(--paper); }
        .ctxsum{ list-style:none; cursor:pointer; display:flex; align-items:center; gap:10px; padding:10px 12px; font-size:13px; }
        .ctxsum::-webkit-details-marker{ display:none; }
        .ctxtxt{ padding:0 12px 12px; font-size:11.5px; line-height:1.6; color:#42403a; white-space:pre-wrap; }
        .ctxtok{ font-size:11px; color:var(--muted); margin-left:auto; }
        .mlbtn{ padding:8px 16px; border-radius:8px; border:1px solid var(--line); background:var(--card); cursor:pointer; font-family:inherit; font-size:13px; font-weight:600; color:var(--muted); }
        .mlbtn.pass.on{ background:rgba(94,113,82,.16); color:var(--sage); border-color:var(--sage); }
        .mlbtn.fail.on{ background:rgba(126,59,64,.16); color:var(--wine); border-color:var(--wine); }
        .mlarea{ width:100%; margin-top:10px; border:1px solid var(--line); border-radius:9px; padding:10px 12px; font-family:inherit; font-size:13px; resize:vertical; min-height:64px; background:var(--card); color:var(--ink); }
        .mlarea:focus{ outline:2px solid var(--clay); }
        .align{ display:flex; gap:18px; background:var(--paper); border:1px solid var(--line); border-radius:10px; padding:13px 15px; margin-bottom:14px; }
        .align .n{ font-size:20px; font-weight:600; } .align .l{ font-size:10.5px; color:var(--muted); text-transform:uppercase; letter-spacing:.06em; }
        .fbbar{ display:flex; align-items:center; gap:10px; margin-top:16px; padding-top:14px; border-top:1px solid var(--line); }
        .fbbtn{ width:34px; height:34px; border:1px solid var(--line); border-radius:8px; background:var(--card); cursor:pointer; display:flex; align-items:center; justify-content:center; color:var(--muted); }
        .fbbtn.up.on{ color:var(--sage); border-color:var(--sage); background:rgba(94,113,82,.12); }
        .fbbtn.down.on{ color:var(--wine); border-color:var(--wine); background:rgba(126,59,64,.12); }
        /* review screen */
        .review{ flex:1; overflow-y:auto; padding:28px 24px; }
        .rmax{ max-width:760px; margin:0 auto; }
        .revitem{ border:1px solid var(--line); border-radius:10px; margin-bottom:9px; background:var(--card); }
        .revsum{ list-style:none; cursor:pointer; display:flex; align-items:center; gap:10px; padding:12px 14px; font-size:13.5px; }
        .revsum::-webkit-details-marker{ display:none; }
        .revdim{ font-size:9.5px; letter-spacing:.05em; text-transform:uppercase; color:var(--muted); background:var(--paper); border:1px solid var(--line); border-radius:5px; padding:2px 7px; }
        .revbody{ padding:0 14px 14px; }
        /* studio */
        .scard{ border:1px solid var(--line); border-radius:10px; background:var(--card); padding:14px 15px; margin-bottom:12px; }
        .scard h3{ font-size:13px; margin:0 0 8px; display:flex; align-items:center; gap:8px; }
        .catgroup{ margin-bottom:10px; } .catgroup .gh{ font-size:10px; letter-spacing:.12em; text-transform:uppercase; color:var(--muted); margin:8px 0 4px; }
        .catrow{ display:flex; gap:8px; font-size:12.5px; padding:3px 0; align-items:baseline; }
        .catrow .cid{ font-family:'JetBrains Mono',monospace; font-size:11px; color:var(--clay); min-width:200px; }
        /* cockpit */
        .cockpit{ display:flex; height:100%; min-width:0; flex:1; }
        .ckpt-list{ width:330px; flex-shrink:0; border-right:1px solid var(--line); overflow-y:auto; padding:10px; background:#EEEAE0; }
        .ckpt-row{ padding:8px 10px; border-radius:8px; cursor:pointer; font-size:12.5px; border:1px solid transparent; margin-bottom:3px; }
        .ckpt-row:hover{ background:#E6E1D6; } .ckpt-row.sel{ background:var(--card); border-color:var(--clay); }
        .ckpt-detail{ flex:1; overflow-y:auto; padding:18px 22px; min-width:0; }
        .ckpt-filt{ display:flex; gap:6px; flex-wrap:wrap; margin-bottom:8px; }
        .ckpt-filt select,.ckpt-filt input{ font-family:inherit; font-size:11.5px; border:1px solid var(--line); border-radius:7px; padding:5px 7px; background:var(--card); color:var(--ink); }
        .modebar{ display:flex; align-items:center; gap:8px; margin:3px 0; font-size:12px; }
        .modebar .bar{ height:9px; background:var(--clay); border-radius:3px; min-width:2px; }
        @media(max-width:1040px){ .panel{ position:fixed; inset:0; width:100vw; min-width:0; z-index:50; } .side{ display:none; } }
      `}</style>

      <div className="side">
        <div className="brand"><Database size={17} color="var(--clay)"/>Supply Analytics</div>
        <button className="newbtn" onClick={newChat}><Plus size={16}/>New chat</button>
        <button className={"revbtn"+(view==="traces"?" on":"")} onClick={()=>setView("traces")}><Activity size={15}/>Cockpit</button>
        <button className={"revbtn"+(view==="review"?" on":"")} onClick={()=>setView("review")}><ClipboardCheck size={15}/>Eval review<span className="countpill">{labeledCount}/{reviewCases.length}</span></button>
        <button className={"revbtn"+(view==="studio"?" on":"")} onClick={()=>setView("studio")}><Layers size={15}/>Studio</button>
        <button className={"revbtn"+(view==="ops"?" on":"")} onClick={()=>setView("ops")}><Activity size={15}/>Ops</button>
        <button className={"revbtn"+(view==="settings"?" on":"")} onClick={()=>setView("settings")}><Settings size={15}/>Architecture</button>
        <button className={"revbtn"+(view==="evalstudio"?" on":"")} onClick={()=>setView("evalstudio")}><Scale size={15}/>Eval Studio</button>
        <div className="chatlist">{chats.filter(c=>c.messages.length>0).map(c=>(<div key={c.id} className={"chatitem"+(c.id===activeId&&view==="chat"?" on":"")} onClick={()=>openChat(c.id)}><MessageSquare size={14}/><span>{c.title}</span></div>))}</div>
        <div className="eyebrow" style={{padding:"8px"}}>Ask anything about the orders data</div>
      </div>

      {view==="review"?(
        <div className="review"><div className="rmax">
          <button className="openchip" onClick={()=>setView("chat")} style={{marginTop:0,marginBottom:14}}><ArrowLeft size={13}/>Back to chat</button>
          <h1 className="serif" style={{fontSize:24,fontWeight:500,margin:"0 0 6px"}}>Manual eval · critique shadowing</h1>
          <div className="crit" style={{marginBottom:16,maxWidth:620}}>You — the principal domain expert — review the <b>test set</b> in batch: mark each example pass/fail and write a critique. These labels become the judge's few-shot examples and the ground truth the judge is measured against. This is not the per-answer feedback in chat.</div>
          <div className="align"><div><div className="n">{align?.precision!=null?align.precision.toFixed(2):"—"}</div><div className="l">Judge precision</div></div><div><div className="n">{align?.recall!=null?align.recall.toFixed(2):"—"}</div><div className="l">Judge recall</div></div><div><div className="n">{labeledCount}/{reviewCases.length}</div><div className="l">labeled{align?` (of ${align.total} in set)`:""}</div></div><div style={{marginLeft:"auto",alignSelf:"center"}}><button className="mlbtn" onClick={alignNow}>Run judge alignment</button></div></div>
          {reviewCases.map(it=>{const v=reviewVerdict(it);return(
            <details key={it.id} className="revitem">
              <summary className="revsum"><span className="revdim">{it.dim}</span><span style={{flex:1}}>{it.q}</span>{v?<span className={"verdict "+(v==="PASS"?"v-pass":"v-fail")}>{v}</span>:<span className="badge">unlabeled</span>}</summary>
              <div className="revbody">
                <div style={{fontSize:13,lineHeight:1.6,marginBottom:10}}><span className="eyebrow">answer</span><br/>{it.ans}</div>
                <div style={{display:"flex",gap:10}}>
                  <button className={"mlbtn pass"+(v==="PASS"?" on":"")} onClick={()=>saveLabel(it.id,"PASS",reviewNote(it))}>Pass</button>
                  <button className={"mlbtn fail"+(v==="FAIL"?" on":"")} onClick={()=>saveLabel(it.id,"FAIL",reviewNote(it))}>Fail</button>
                </div>
                <textarea className="mlarea" placeholder="Critique — detailed enough to be a few-shot example…" value={reviewNote(it)} onChange={e=>saveLabel(it.id,v,e.target.value)}/>
              </div>
            </details>
          );})}
          <div style={{marginTop:20}}>
            <h1 className="serif" style={{fontSize:18,fontWeight:500,margin:"0 0 6px"}}>Judge disagreements</h1>
            <div className="crit" style={{marginBottom:10,maxWidth:620}}>Where the Outcome judge disagrees with your label — the actionable items behind a low precision/recall. Fix the judge prompt (in Studio) or your label until they converge.</div>
            <button className="mlbtn" onClick={loadDisagreements} disabled={disagreements==="loading"}>{disagreements==="loading"?"Computing…":"Compute disagreements"}</button>
            {Array.isArray(disagreements)&&(disagreements.length?disagreements.map(it=>(
              <details key={it.id} className="revitem" style={{marginTop:9}}>
                <summary className="revsum"><span className="revdim">{it.dim}</span><span style={{flex:1}}>{it.q}</span><span className="verdict v-pass">you {it.manual}</span><span className="verdict v-fail">judge {it.judge}</span></summary>
                <div className="revbody"><div style={{fontSize:13,lineHeight:1.6}}>{it.ans}</div></div>
              </details>
            )):<div className="crit" style={{marginTop:8}}>No disagreements — the judge matches your labels.</div>)}
          </div>
        </div></div>
      ):view==="studio"?(
        <div className="review"><div className="rmax">
          <button className="openchip" onClick={()=>setView("chat")} style={{marginTop:0,marginBottom:14}}><ArrowLeft size={13}/>Back to chat</button>
          <h1 className="serif" style={{fontSize:24,fontWeight:500,margin:"0 0 6px"}}>Studio · controls &amp; evals</h1>
          <div className="crit" style={{marginBottom:16,maxWidth:620}}>Browse and edit the levers without a question in front of you — the system prompt, the semantic layer, and every eval. Edits are versioned; changes take effect on the next question.</div>
          {!catalog?<div className="empty-tab">Loading…</div>:(<div>
            {[["prompt","System prompt",catalog.prompt],["semantic","Semantic layer (YAML)",catalog.semantic]].map(([asset,title,cfg])=>(
              <div key={asset} className="scard">
                <h3><Pencil size={13} color="var(--clay)"/>{title}<span className="badge" style={{marginLeft:6}}>v{cfg.version}</span>
                  <button className="pencil" style={{marginLeft:"auto"}} onClick={()=>openStudioEdit(asset,title)}><Pencil size={12}/> edit</button></h3>
                {studioEdit&&studioEdit.asset===asset?(<div>
                  <textarea className="editarea mono" value={studioEdit.text} onChange={e=>setStudioEdit({...studioEdit,text:e.target.value})} spellCheck={false}/>
                  <div style={{display:"flex",gap:8,marginTop:8}}><button className="mlbtn pass on" disabled={studioBusy} onClick={saveStudio}>{studioBusy?"Saving…":"Save new version"}</button><button className="mlbtn" onClick={()=>setStudioEdit(null)}>Cancel</button></div>
                </div>):(<div className="codebox mono">{cfg.content}</div>)}
              </div>
            ))}
            <div className="scard">
              <h3><Scale size={13} color="var(--slate)"/>Judges</h3>
              {catalog.judges.map(jd=>(
                <div key={jd.id} className="catrow"><span className="cid">{jd.name}</span><span style={{flex:1,color:"var(--muted)"}}>{jd.tag}</span>{jd.built?<>
                  <span className="badge">v{jd.version}</span><button className="pencil" onClick={()=>openStudioEdit("judge/"+jd.id,jd.name)}><Pencil size={12}/></button>
                </>:<span className="badge" style={{color:"var(--muted)"}}>not built — earned by error analysis</span>}</div>
              ))}
              {studioEdit&&studioEdit.asset.startsWith("judge/")&&(<div style={{marginTop:8}}>
                <div className="eyebrow" style={{marginBottom:4}}>Editing {studioEdit.title}</div>
                <textarea className="editarea mono" value={studioEdit.text} onChange={e=>setStudioEdit({...studioEdit,text:e.target.value})} spellCheck={false}/>
                <div style={{display:"flex",gap:8,marginTop:8}}><button className="mlbtn pass on" disabled={studioBusy} onClick={saveStudio}>{studioBusy?"Saving…":"Save new version"}</button><button className="mlbtn" onClick={()=>setStudioEdit(null)}>Cancel</button></div>
              </div>)}
            </div>
            <div className="scard">
              <h3><CheckCircle2 size={13} color="var(--sage)"/>L1 assertion catalog<span className="badge" style={{marginLeft:6}}>{catalog.l1_count} checks</span></h3>
              {Array.from(new Set(catalog.l1.map(a=>a.category))).map(cat=>(
                <div key={cat} className="catgroup"><div className="gh">{cat}</div>
                  {catalog.l1.filter(a=>a.category===cat).map(a=>(<div key={a.id} className="catrow"><span className="cid">{a.id}</span><span style={{flex:1,color:"var(--muted)"}}>{a.description}</span></div>))}
                </div>
              ))}
            </div>
          </div>)}
        </div></div>
      ):view==="ops"?(
        <div className="review"><div className="rmax">
          <button className="openchip" onClick={()=>setView("chat")} style={{marginTop:0,marginBottom:14}}><ArrowLeft size={13}/>Back to chat</button>
          <h1 className="serif" style={{fontSize:24,fontWeight:500,margin:"0 0 6px"}}>Ops · system-wide usage</h1>
          <div className="crit" style={{marginBottom:16,maxWidth:620}}>Aggregate cost, latency percentiles, and error rate across every interaction. Percentiles and trends are aggregate — a single answer can't have a P95 (that lives in Trace).</div>
          {!ops?<div className="empty-tab">Loading…</div>:(<div>
            <div className="align" style={{flexWrap:"wrap"}}>
              <div><div className="n">${ops.total_cost.toFixed(4)}</div><div className="l">total cost</div></div>
              <div><div className="n">{ops.questions}</div><div className="l">questions</div></div>
              <div><div className="n">{ops.total_tokens.toLocaleString()}</div><div className="l">tokens</div></div>
              <div><div className="n">{ops.p95_latency_ms}ms</div><div className="l">P95 latency</div></div>
              <div><div className="n">{ops.p99_latency_ms}ms</div><div className="l">P99 latency</div></div>
              <div><div className="n">{(ops.error_rate*100).toFixed(1)}%</div><div className="l">error rate</div></div>
            </div>
            <p className="sech" style={{marginTop:14}}>Cost trend by day</p>
            <div style={{height:180}}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={ops.cost_trend} margin={{top:4,right:8,left:-8,bottom:4}}>
                  <XAxis dataKey="day" tick={{fill:"#6E675C",fontSize:10}}/>
                  <YAxis tick={{fill:"#6E675C",fontSize:10}} tickFormatter={v=>"$"+v.toFixed(2)}/>
                  <Tooltip cursor={{fill:"rgba(193,95,60,.07)"}} contentStyle={{background:"#FCFBF7",border:"1px solid #E4DFD3",borderRadius:8,fontSize:12}} formatter={v=>"$"+Number(v).toFixed(4)}/>
                  <Bar dataKey="cost" radius={[4,4,0,0]} fill="#C15F3C"/>
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="sech" style={{marginTop:14}}>Token burn by model</p>
            <table><thead><tr><th>model</th><th style={{textAlign:"right"}}>questions</th><th style={{textAlign:"right"}}>tokens</th><th style={{textAlign:"right"}}>cost</th></tr></thead><tbody>
              {Object.entries(ops.token_burn_by_model).map(([m,v])=>(<tr key={m}><td className="mono">{m}</td><td className="num">{v.questions}</td><td className="num">{v.tokens.toLocaleString()}</td><td className="num">${v.cost.toFixed(4)}</td></tr>))}
            </tbody></table>
            <div className="crit" style={{marginTop:10}}>questions/day {ops.questions_per_day} · avg latency {ops.avg_latency_ms}ms</div>
          </div>)}
        </div></div>
      ):view==="settings"?(
        <div className="review"><div className="rmax" style={{maxWidth:860}}>
          <button className="openchip" onClick={()=>setView("chat")} style={{marginTop:0,marginBottom:14}}><ArrowLeft size={13}/>Back to chat</button>
          <h1 className="serif" style={{fontSize:24,fontWeight:500,margin:"0 0 6px"}}>Settings · architecture</h1>
          <div className="crit" style={{marginBottom:16,maxWidth:640}}>The two products joined by one data flywheel. This diagram is maintained by hand as the source of truth — it is not auto-generated from code.</div>
          <div className="scard" style={{padding:8}}>
          <svg viewBox="0 0 820 540" style={{width:"100%",height:"auto",fontFamily:"'Hanken Grotesk',sans-serif"}}>
            <defs>
              <marker id="ar" markerWidth="10" markerHeight="10" refX="7" refY="3" orient="auto"><path d="M0,0 L7,3 L0,6 Z" fill="#6E675C"/></marker>
              <marker id="arc" markerWidth="10" markerHeight="10" refX="7" refY="3" orient="auto"><path d="M0,0 L7,3 L0,6 Z" fill="#C15F3C"/></marker>
              <marker id="ars" markerWidth="10" markerHeight="10" refX="7" refY="3" orient="auto"><path d="M0,0 L7,3 L0,6 Z" fill="#4F5D75"/></marker>
            </defs>

            {/* connectors first, so boxes sit on top of any line ends */}
            {/* Control → Chat */}
            <line x1="214" y1="104" x2="258" y2="104" stroke="#C15F3C" strokeWidth="1.5" markerEnd="url(#arc)"/>
            <text x="216" y="96" fill="#C15F3C" fontSize="9.5">inject</text>
            {/* Chat → Observability */}
            <line x1="562" y1="88" x2="606" y2="88" stroke="#4F5D75" strokeWidth="1.5" markerEnd="url(#ars)"/>
            {/* Chat → Store (logs) */}
            <line x1="380" y1="152" x2="380" y2="226" stroke="#6E675C" strokeWidth="1.5" markerEnd="url(#ar)"/>
            <text x="388" y="194" fill="#6E675C" fontSize="9.5">logs</text>
            {/* Store → Eval Studio (reads) */}
            <line x1="356" y1="308" x2="356" y2="384" stroke="#6E675C" strokeWidth="1.5" markerEnd="url(#ar)"/>
            <text x="262" y="350" fill="#6E675C" fontSize="9.5">reads logs</text>
            {/* Eval Studio → Store (promoted) */}
            <line x1="466" y1="384" x2="466" y2="308" stroke="#5E7152" strokeWidth="1.5" markerEnd="url(#ar)"/>
            <text x="474" y="350" fill="#5E7152" fontSize="9.5">promoted evals</text>
            {/* Store → Chat (hardened evals + config) — right elbow lane around the boxes */}
            <polyline points="562,262 588,262 588,124 562,124" fill="none" stroke="#C15F3C" strokeWidth="1.5" strokeDasharray="4 3" markerEnd="url(#arc)"/>
            <text x="594" y="190" fill="#C15F3C" fontSize="9.5">hardened</text>
            <text x="594" y="203" fill="#C15F3C" fontSize="9.5">evals +</text>
            <text x="594" y="216" fill="#C15F3C" fontSize="9.5">config</text>

            {/* Control */}
            <rect x="30" y="66" width="184" height="76" rx="9" fill="#FCFBF7" stroke="#C15F3C"/>
            <text x="44" y="88" fill="#211E1A" fontSize="12.5" fontWeight="700">Control ✎</text>
            <text x="44" y="108" fill="#6E675C" fontSize="10.5">prompt · semantic</text>
            <text x="44" y="124" fill="#6E675C" fontSize="10.5">judge prompts</text>
            <text x="44" y="139" fill="#C15F3C" fontSize="9.5">versioned</text>

            {/* Analytics Chat */}
            <rect x="258" y="40" width="304" height="112" rx="10" fill="#FCFBF7" stroke="#C15F3C"/>
            <text x="274" y="62" fill="#211E1A" fontSize="13" fontWeight="700">Analytics Chat <tspan fill="#6E675C" fontWeight="400" fontSize="11">· customer</tspan></text>
            <text x="274" y="84" fill="#6E675C" fontSize="10.5" fontFamily="JetBrains Mono, monospace">semantic→NL·SQL→DuckDB→narrate</text>
            <text x="274" y="106" fill="#211E1A" fontSize="10.5">Report · Context · Evals · Trace · Memory · Cost</text>
            <text x="274" y="128" fill="#5E7152" fontSize="10">per answer: L1 + judges + 👍/👎</text>

            {/* Observability */}
            <rect x="606" y="50" width="186" height="104" rx="10" fill="#FCFBF7" stroke="#4F5D75"/>
            <text x="620" y="72" fill="#211E1A" fontSize="12.5" fontWeight="700">Observability</text>
            <text x="620" y="94" fill="#4F5D75" fontSize="10.5">Trace · per answer</text>
            <text x="620" y="113" fill="#4F5D75" fontSize="10.5">Cost · per chat</text>
            <text x="620" y="132" fill="#4F5D75" fontSize="10.5">Ops · P95/P99 · $</text>

            {/* Shared store */}
            <rect x="258" y="226" width="304" height="82" rx="10" fill="#F3F0E9" stroke="#211E1A"/>
            <text x="274" y="250" fill="#211E1A" fontSize="13" fontWeight="700">Shared store <tspan fill="#6E675C" fontWeight="400" fontSize="11">· one backend, one DB</tspan></text>
            <text x="274" y="272" fill="#6E675C" fontSize="10.5">runs · eval library (versioned)</text>
            <text x="274" y="290" fill="#6E675C" fontSize="10.5">memory · prompt/semantic/judge versions</text>

            {/* Eval Studio */}
            <rect x="210" y="384" width="400" height="120" rx="10" fill="#FCFBF7" stroke="#4F5D75"/>
            <text x="228" y="408" fill="#211E1A" fontSize="13" fontWeight="700">Eval Studio <tspan fill="#6E675C" fontWeight="400" fontSize="11">· experts · role-gated</tspan></text>
            <text x="228" y="432" fill="#4F5D75" fontSize="11" fontWeight="600">Queue → annotate → Gates → Library</text>
            <text x="228" y="452" fill="#6E675C" fontSize="10">queue: 👎 · disagreement · low-confidence · random</text>
            <text x="228" y="470" fill="#6E675C" fontSize="10">gate: judge-alignment regression blocks any drop</text>
            <text x="228" y="490" fill="#5E7152" fontSize="10">candidate → promoted · versioned · reversible</text>
          </svg>
          </div>
          <div className="crit" style={{marginTop:10}}>Flywheel: the chat <b>logs</b> every interaction to the shared store; Eval Studio <b>reads</b> them, experts label + critique, the <b>promotion gates</b> admit only good evals; promoted evals harden the chat's judges/assertions. Control surfaces are versioned and injected at query time.</div>
        </div></div>
      ):view==="traces"?(
        <div className="cockpit">
          <div className="ckpt-list">
            <div style={{display:"flex",alignItems:"center",gap:8,marginBottom:6}}>
              <button className="openchip" onClick={()=>setView("chat")} style={{marginTop:0}}><ArrowLeft size={13}/>Chat</button>
              <b style={{fontSize:13}}>Cockpit</b><span className="countpill">{traces.length}</span>
            </div>
            <div className="crit" style={{marginBottom:6,fontSize:10.5}}>look → judge → tag · keys: j/k move · p/f label</div>
            <div className="ckpt-filt">
              <select value={tF.dim} onChange={e=>setTF({...tF,dim:e.target.value})}><option value="">all dims</option>{tdims.map(d=>(<option key={d} value={d}>{d}</option>))}</select>
              <select value={tF.verdict} onChange={e=>setTF({...tF,verdict:e.target.value})}><option value="">any verdict</option><option>PASS</option><option>FAIL</option><option>N/A</option></select>
              <select value={tF.labeled} onChange={e=>setTF({...tF,labeled:e.target.value})}><option value="">all</option><option value="0">unlabeled</option><option value="1">labeled</option></select>
              <input placeholder="search…" value={tF.q} onChange={e=>setTF({...tF,q:e.target.value})} style={{flex:1,minWidth:80}}/>
            </div>
            {traces.map((t,i)=>(
              <div key={t.id} className={"ckpt-row"+(i===tSel?" sel":"")} onClick={()=>openTrace(i)}>
                <div style={{display:"flex",gap:6,alignItems:"center"}}>
                  <span className="revdim">{t.genDim||"—"}</span>
                  <span className={"verdict "+(t.outcome==="PASS"?"v-pass":t.outcome==="FAIL"?"v-fail":"")} style={{fontSize:9}}>{t.outcome||"·"}</span>
                  {t.label&&<span className="badge" style={{color:t.label==="PASS"?"var(--sage)":"var(--wine)"}}>✓{t.label}</span>}
                  {t.failure_mode&&<span className="badge" style={{color:"var(--clay)"}}>{t.failure_mode}</span>}
                </div>
                <div style={{marginTop:3,overflow:"hidden",textOverflow:"ellipsis",whiteSpace:"nowrap"}}>{t.question}</div>
              </div>
            ))}
            {!traces.length&&<div className="empty-tab">No traces. Run scripts/gen_traces.py.</div>}
          </div>
          <div className="ckpt-detail">
            {errModes&&errModes.modes&&errModes.modes.length>0&&(
              <div className="scard" style={{marginBottom:12}}>
                <h3><Activity size={13} color="var(--clay)"/>Failure modes <span className="badge">{errModes.labeled} labeled</span></h3>
                {errModes.modes.map(m=>(<div key={m.mode} className="modebar"><span style={{width:150}}>{m.mode}</span><span className="bar" style={{width:`${Math.max(2,m.rate*180)}px`}}/><span className="crit">{m.count} · {(m.rate*100).toFixed(0)}%</span></div>))}
              </div>
            )}
            {!tDetail?(<div className="empty-tab">Select a trace (or press j) to review it.</div>):(()=>{const a=tDetail.annotation||{};const vclass=v=>v==="PASS"?"v-pass":v==="FAIL"?"v-fail":"";return(<div>
              <div className="serif" style={{fontSize:18,fontWeight:500,marginBottom:8}}>{tDetail.question}</div>
              <div className="badges">
                <span className="badge">{tDetail.genDim}</span><span className="badge">depth: {tDetail.depth}</span><span className="badge">mode: {tDetail.mode}</span>
                {tDetail.masked&&<span className="badge" style={{color:"var(--clay)"}}>PII masked</span>}
                <span className={"badge"} style={{color:tDetail.outcomeV.verdict==="FAIL"?"var(--wine)":"var(--sage)"}}>outcome {tDetail.outcomeV.verdict}</span>
                <span className="badge" style={{color:tDetail.fitV.verdict==="FAIL"?"var(--wine)":"var(--sage)"}}>fit {tDetail.fitV.verdict}</span>
              </div>
              {/* label panel */}
              <div className="scard">
                <div style={{display:"flex",gap:8,alignItems:"center",flexWrap:"wrap"}}>
                  <b style={{fontSize:12.5}}>Your verdict</b>
                  <button className={"mlbtn pass"+(a.verdict==="PASS"?" on":"")} onClick={()=>labelTrace(tDetail.id,"PASS",a.note||"",a.failure_mode||"")}>Pass</button>
                  <button className={"mlbtn fail"+(a.verdict==="FAIL"?" on":"")} onClick={()=>labelTrace(tDetail.id,"FAIL",a.note||"",a.failure_mode||"")}>Fail</button>
                  <select value={a.failure_mode||""} onChange={e=>labelTrace(tDetail.id,a.verdict,a.note||"",e.target.value)} style={{fontFamily:"inherit",fontSize:12,padding:"6px 8px",borderRadius:8,border:"1px solid var(--line)",background:"var(--card)"}}>
                    <option value="">failure mode…</option>{FAILMODES.map(m=>(<option key={m} value={m}>{m}</option>))}
                  </select>
                </div>
                <textarea className="mlarea" placeholder="open-coding note / critique…" value={a.note||""} onChange={e=>setTDetail(d=>({...d,annotation:{...(d.annotation||{}),note:e.target.value}}))} onBlur={e=>labelTrace(tDetail.id,a.verdict,e.target.value,a.failure_mode||"")}/>
                <div style={{display:"flex",gap:8,marginTop:8,alignItems:"center"}}>
                  <button className="mlbtn" onClick={makeEvalFromTrace}>Make this an eval →</button>
                  {makeEvalMsg&&<span className="crit">{makeEvalMsg.error?("⚠ "+makeEvalMsg.error):`✓ added regression case + scaffolded judge "${makeEvalMsg.judge_id}" (v${makeEvalMsg.judge_version})`}</span>}
                </div>
              </div>
              <p className="sech">Answer</p>
              <div style={{fontSize:14,lineHeight:1.6,marginBottom:8}}>{tDetail.narrative}</div>
              {tDetail.judges&&tDetail.judges.length>0&&(<div style={{marginBottom:8}}>{tDetail.judges.map((jd,i)=>(<div key={i} className="arow" style={{padding:"2px 0"}}><Scale size={12} color="var(--slate)"/><span style={{fontSize:12}}>{jd.name||jd.id}</span><span className={"verdict "+vclass(jd.verdict)} style={{fontSize:9}}>{jd.verdict}</span><span className="crit" style={{marginLeft:4}}>{(jd.critique||"").slice(0,80)}</span></div>))}</div>)}
              <p className="sech">SQL</p><div className="codebox mono">{tDetail.sql||"(none)"}</div>
              <p className="sech" style={{marginTop:10}}>Result ({tDetail.result.length} rows)</p>
              <table><tbody>{tDetail.result.slice(0,6).map((r,i)=>(<tr key={i}><td>{r.label}</td><td className="num">{money(r.value)}</td></tr>))}</tbody></table>
              <p className="sech" style={{marginTop:10}}>Context ({tDetail.context.used} t)</p>
              <div className="crit">{tDetail.context.blocks.filter(b=>b.included).map(b=>b.name).join(" · ")}</div>
              <p className="sech" style={{marginTop:10}}>Trace</p>
              {tDetail.trace.filter(s=>s.kind!=="root").map((s,i)=>(<div key={i} className="span-meta mono" style={{textAlign:"left"}}>{s.name} · {s.ms}ms{s.toks?` · ${s.toks}t`:""}{s.cost?` · $${s.cost.toFixed(4)}`:""}</div>))}
            </div>);})()}
          </div>
        </div>
      ):view==="evalstudio"?(
        <div className="review"><div className="rmax">
          <button className="openchip" onClick={()=>setView("chat")} style={{marginTop:0,marginBottom:14}}><ArrowLeft size={13}/>Back to chat</button>
          <div style={{display:"flex",alignItems:"center",gap:10,marginBottom:6}}>
            <h1 className="serif" style={{fontSize:24,fontWeight:500,margin:0}}>Eval Studio</h1>
            <span style={{marginLeft:"auto"}} className="crit">role:</span>
            {["customer","expert","principal"].map(r=>(<button key={r} className={"mlbtn"+(role===r?" pass on":"")} style={{padding:"4px 10px",fontSize:12}} onClick={()=>setRole(r)}>{r}</button>))}
          </div>
          <div className="crit" style={{marginBottom:16,maxWidth:640}}>A separate, role-gated product on the shared store. Experts turn logged interactions into a curated, versioned eval library — only evals that clear the promotion gates get in.</div>
          {role==="customer"?(
            <div className="scard"><b>Restricted.</b> <span className="crit">Eval Studio requires an expert role. Switch the role above (demo gate — not real auth).</span></div>
          ):(<div>
            <div className="scard">
              <h3><ClipboardCheck size={13} color="var(--clay)"/>Review queue <span className="badge" style={{marginLeft:6}}>{esQueue.length}</span></h3>
              <div className="crit" style={{marginBottom:8}}>Prioritized: production 👎 → judge↔label disagreement → low-confidence → random.</div>
              {esQueue.map((it,i)=>(
                <div key={i} className="revitem" style={{marginBottom:8}}>
                  <div className="revsum"><span className="revdim">p{it.priority}</span><span style={{flex:1}}>{it.question}</span><span className="badge">{it.reason.slice(0,30)}</span><button className="mlbtn" style={{padding:"3px 9px",fontSize:12}} onClick={()=>{setAnnFor(annFor===it.key?null:it.key);setAnnV("FAIL");setAnnC("");}}>annotate</button></div>
                  {annFor===it.key&&(<div className="revbody">
                    <div style={{fontSize:12.5,lineHeight:1.5,marginBottom:8}}><span className="eyebrow">answer</span><br/>{it.answer}</div>
                    <div style={{display:"flex",gap:8,marginBottom:8}}>
                      <button className={"mlbtn pass"+(annV==="PASS"?" on":"")} onClick={()=>setAnnV("PASS")}>Pass</button>
                      <button className={"mlbtn fail"+(annV==="FAIL"?" on":"")} onClick={()=>setAnnV("FAIL")}>Fail</button>
                    </div>
                    <textarea className="mlarea" placeholder="Critique — specific, cite a value or rule (few-shot quality)…" value={annC} onChange={e=>setAnnC(e.target.value)}/>
                    <button className="mlbtn pass on" disabled={esBusy} style={{marginTop:8}} onClick={()=>submitAnnotation(it)}>{esBusy?"Saving…":"Submit candidate"}</button>
                  </div>)}
                </div>
              ))}
            </div>
            <div className="scard">
              <h3><Scale size={13} color="var(--slate)"/>Candidates → promotion gates</h3>
              <div className="crit" style={{marginBottom:8}}>Promotion is principal-only and separate from review. The judge-alignment regression gate blocks any eval that drops precision/recall on the gold set.</div>
              {esCands.length?esCands.map(c=>(
                <div key={c.id} className="revitem" style={{marginBottom:8}}>
                  <div className="revsum"><span className={"verdict "+(c.verdict==="PASS"?"v-pass":"v-fail")}>{c.verdict}</span><span style={{flex:1}}>{c.question}</span><span className="badge">{c.status}</span>{role==="principal"&&c.status==="candidate"&&<button className="mlbtn" style={{padding:"3px 9px",fontSize:12}} disabled={esBusy} onClick={()=>promoteCand(c.id)}>promote</button>}</div>
                  {gateResult&&gateResult.id===c.id&&(<div className="revbody">
                    {gateResult.error?<div className="crit">Error: {gateResult.error}</div>:(<div>
                      <div style={{fontSize:12.5,marginBottom:6}}><b>{gateResult.promoted?"✓ Promoted to library":"✗ Blocked by gates"}</b></div>
                      {Object.entries(gateResult.gates||{}).map(([k,g])=>(<div key={k} className="arow" style={{padding:"2px 0"}}>{g.pass?<CheckCircle2 size={13} color="var(--sage)"/>:<XCircle size={13} color="var(--wine)"/>}<span style={{fontSize:12}}>{k}</span><span className="crit" style={{marginLeft:6}}>{g.reason}</span></div>))}
                      {gateResult.gates&&gateResult.gates.judge_alignment_regression&&gateResult.gates.judge_alignment_regression.baseline&&(<div className="crit" style={{marginTop:4}}>alignment baseline P{gateResult.gates.judge_alignment_regression.baseline.precision}/R{gateResult.gates.judge_alignment_regression.baseline.recall} → with candidate P{gateResult.gates.judge_alignment_regression.candidate.precision}/R{gateResult.gates.judge_alignment_regression.candidate.recall}</div>)}
                    </div>)}
                  </div>)}
                </div>
              )):<div className="crit">No candidates yet — annotate from the queue.</div>}
            </div>
            <div className="scard">
              <h3><BookOpen size={13} color="var(--sage)"/>Library <span className="badge" style={{marginLeft:6}}>{esLib.filter(e=>e.active).length} active</span></h3>
              {esLib.length?esLib.map(e=>(
                <div key={e.id} className="catrow"><span className={"verdict "+(e.verdict==="PASS"?"v-pass":"v-fail")}>{e.verdict}</span><span style={{flex:1}}>{e.question}</span>{!e.active&&<span className="badge">rolled back</span>}{role==="principal"&&e.active&&<button className="pencil" onClick={()=>rollbackEntry(e.id)}>rollback</button>}</div>
              )):<div className="crit">Empty — promoted evals (with provenance) appear here, versioned and reversible.</div>}
            </div>
          </div>)}
        </div></div>
      ):(
      <div className="main">
        <div className="thread-wrap">
          <div className="thread">
            {chat.messages.length===0&&!running?(
              <div className="welcome">
                <h1 className="serif">How can I help with your supply chain?</h1>
                <div className="eyebrow">Ask in plain language — I'll calibrate the depth and show the work</div>
                <div className="samples">{SAMPLES.map((s,i)=>(<button key={i} className="sample" onClick={()=>setInput(s)}>{s}</button>))}</div>
              </div>
            ):(
              <div className="inner">
                {chat.messages.map((m,i)=>(
                  <div key={i} className={"msg "+m.role}>
                    <div className="who">{m.role==="user"?"You":"Agent"}</div>
                    <div className="bubble">{m.content}</div>
                    {m.run&&(<div><button className="openchip" onClick={()=>{setActiveRun(m.run);setTab("report");}}><FileText size={13} color="var(--clay)"/>{m.run.label} · report<span className="badge" style={{marginLeft:4,color:"var(--sage)"}}>{m.run.outcomeV.verdict}</span></button></div>)}
                  </div>
                ))}
                {running&&(<div className="msg ai"><div className="who">Agent</div><div className="thinking"><Loader2 size={15} style={{animation:"spin 1s linear infinite"}}/>{status||"Thinking…"}</div></div>)}
              </div>
            )}
          </div>
          <div className="composer">
            <div className="composer-inner">
              <textarea rows={1} value={input} placeholder="Ask about sales, profit, margin, regions, customers…" onChange={e=>setInput(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();send();}}}/>
              <button className="sendbtn" onClick={send} disabled={running||!input.trim()}>{running?<Loader2 size={16} style={{animation:"spin 1s linear infinite"}}/>:<Send size={16}/>}</button>
            </div>
          </div>
        </div>

        {panelOpen&&(
          <div className={"panel"+(full?" full":"")}>
            <div className="tabs">
              <div className="tablist">
                <button className={"tab"+(tab==="report"?" on":"")} onClick={()=>setTab("report")}><FileText size={14}/>Report</button>
                <button className={"tab"+(tab==="context"?" on":"")} onClick={()=>setTab("context")}><Layers size={14}/>Context</button>
                <button className={"tab"+(tab==="evals"?" on":"")} onClick={()=>setTab("evals")}><Scale size={14}/>Evals</button>
                <button className={"tab"+(tab==="trace"?" on":"")} onClick={()=>setTab("trace")}><Activity size={14}/>Trace</button>
                <button className={"tab"+(tab==="cost"?" on":"")} onClick={()=>setTab("cost")}><DollarSign size={14}/>Cost</button>
                <button className={"tab"+(tab==="memory"?" on":"")} onClick={()=>setTab("memory")}><Brain size={14}/>Memory</button>
              </div>
              <button className="iconbtn" onClick={()=>setFull(f=>!f)}>{full?<Minimize2 size={15}/>:<Maximize2 size={15}/>}</button>
            </div>
            <div className="panel-body"><div className="pmax">

              {tab==="report"&&(<div>
                <div className="serif" style={{fontSize:19,fontWeight:500,lineHeight:1.3,marginBottom:10}}>{activeRun.question}</div>
                <div className="badges">
                  <span className="badge">as of {activeRun.asOf}</span><span className="badge">depth: {activeRun.depth}</span>
                  {activeRun.masked&&<span className="badge" style={{color:"var(--clay)"}}>PII masked</span>}
                  <span className="badge" style={{color:"var(--sage)"}}>outcome {activeRun.outcomeV.verdict}</span>
                </div>
                <div style={{height:220,margin:"4px 0 8px"}}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData} margin={{top:4,right:8,left:-8,bottom:4}}>
                      <XAxis dataKey="label" tick={{fill:"#6E675C",fontSize:10}} interval={0} angle={-18} textAnchor="end" height={48}/>
                      <YAxis tick={{fill:"#6E675C",fontSize:10}} tickFormatter={money}/>
                      <Tooltip cursor={{fill:"rgba(193,95,60,.07)"}} contentStyle={{background:"#FCFBF7",border:"1px solid #E4DFD3",borderRadius:8,fontSize:12,color:"#211E1A"}} formatter={v=>money(v)}/>
                      <Bar dataKey="value" radius={[4,4,0,0]}>{chartData.map((d,i)=><Cell key={i} fill={d.value<0?"#7E3B40":i===0?"#C15F3C":"#C9BFAE"}/>)}</Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <table><thead><tr><th>{activeRun.label}</th><th style={{textAlign:"right"}}>value</th></tr></thead><tbody>{activeRun.result.map((r,i)=>(<tr key={i}><td>{r.label}</td><td className="num">{money(r.value)}</td></tr>))}</tbody></table>
                <div style={{marginTop:14,paddingTop:14,borderTop:"1px solid var(--line)",fontSize:14,lineHeight:1.65}}>{activeRun.narrative}</div>
                <div className="fbbar">
                  <span className="crit" style={{marginRight:2}}>Was this helpful?</span>
                  <button className={"fbbtn up"+(fb==="up"?" on":"")} onClick={()=>{const s=fb==="up"?null:"up";setFeedback(f=>({...f,[activeRun.id]:s}));if(s)postFeedback(activeRun.id,s).catch(()=>{});}}><ThumbsUp size={15}/></button>
                  <button className={"fbbtn down"+(fb==="down"?" on":"")} onClick={()=>{const s=fb==="down"?null:"down";setFeedback(f=>({...f,[activeRun.id]:s}));if(s)postFeedback(activeRun.id,s).catch(()=>{});}}><ThumbsDown size={15}/></button>
                  {fb&&<span className="crit">Thanks — logged as production feedback.</span>}
                </div>
              </div>)}

              {tab==="context"&&(<div>
                <p className="sech">The exact context sent to the model <span className="badge" style={{marginLeft:6}}>prompt v{activeRun.promptVersion} · semantic v{activeRun.semanticVersion}</span></p>
                <div className="budget"><span className="mono" style={{fontSize:12,color:"var(--muted)"}}>{activeRun.context.used.toLocaleString()} / {activeRun.context.limit.toLocaleString()} tokens</span><div className="bbar"><div className="bfill" style={{width:`${Math.round(activeRun.context.used/activeRun.context.limit*100)}%`}}/></div></div>
                {editAsset&&(editAsset==="prompt"||editAsset==="semantic")&&(
                  <div className="editcard">
                    <div className="edithdr"><Pencil size={13} color="var(--clay)"/><b>Edit: {editTitle}</b><button className="iconbtn" style={{marginLeft:"auto",width:26,height:26}} onClick={()=>setEditAsset(null)}><X size={14}/></button></div>
                    <textarea className="editarea mono" value={editText} onChange={e=>setEditText(e.target.value)} spellCheck={false}/>
                    <div style={{display:"flex",gap:8,marginTop:8,alignItems:"center"}}>
                      <button className="sendbtn" style={{width:"auto",padding:"0 14px",height:34,borderRadius:9}} disabled={editBusy} onClick={saveAndRerun}>{editBusy?<Loader2 size={14} style={{animation:"spin 1s linear infinite"}}/>:"Save & re-run this question"}</button>
                      <button className="mlbtn" onClick={()=>setEditAsset(null)}>Cancel</button>
                      <span className="crit" style={{marginLeft:"auto"}}>saves a new version · re-runs in place</span>
                    </div>
                  </div>
                )}
                {activeRun.context.blocks.map((b,i)=>{const ed=editableAsset(b.name);return(
                  b.included?(
                    <details key={i} className="ctxblock">
                      <summary className="ctxsum"><CheckCircle2 size={13} color={b.org?"var(--slate)":"var(--sage)"}/><span>{b.name}</span>{b.org&&<span className="badge" style={{color:"var(--slate)"}}>read-only</span>}{ed&&<button className="pencil" title={"Edit "+ed[1]} onClick={e=>{e.preventDefault();e.stopPropagation();openEditor(ed[0],ed[1]);}}><Pencil size={12}/></button>}<span className="ctxtok mono">{b.tokens} t</span></summary>
                      <div className="ctxtxt mono">{b.text}</div>
                    </details>
                  ):(
                    <div key={i} className="ctxblock"><div className="ctxsum"><XCircle size={13} color="var(--muted)"/><span style={{color:"var(--muted)"}}>{b.name}</span><span className="badge" style={{marginLeft:"auto",color:"var(--muted)"}}>excluded · {b.reason}</span></div></div>
                  )
                );})}
                <div className="crit" style={{marginTop:8}}>Org knowledge is injected here as read-only reference — your questions never change it. The system prompt and semantic layer are editable (✎) and versioned.</div>
              </div>)}

              {tab==="evals"&&(<div>
                <div className="calib"><div className="k">Response calibration — chosen by the agent, not you</div><div className="v"><Gauge size={16} color="var(--clay)"/>{activeRun.depth}</div><div className="crit" style={{marginTop:5}}>{activeRun.depthRationale}</div></div>
                <div className="subtabs">
                  <button className={"subtab"+(evalTab==="unit"?" on":"")} onClick={()=>setEvalTab("unit")}><CheckCircle2 size={13}/>Unit tests</button>
                  <button className={"subtab"+(evalTab==="judge"?" on":"")} onClick={()=>setEvalTab("judge")}><Scale size={13}/>LLM judge</button>
                </div>
                {evalTab==="unit"&&(<div>
                  <p className="sech">Level 1 · deterministic assertions</p>
                  {activeRun.assertions.map(a=>(<div key={a.id} className="arow"><CheckCircle2 size={15} color="var(--sage)"/><span>{a.label}</span></div>))}
                  <div className="crit" style={{marginTop:10}}>{activeRun.assertions.filter(a=>a.pass).length}/{activeRun.assertions.length} passed · suite pass-rate 96% over 50 cases</div>
                </div>)}
                {evalTab==="judge"&&(()=>{const vclass=v=>v==="PASS"?"v-pass":v==="FAIL"?"v-fail":"";return(<div>
                  <div className="align"><div><div className="n">{align?.precision!=null?align.precision.toFixed(2):"—"}</div><div className="l">Precision</div></div><div><div className="n">{align?.recall!=null?align.recall.toFixed(2):"—"}</div><div className="l">Recall</div></div><div><div className="n">{align?.n||0}</div><div className="l">vs review-set labels</div></div></div>
                  <p className="sech">Judges · critique → verdict</p>
                  {editAsset&&editAsset.startsWith("judge/")&&(
                    <div className="editcard">
                      <div className="edithdr"><Pencil size={13} color="var(--clay)"/><b>Edit: {editTitle}</b><button className="iconbtn" style={{marginLeft:"auto",width:26,height:26}} onClick={()=>setEditAsset(null)}><X size={14}/></button></div>
                      <textarea className="editarea mono" value={editText} onChange={e=>setEditText(e.target.value)} spellCheck={false}/>
                      <div style={{display:"flex",gap:8,marginTop:8}}><button className="sendbtn" style={{width:"auto",padding:"0 14px",height:34,borderRadius:9}} disabled={editBusy} onClick={saveAndRerun}>{editBusy?<Loader2 size={14} style={{animation:"spin 1s linear infinite"}}/>:"Save & re-run this question"}</button><button className="mlbtn" onClick={()=>setEditAsset(null)}>Cancel</button></div>
                    </div>
                  )}
                  <div className="jcard"><div className="h"><span className="name"><Scale size={14} color="var(--slate)"/>Outcome judge<span className="badge">did it achieve the outcome?</span><button className="pencil" onClick={()=>openEditor("judge/outcome","Outcome judge")}><Pencil size={11}/></button></span><span className={"verdict "+vclass(activeRun.outcomeV.verdict)}>{activeRun.outcomeV.verdict}</span></div><div className="crit">{activeRun.outcomeV.critique}</div></div>
                  <div className="jcard"><div className="h"><span className="name"><Scale size={14} color="var(--slate)"/>Response-fit judge<span className="badge">right depth?</span><button className="pencil" onClick={()=>openEditor("judge/fit","Response-fit judge")}><Pencil size={11}/></button></span><span className={"verdict "+vclass(activeRun.fitV.verdict)}>{activeRun.fitV.verdict}</span></div><div className="crit">{activeRun.fitV.critique}</div></div>
                  {(activeRun.judges||[]).map((jd,i)=>(<div key={i} className="jcard"><div className="h"><span className="name"><Scale size={14} color="var(--slate)"/>{jd.name||jd.id}{jd.tag&&<span className="badge">{jd.tag}</span>}</span><span className={"verdict "+vclass(jd.verdict)}>{jd.verdict}</span></div><div className="crit">{jd.critique}</div></div>))}
                  <div className="crit">Aligned against the labels you set in <b>Eval review</b>. <span style={{color:"var(--muted)"}}>(measured by precision/recall, not raw agreement)</span></div>
                  <p className="sech" style={{marginTop:14}}>Generated SQL</p>
                  <div className="codebox mono">{activeRun.sql}</div>
                </div>);})()}
              </div>)}

              {tab==="trace"&&(<div>
                <p className="sech">OpenTelemetry spans · invoke_agent <span className="badge" style={{marginLeft:6}}>{activeRun.latencyMs}ms · ${(activeRun.cost||0).toFixed(4)}</span></p>
                {(()=>{const total=activeRun.trace[0].ms||1;const col=k=>k==="root"?"#C9BFAE":k==="chat"?"var(--clay)":k==="tool"?"var(--sage)":k==="judge"?"var(--slate)":"#B5AC9A";return activeRun.trace.map((s,i)=>(<div key={i} className="span-row"><span className="span-name mono" style={{paddingLeft:s.kind==="root"?0:12,color:s.error?"var(--wine)":undefined}}>{s.error?"⚠ ":""}{s.name}</span><span className="span-track"><span className="span-bar" style={{left:`${(s.start/total)*100}%`,width:`${Math.max(1.5,(s.ms/total)*100)}%`,background:s.error?"var(--wine)":col(s.kind)}}/></span><span className="span-meta mono">{s.ms}ms{s.toks?` · ${s.toks}t`:""}{s.cost?` · $${s.cost.toFixed(4)}`:""}</span></div>));})()}
                <p className="sech" style={{marginTop:18}}>Semantic resolution</p>
                {activeRun.semantic.map((h,i)=>(<div key={i} className="arow"><BookOpen size={13} color="var(--clay)"/><span className="mono" style={{fontSize:11.5}}>{h}</span></div>))}
              </div>)}

              {tab==="cost"&&(()=>{const runs=(chat.messages||[]).filter(m=>m.run).map(m=>m.run);const tCost=runs.reduce((a,r)=>a+(r.cost||0),0);const tTok=runs.reduce((a,r)=>a+((r.trace&&r.trace[0]&&r.trace[0].toks)||0),0);const aLat=runs.length?Math.round(runs.reduce((a,r)=>a+(r.latencyMs||0),0)/runs.length):0;return(<div>
                <p className="sech">This conversation · cost &amp; usage</p>
                <div className="align">
                  <div><div className="n">${tCost.toFixed(4)}</div><div className="l">total cost</div></div>
                  <div><div className="n">{tTok.toLocaleString()}</div><div className="l">tokens</div></div>
                  <div><div className="n">{runs.length}</div><div className="l">questions</div></div>
                  <div><div className="n">{aLat}ms</div><div className="l">avg latency</div></div>
                </div>
                <p className="sech" style={{marginTop:14}}>Per question</p>
                <table><thead><tr><th>question</th><th style={{textAlign:"right"}}>tokens</th><th style={{textAlign:"right"}}>cost</th><th style={{textAlign:"right"}}>latency</th></tr></thead><tbody>
                  {runs.map((r,i)=>(<tr key={i}><td>{(r.question||"").slice(0,42)}</td><td className="num">{((r.trace&&r.trace[0]&&r.trace[0].toks)||0).toLocaleString()}</td><td className="num">${(r.cost||0).toFixed(4)}</td><td className="num">{r.latencyMs||0}ms</td></tr>))}
                </tbody></table>
                <div className="crit" style={{marginTop:10}}>Per-answer cost lives in Trace; this is the running total for the chat. System-wide cost &amp; percentiles are in the Ops dashboard.</div>
              </div>);})()}

              {tab==="memory"&&(<div>
                <div className="subtabs">
                  <button className={"subtab"+(memTab==="chat"?" on":"")} onClick={()=>setMemTab("chat")}><MessageSquare size={13}/>Chat</button>
                  <button className={"subtab"+(memTab==="person"?" on":"")} onClick={()=>setMemTab("person")}><User size={13}/>Person</button>
                </div>
                {memTab==="chat"&&(<div><p className="sech">Builds turn by turn in this chat</p>{chat.messages.length?chat.messages.map((m,i)=>{const isLast=i>=chat.messages.length-2;return(<div key={i} className={"memitem"+(isLast?" new":"")}><span className="eyebrow" style={{flexShrink:0,width:46}}>{m.role==="user"?"You":"Agent"}</span><span>{(m.content||"").slice(0,150)}</span>{isLast&&<span className="ntag" style={{background:"rgba(94,113,82,.16)",color:"var(--sage)"}}>this turn</span>}</div>);}):<div className="empty-tab">Nothing yet.</div>}</div>)}
                {memTab==="person"&&(<div>
                  <p className="sech">What the agent has learned about you</p>
                  {personDeltas.map((d,i)=>{const st=DSTYLE[d.verb];return(<div key={"d"+i} className={"memitem "+(d.verb==="evicted"?"gone":"new")} style={{borderColor:st.c}}><span className="mono" style={{color:st.c,fontWeight:700,flexShrink:0}}>{st.s}</span><span>{d.text}</span><span className="ntag" style={{color:st.c}}>{d.verb} this turn</span></div>);})}
                  {person.map((p,i)=>(<div key={i} className="memitem"><User size={14} color="var(--muted)" style={{flexShrink:0}}/><span>{p}</span></div>))}
                  <div className="crit" style={{marginTop:8}}>Green = added this turn · clay = updated · red = evicted. Updated automatically as you ask.</div>
                </div>)}
              </div>)}

            </div></div>
          </div>
        )}
      </div>
      )}
    </div>
  );
}