import React, {useEffect, useMemo, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {Activity, ArrowUp, Bot, CheckCircle2, CircleDollarSign, Clock3, FileText, LockKeyhole, Mic, MicOff, Send, ShieldCheck, Sparkles, UserRound, Volume2, XCircle} from 'lucide-react';
import './styles.css';

const API='http://localhost:8000/api';
const DEMO_MOBILE='6148099618';
const DEMO_PASS='demo123';

function App(){
  const [token,setToken]=useState(localStorage.getItem('bajaj_token')||'');
  const [profile,setProfile]=useState(null);
  const [question,setQuestion]=useState('');
  const [messages,setMessages]=useState([]);
  const [metrics,setMetrics]=useState(null);
  const [loading,setLoading]=useState(false);
  const [loginMobile,setLoginMobile]=useState(DEMO_MOBILE);
  const [passcode,setPasscode]=useState(DEMO_PASS);
  const [loginError,setLoginError]=useState('');
  const [listening,setListening]=useState(false);
  const recognitionRef=useRef(null);

  useEffect(()=>{ if(token) loadProfile(); },[token]);
  async function login(){
    setLoginError('');
    try{
      const r=await fetch(`${API}/login`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mobile:loginMobile,passcode})});
      const d=await r.json(); if(!r.ok) throw new Error(d.detail||'Login failed');
      localStorage.setItem('bajaj_token',d.token); setToken(d.token); setProfile(d.profile);
      setMessages([{role:'assistant',text:`Welcome, ${d.profile.name}. I can help with your loan account, the Bajaj AMC factsheet, and campaign-based mutual-fund offers.`}]);
    }catch(e){setLoginError(e.message)}
  }
  async function loadProfile(){
    try{const r=await fetch(`${API}/customer/me`,{headers:{Authorization:`Bearer ${token}`}}); if(!r.ok) throw new Error(); const d=await r.json(); setProfile(d); if(!messages.length) setMessages([{role:'assistant',text:`Welcome back. Ask me about your loan, a mutual fund in the July 2026 factsheet, or whether an offer is available.`}]);}
    catch{localStorage.removeItem('bajaj_token');setToken('');}
  }
  async function send(q=question){
    if(!q.trim()||loading) return;
    const text=q.trim(); setQuestion(''); setMessages(m=>[...m,{role:'user',text}]); setLoading(true);
    try{
      const r=await fetch(`${API}/chat`,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({question:text})});
      const d=await r.json(); if(!r.ok) throw new Error(d.detail||'Request failed');
      setMessages(m=>[...m,{role:'assistant',text:d.answer,meta:d}]); setMetrics(d);
    }catch(e){setMessages(m=>[...m,{role:'assistant',text:`I couldn't complete that request: ${e.message}`}]);}
    finally{setLoading(false)}
  }
  function startVoice(){
    const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
    if(!SR){alert('Speech recognition is not supported in this browser.');return}
    const rec=new SR(); recognitionRef.current=rec; rec.lang='en-IN'; rec.interimResults=false; rec.continuous=false;
    rec.onstart=()=>setListening(true); rec.onend=()=>setListening(false); rec.onerror=()=>setListening(false);
    rec.onresult=e=>{const t=e.results[0][0].transcript;setQuestion(t);send(t)}; rec.start();
  }
  function stopVoice(){recognitionRef.current?.stop();setListening(false)}
  function speak(text){if('speechSynthesis' in window){window.speechSynthesis.cancel();window.speechSynthesis.speak(new SpeechSynthesisUtterance(text))}}
  const cross=profile?.cross_sell;
  if(!token) return <Login mobile={loginMobile} setMobile={setLoginMobile} passcode={passcode} setPasscode={setPasscode} error={loginError} login={login}/>;
  return <div className="app-shell">
    <header className="topbar"><div className="brand"><div className="brandmark">B</div><div><b>Bajaj Assist</b><span>Controlled GenAI • Prototype</span></div></div><div className="top-status"><span><span className="dot"/> Secure session</span><button onClick={()=>{localStorage.removeItem('bajaj_token');setToken('')}}>Sign out</button></div></header>
    <main className="workspace">
      <aside className="sidebar">
        <section className="profile-card"><div className="avatar"><UserRound size={22}/></div><div><div className="eyebrow">CUSTOMER SESSION</div><h3>{profile?.profile?.name}</h3><p>{profile?.profile?.employment_type} • Age {profile?.profile?.age}</p></div></section>
        <section className="snapshot"><div className="section-title">Account snapshot</div><div className="stat"><CircleDollarSign size={16}/><span>Active loans</span><b>{profile?.cross_sell ? profile?.loans?.filter(x=>x.status==='Active').length : '—'}</b></div><div className="stat"><Clock3 size={16}/><span>Monthly EMI</span><b>₹{sumEMI(profile?.loans)}</b></div><div className="stat"><ShieldCheck size={16}/><span>Session control</span><b>Backend</b></div></section>
        {cross && <section className="offer-card"><div className="section-title">Campaign signal</div><div className="offer-status">{cross.eligible?<><CheckCircle2 size={18}/> Offer triggered</>:<><XCircle size={18}/> No offer</>}</div><div className="score-row"><span>Campaign score</span><strong>{cross.score}/100</strong></div><div className="scorebar"><i style={{width:`${cross.score}%`}}/></div>{cross.recommended_product&&<><div className="product-name">{cross.recommended_product}</div><p className="muted">Campaign eligibility only — not an investment-suitability decision.</p></>}</section>}
        <section className="quick"><div className="section-title">Try the demo</div>{['What is my outstanding balance?','How many EMIs do I have left?','What is the objective of the Small Cap Fund?','What is the expense ratio?','Can you recommend something for me?'].map(x=><button key={x} onClick={()=>send(x)}>{x}<ArrowUp size={14}/></button>)}</section>
      </aside>
      <section className="chat-area">
        <div className="chat-head"><div><div className="eyebrow">FINANCIAL ASSISTANT</div><h1>Ask naturally. Get grounded answers.</h1><p>Loan data stays behind controlled tools. Fund answers are grounded in the supplied factsheet.</p></div><div className="pill"><LockKeyhole size={14}/> Customer-scoped</div></div>
        <div className="messages">{messages.map((m,i)=><div key={i} className={`msg ${m.role}`}>{m.role==='assistant'?<div className="bot-icon"><Bot size={18}/></div>:<div className="user-icon"><UserRound size={17}/></div>}<div className="bubble"><div className="bubble-text">{m.text}</div>{m.role==='assistant'&&m.meta&&<div className="msg-actions"><button onClick={()=>speak(m.text)}><Volume2 size={14}/> Listen</button>{m.meta.sources?.length>0&&<span><FileText size={13}/> Pages {m.meta.sources.map(s=>s.page).join(', ')}</span>}</div>}</div></div>)}{loading&&<div className="msg assistant"><div className="bot-icon"><Bot size={18}/></div><div className="bubble typing"><span/><span/><span/></div></div>}</div>
        <div className="composer"><button className={`voice ${listening?'live':''}`} onClick={listening?stopVoice:startVoice} title="Voice">{listening?<MicOff size={20}/>:<Mic size={20}/>}</button><input value={question} onChange={e=>setQuestion(e.target.value)} onKeyDown={e=>e.key==='Enter'&&send()} placeholder="Ask about your loan or the Bajaj AMC factsheet…"/><button className="send" onClick={()=>send()} disabled={!question.trim()||loading}><Send size={18}/></button></div>
        <div className="disclaimer">Mutual fund information is limited to the supplied July 2026 Bajaj AMC factsheet. Mutual fund investments are subject to market risks.</div>
      </section>
      <aside className="dev-panel"><div className="dev-head"><div><div className="eyebrow">ENGINEERING VIEW</div><h2>AI telemetry</h2></div><Activity size={18}/></div>{metrics?<><Metric label="Intent" value={metrics.intent}/><Metric label="Model" value={metrics.model}/><Metric label="Input tokens" value={fmt(metrics.input_tokens)}/><Metric label="Output tokens" value={fmt(metrics.output_tokens)}/><Metric label="Total tokens" value={fmt(metrics.total_tokens)}/><Metric label="Retrieval" value={ms(metrics.retrieval_latency_ms)}/><Metric label="LLM" value={ms(metrics.llm_latency_ms)}/><Metric label="Total latency" value={ms(metrics.total_latency_ms)}/><Metric label="Retrieved chunks" value={metrics.retrieved_chunks}/><div className="source-box"><div className="source-title">Sources</div>{metrics.sources?.length?metrics.sources.map((s,i)=><div className="source" key={i}><FileText size={13}/><span>Factsheet • p.{s.page}</span><b>{s.score}</b></div>):<span className="muted">No document source used.</span>}</div></>:<div className="empty-dev"><Sparkles size={22}/><p>Send a request to see actual model, token, retrieval and latency telemetry.</p></div>}<div className="design-note"><b>Design principle</b><span>Controlled GenAI, not an LLM wrapper.</span></div></aside>
    </main>
  </div>
}
function Metric({label,value}){return <div className="metric"><span>{label}</span><b>{value??'—'}</b></div>}
function fmt(v){return v==null?'—':v.toLocaleString()}
function ms(v){return v==null?'—':`${v} ms`}
function sumEMI(loans){return (loans||[]).filter(x=>x.status==='Active').reduce((a,b)=>a+b.emi_amount,0).toLocaleString('en-IN')}
function Login({mobile,setMobile,passcode,setPasscode,error,login}){return <div className="login-page"><div className="login-hero"><div className="brand"><div className="brandmark">B</div><div><b>Bajaj Assist</b><span>Controlled GenAI prototype</span></div></div><div className="hero-copy"><div className="eyebrow">GENAI ENGINEERING ASSESSMENT</div><h1>One assistant.<br/><em>Three controlled layers.</em></h1><p>Customer-scoped loan tools, factsheet-grounded RAG, and explainable cross-sell decisions.</p><div className="hero-points"><span><ShieldCheck/> Customer data isolation</span><span><FileText/> Page-level RAG citations</span><span><Activity/> Token + latency telemetry</span></div></div></div><div className="login-card"><div className="eyebrow">PROTOTYPE SESSION</div><h2>Sign in to your account</h2><p>For the assessment environment, use a customer mobile number and the demo passcode.</p><label>Mobile number<input value={mobile} onChange={e=>setMobile(e.target.value.replace(/\D/g,'').slice(0,10))}/></label><label>Demo passcode<input type="password" value={passcode} onChange={e=>setPasscode(e.target.value)}/></label>{error&&<div className="error">{error}</div>}<button className="login-btn" onClick={login}>Start secure session <ArrowUp size={16}/></button><div className="login-note">Prototype auth only. Replace with the organization's identity provider in production.</div></div></div>}
createRoot(document.getElementById('root')).render(<App/>);
