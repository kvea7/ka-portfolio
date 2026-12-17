import React,{useState,useEffect,useCallback,useRef} from 'react';

const categories = [
 ['identity','Identities','Principals and credential references'],
 ['data','Data','Datasets, objects and resource scopes'],
 ['application','Applications','Services and API destinations'],
 ['tool','Tools','Explicitly attached agent tools']
];
const localDate = () => {const n=new Date();return new Date(n.getTime()-n.getTimezoneOffset()*60000).toISOString().slice(0,16)};
const blank = () => ({kind:'data',resource:'',action:'read',via_identity:'',via_tool:'',evidence_type:'policy_snapshot',outcome:'allowed',collector:'',reference:'',deployment:'',observed_at:localDate()});
const displayDate = v => v?new Date(v.endsWith('Z')||/[+-]\d\d:\d\d$/.test(v)?v:v+'Z').toLocaleString():'—';

function EvidenceBadge({kind}) {return <span className={'badge trace-'+kind}>{kind==='policy_snapshot'?'Reported policy':kind==='runtime_event'?'Reported runtime':kind==='declared'?'Declared':'Inferred'}</span>}

export default function AccessTrace({api, initialAgent}) {
 const [agents,setAgents]=useState({items:[],total:0}),[query,setQuery]=useState(''),[page,setPage]=useState(0);
 const [agent,setAgent]=useState(initialAgent||null),[trace,setTrace]=useState(null),[offset,setOffset]=useState(0);
 const [kind,setKind]=useState('all'),[basis,setBasis]=useState('all'),[error,setError]=useState(''),[loading,setLoading]=useState(false);
 const activeAgent=useRef(initialAgent?.fingerprint||null);
 const [report,setReport]=useState(blank),[adding,setAdding]=useState(false),[saving,setSaving]=useState(false),[notice,setNotice]=useState('');
 useEffect(()=>{let active=true;const params=new URLSearchParams({q:query,limit:'20',offset:String(page*20)});api('/agents?'+params).then(r=>{if(active)setAgents(r)}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[api,query,page]);
 const load=useCallback(async (signal)=>{
   if(!agent)return;
   const id=agent.fingerprint;setLoading(true);setError('');
   try{const t=await api('/agents/'+id+'/access?limit=100&offset='+offset,{signal});if(!signal?.aborted&&activeAgent.current===id)setTrace(t)}
   catch(e){if(!signal?.aborted&&activeAgent.current===id)setError(e.message)}
   finally{if(!signal?.aborted&&activeAgent.current===id)setLoading(false)}
 },[api,agent,offset]);
 useEffect(()=>{const ctl=new AbortController();setTrace(null);load(ctl.signal);return()=>ctl.abort()},[load]);
 const select=a=>{if(activeAgent.current===a.fingerprint)return;activeAgent.current=a.fingerprint;setTrace(null);setAgent(a);setOffset(0);setReport(blank());setAdding(false);setNotice('');setKind('all');setBasis('all')};
 const edit=(k,v)=>setReport(r=>({...r,[k]:v}));
 const send=async e=>{
   e.preventDefault();const submitAgent=agent.fingerprint;setSaving(true);setError('');setNotice('');
   try {
     const body={...report,via_identity:report.via_identity||null,via_tool:report.via_tool||null,observed_at:new Date(report.observed_at).toISOString()};
     await api('/agents/'+submitAgent+'/access-reports',{method:'POST',body:JSON.stringify(body)});
     if(activeAgent.current!==submitAgent)return;
     setAdding(false);setReport(blank());setNotice('Evidence report saved. It is an external assertion, not a verified permission grant.');
     if(offset!==0)setOffset(0);else await load();
   } catch(e){if(activeAgent.current===submitAgent)setError(e.message)} finally{setSaving(false)}
 };
 const rows=trace?[...trace.repository_links.map((x,i)=>({...x,key:'static-'+i,basis:x.basis})),
   ...trace.reported_evidence.map(r=>({...r.payload,key:r.id,basis:r.payload.evidence_type,received_at:r.received_at}))]:[];
 const filtered=rows.filter(r=>(kind==='all'||r.kind===kind)&&(basis==='all'||r.basis===basis));
 const exportTrace=()=>{
   const blob=new Blob([JSON.stringify(trace,null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);
   const a=document.createElement('a');a.href=url;a.download='agent-access-trace.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
 };
 return <div className="access-shell">
   <section className="panel trace-picker">
     <h2>Choose an agent</h2>
     <input aria-label="Search agents to trace" placeholder="Search agents" value={query} onChange={e=>{setPage(0);setQuery(e.target.value)}}/>
     <div className="trace-agents">{agents.items.map(a=><button className={'trace-agent '+(a.fingerprint===agent?.fingerprint?'chosen':'')} key={a.fingerprint} onClick={()=>select(a)}><b>{a.name}</b><small>{a.framework} · {a.path}</small><small>{a.access_links?.length||0} repository signals</small></button>)}</div>
     {!agents.items.length&&<p className="muted">No records match. Run discovery to populate the inventory.</p>}
     <div className="pagination"><button className="secondary" disabled={!page} onClick={()=>setPage(page-1)}>Prev</button><small>{page+1}</small><button className="secondary" disabled={(page+1)*20>=agents.total} onClick={()=>setPage(page+1)}>Next</button></div>
   </section>
   <div className="trace-content">
     {error&&<div className="alert" role="alert">{error}</div>}{notice&&<div className="notice" role="status">{notice}</div>}
     {!agent&&<section className="panel empty"><h2>Select an agent to see its access relationships</h2><p>Trace principals, tools, data objects and connected applications with source evidence.</p></section>}
     {agent&&loading&&!trace&&<section className="panel">Loading access evidence…</section>}
     {trace&&<><section className="panel"><div className="panelhead trace-header"><div><h2>{trace.agent_name}</h2><small>{agent.framework} · Last discovered {displayDate(trace.last_seen)}</small></div><button className="secondary" onClick={()=>load()}>↻ Reload</button><button className="secondary" onClick={exportTrace}>Export trace page JSON</button></div>
       <div className="trace-warning"><b>Effective access: unknown</b><p>Repository signals and external reports are evidence, not live authorization decisions. Reported outcomes are tied to a deployment and time.</p>{trace.latest_observation_job?.status==='partial'&&<p>Latest observation came from a partial scan.</p>}</div>
       <div className="trace-root"><span>AGENT</span><strong>{trace.agent_name}</strong><small>{trace.repository_links.length} repository links · {trace.reports_total} external reports</small></div>
       <div className="trace-categories">{categories.map(([k,title,desc])=>{
         const group=rows.filter(r=>r.kind===k);const unique=[...new Set(group.map(r=>r.resource))];
         return <button key={k} className={'trace-category '+(kind===k?'chosen':'')} onClick={()=>setKind(kind===k?'all':k)}><small>{title.toUpperCase()}</small><strong>{unique.length}</strong><span>{desc}</span>{unique.slice(0,3).map(x=><small className="trace-identifier" key={x}>{x}</small>)}{!unique.length&&<small>No evidence on this page</small>}{unique.length>3&&<small>+{unique.length-3} more</small>}</button>
       })}</div><small className="trace-note">Relationships shown from the latest stored repository scan and current page of reports; counts are unique resource labels, not grants. Select a category to filter evidence.</small>
     </section>
     <section className="panel"><div className="panelhead"><h2>Relationship evidence</h2><button onClick={()=>setAdding(!adding)}>{adding?'Cancel report':'Add external report'}</button></div>
       {adding&&<form className="trace-form" onSubmit={send}><p className="muted">Use evidence from an authorized policy evaluator or runtime collector. Provide identifiers only—never passwords, tokens, prompts or data contents.</p>
       <div className="trace-form-grid">
       <label>Evidence type<select value={report.evidence_type} onChange={e=>setReport(r=>({...r,evidence_type:e.target.value,outcome:e.target.value==='runtime_event'?'succeeded':'allowed'}))}><option value="policy_snapshot">Policy snapshot</option><option value="runtime_event">Runtime event</option></select></label>
       <label>Reported outcome<select value={report.outcome} onChange={e=>edit('outcome',e.target.value)}>{(report.evidence_type==='runtime_event'?['succeeded','denied','unknown']:['allowed','denied','unknown']).map(x=><option key={x}>{x}</option>)}</select></label>
       <label>Resource type<select value={report.kind} onChange={e=>edit('kind',e.target.value)}>{categories.map(([k,t])=><option key={k} value={k}>{t}</option>)}</select></label>
       <label>Resource ID<input required maxLength={240} value={report.resource} onChange={e=>edit('resource',e.target.value)} placeholder="arn:aws:s3:::example-bucket"/></label>
       <label>Action<input required maxLength={240} value={report.action} onChange={e=>edit('action',e.target.value)} placeholder="s3:GetObject"/></label>
       <label>Principal ID<input required={['data','application'].includes(report.kind)} maxLength={240} value={report.via_identity} onChange={e=>edit('via_identity',e.target.value)} placeholder="role/research-reader"/></label>
       <label>Tool (optional)<input maxLength={240} value={report.via_tool} onChange={e=>edit('via_tool',e.target.value)} placeholder="lookup_evidence"/></label>
       <label>Deployment ID<input required maxLength={240} value={report.deployment} onChange={e=>edit('deployment',e.target.value)} placeholder="dev/research"/></label>
       <label>Collector<input required maxLength={240} value={report.collector} onChange={e=>edit('collector',e.target.value)} placeholder="authorized-policy-export"/></label>
       <label>Unique evidence reference<input required maxLength={240} value={report.reference} onChange={e=>edit('reference',e.target.value)} placeholder="snapshot-001:edge-1"/></label>
       <label>Observed at (local time)<input type="datetime-local" required value={report.observed_at} onChange={e=>edit('observed_at',e.target.value)}/></label>
       </div><button disabled={saving}>{saving?'Saving…':'Save evidence report'}</button></form>}
       <div className="filters"><select aria-label="Relationship category" value={kind} onChange={e=>setKind(e.target.value)}><option value="all">All categories</option>{categories.map(([k,t])=><option key={k} value={k}>{t}</option>)}</select><select aria-label="Evidence type filter" value={basis} onChange={e=>setBasis(e.target.value)}><option value="all">All evidence types</option><option value="inferred">Inferred</option><option value="declared">Declared</option><option value="policy_snapshot">Reported policy</option><option value="runtime_event">Reported runtime</option></select></div>
       <div className="table-scroll trace-table"><table><thead><tr><th>Target / type</th><th>Action and path</th><th>Evidence / outcome</th><th>Provenance</th></tr></thead><tbody>{filtered.map(r=><tr key={r.key}><td><b>{r.resource}</b><small>{r.kind}</small></td><td>{r.action}<small>{r.via_tool?'Tool: '+r.via_tool:'Tool not established'}</small><small>{r.via_identity?'Principal: '+r.via_identity:'Principal not established'}</small></td><td><EvidenceBadge kind={r.basis}/><small>{r.outcome?'Reported '+r.outcome:'Authorization unknown'}</small></td><td>{r.collector?<><b>{r.collector}</b><small>{r.reference} · {r.deployment}</small><small>{displayDate(r.observed_at)}</small></>:<><b>{r.evidence_ref}{r.evidence_line?':'+r.evidence_line:''}</b><small>{r.signal.replaceAll('_',' ')}</small></>}</td></tr>)}</tbody></table></div>
       {!filtered.length&&<p className="empty">No matching evidence. Absence is not proof of no access.</p>}
       <div className="pagination"><button className="secondary" disabled={!offset} onClick={()=>setOffset(offset-100)}>Previous reports</button><small>{trace.reports_total} external reports total</small><button className="secondary" disabled={offset+100>=trace.reports_total} onClick={()=>setOffset(offset+100)}>Next reports</button></div>
     </section></>}
   </div>
 </div>
}
