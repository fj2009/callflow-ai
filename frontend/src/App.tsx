import { useEffect, useMemo, useState } from 'react'
import { motion, AnimatePresence } from 'motion/react'
import { ToolCallCard, ToolCallGroup } from './components/ui/tool-call-card'
import { ThinkingLoader } from './components/ui/thinking-loader'
import { useEvents, type LiveEvent } from './hooks/useEvents'
import { getCall, getConfig, listCalls, getSetup, saveSetup, testSetup, configureWebhooks, availableNumbers, buyNumber, testCall, type CallDetail, type CallRow } from './lib/api'

type View = 'setup' | 'live' | 'trace' | 'analytics' | 'history'

export function App() {
  const [view, setView] = useState<View>('setup')
  const [calls, setCalls] = useState<CallRow[]>([])
  const [selected, setSelected] = useState<string | null>(null)
  const [detail, setDetail] = useState<CallDetail | null>(null)
  const [config, setConfig] = useState<any>({})
  const events = useEvents()

  const refresh = async () => { const rows = await listCalls(); setCalls(rows); if (!selected && rows[0]) setSelected(rows[0].id) }
  const refreshConfig = async () => { try { const c = await getConfig(); setConfig(c); if (c.ready) setView(v => v==='setup'? 'live': v) } catch {} }
  useEffect(() => { refresh(); refreshConfig(); }, [])
  useEffect(() => { const t = setInterval(refresh, 5000); return () => clearInterval(t) }, [])
  useEffect(() => { const last = events[events.length - 1]; if (!last) return; if (['call.started','call.ended','call.state','tool.call','call.transcript'].includes(last.type)) refresh(); if (last.call_id && !selected) setSelected(last.call_id) }, [events.length])
  useEffect(() => { if (selected) getCall(selected).then(setDetail).catch(() => setDetail(null)) }, [selected, events.length])

  const liveCalls = calls.filter(c => c.status === 'active')
  const selectedEvents = useMemo(() => events.filter(e => !selected || e.call_id === selected), [events, selected])

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark">CF</div><div><h1>CallFlow AI</h1><p>{config.business_name || 'Centro de llamadas IA'}</p></div></div>
        <nav className="nav">
          {([['setup','Puesta en marcha'],['live','Llamadas en vivo'],['trace','Traza del agente'],['analytics','Analitica'],['history','Historial']] as [View,string][]).map(([k,label]) => (
            <button key={k} data-active={view===k} onClick={() => setView(k)}><span className="dot" />{label}{k==='setup' && !config.ready ? <span style={{marginLeft:'auto',fontSize:10,color:'#f2a15c'}}>●</span> : null}</button>
          ))}
        </nav>
        <div className="side-footer">
          <span className="pill"><span style={{width:6,height:6,borderRadius:9,background:config.ready?'#7ee787':'#f2a15c',display:'inline-block'}}/> {config.ready ? `${config.agent_name || 'Agente'} listo` : 'Falta configuracion'}</span>
          <div>Agente: <span className={config.agent_number?'ok':'muted'}>{config.agent_number || 'sin numero'}</span></div>
          <div>Movil: <span className={config.transfer_number?'ok':'muted'}>{config.transfer_number || 'sin movil'}</span></div>
          <div>OpenAI: {config.has_openai ? <span className="ok">ok</span> : <span className="warn">sin clave</span>}</div>
          <div>Twilio: {config.has_twilio ? <span className="ok">ok</span> : <span className="warn">sin clave</span>}</div>
        </div>
      </aside>
      <main className="main">
        <header className="page-head">
          <div>
            <h2>{({setup:'Puesta en marcha',live:'Llamadas en vivo',trace:'Traza del agente',analytics:'Analitica',history:'Historial de llamadas'} as any)[view]}</h2>
            <p>{view==='setup' ? 'Conecta tu movil y un numero de telefono: el agente queda operativo en minutos.' : 'Supervision en tiempo real del agente de voz. Eventos via SSE.'}</p>
          </div>
          <ThinkingLoader phases={["Escuchando eventos","Sincronizando","Listo"]} done={events.length>0} doneLabel={()=>`Conectado · ${events.length} eventos`} />
        </header>
        <AnimatePresence mode="wait">
          <motion.div key={view} initial={{opacity:0,y:8}} animate={{opacity:1,y:0}} exit={{opacity:0,y:-6}} transition={{duration:.22}}>
            {view === 'setup' && <SetupView config={config} onSaved={() => { refreshConfig(); refresh(); }} />}
            {view === 'live' && <LiveView calls={calls} liveCalls={liveCalls} selected={selected} setSelected={setSelected} detail={detail} events={selectedEvents} />}
            {view === 'trace' && <TraceView detail={detail} events={selectedEvents} />}
            {view === 'analytics' && <AnalyticsView calls={calls} />}
            {view === 'history' && <HistoryView calls={calls} onSelect={(id)=>{setSelected(id); setView('live')}} />}
          </motion.div>
        </AnimatePresence>
      </main>
    </div>
  )
}

function SetupView({config, onSaved}:{config:any; onSaved:()=>void}){
  const [form, setForm] = useState<any>({ public_base_url:'', business_name:'', agent_name:'Sofia', transfer_number:'', twilio_account_sid:'', twilio_auth_token:'', twilio_phone_number:'', openai_api_key:'', deepgram_api_key:'', elevenlabs_api_key:'' })
  const [status, setStatus] = useState<any>(null)
  const [msg, setMsg] = useState<string>('')
  const [busy, setBusy] = useState<string>('')
  const [avail, setAvail] = useState<any[]>([])
  const [country, setCountry] = useState('ES')
  const [contains, setContains] = useState('')
  useEffect(()=>{ getSetup().then(d=>{ setStatus(d.status); setForm((f:any)=>({...f, ...d.config, public_base_url: d.status?.public_base_url || f.public_base_url, transfer_number: d.status?.mobile_number || f.transfer_number, twilio_phone_number: d.status?.agent_number || f.twilio_phone_number })) }).catch(()=>{}) },[])
  const set = (k:string,v:string)=>setForm((f:any)=>({...f,[k]:v}))
  const save = async ()=>{ setBusy('save'); setMsg(''); try{ const r=await saveSetup(form); setStatus(r.status); setMsg(r.status?.webhooks_configured ? 'Guardado y webhooks de Twilio configurados automaticamente.' : 'Configuracion guardada.'); onSaved(); }catch(e:any){ setMsg('Error: '+e.message) } finally{ setBusy('') } }
  const test = async ()=>{ setBusy('test'); setMsg(''); try{ const r=await testSetup(); setStatus(r); setMsg(r.twilio?.ok ? `Twilio OK (${r.twilio.account}).` : `Twilio: ${r.twilio?.error||'sin credenciales'}`); onSaved(); }catch(e:any){ setMsg('Error: '+e.message) } finally{ setBusy('') } }
  const hook = async ()=>{ setBusy('hook'); setMsg(''); try{ await configureWebhooks(); setMsg('Webhooks configurados en tu numero Twilio.'); const s=await getSetup(); setStatus(s.status); onSaved(); }catch(e:any){ setMsg('Error: '+e.message) } finally{ setBusy('') } }
  const search = async ()=>{ setBusy('search'); setMsg(''); try{ const r=await availableNumbers(country,contains); setAvail(r.numbers||[]); if(!(r.numbers||[]).length) setMsg('No hay numeros con ese filtro.'); }catch(e:any){ setMsg('Error: '+e.message) } finally{ setBusy('') } }
  const buy = async ()=>{ setBusy('buy'); setMsg(''); try{ const r=await buyNumber(country,contains); setMsg(`Numero comprado y configurado: ${r.number.phone_number}`); setForm((f:any)=>({...f, twilio_phone_number:r.number.phone_number})); setStatus(r.status); onSaved(); }catch(e:any){ setMsg('Error: '+e.message) } finally{ setBusy('') } }
  const callMe = async ()=>{ setBusy('call'); setMsg(''); try{ const r=await testCall(form.transfer_number); setMsg(`Llamada de prueba lanzada a ${r.to} (SID ${r.call_sid}). Atiende el movil.`); }catch(e:any){ setMsg('Error: '+e.message) } finally{ setBusy('') } }
  const base = status?.public_base_url || form.public_base_url || 'https://TU-URL-PUBLICA'
  return (
    <div className="steps">
      <div className="grid cols-2">
        <div className="card">
          <h3>1. Tu negocio y tu movil</h3>
          <div className="form">
            <div className="row">
              <div className="field"><label>Nombre del negocio</label><input value={form.business_name} onChange={e=>set('business_name',e.target.value)} placeholder="Tienda Electronica Nova"/></div>
              <div className="field"><label>Nombre del agente</label><input value={form.agent_name} onChange={e=>set('agent_name',e.target.value)} placeholder="Sofia"/></div>
            </div>
            <div className="field"><label>Tu movil (a donde escalar / recibir prueba)</label><input value={form.transfer_number} onChange={e=>set('transfer_number',e.target.value)} placeholder="+34600111222"/></div>
            <div className="field"><label>Descripcion del negocio</label><input value={form.business_description||''} onChange={e=>set('business_description',e.target.value)} placeholder="Que vendes y como atiendes"/></div>
          </div>
        </div>
        <div className="card">
          <h3>2. Claves (se guardan en .env)</h3>
          <div className="form">
            <div className="field"><label>OpenAI API key (cerebro del agente)</label><input value={form.openai_api_key} onChange={e=>set('openai_api_key',e.target.value)} placeholder="sk-..." /></div>
            <div className="row">
              <div className="field"><label>Deepgram API key (voz→texto, recomendado)</label><input value={form.deepgram_api_key} onChange={e=>set('deepgram_api_key',e.target.value)} placeholder="dg_..." /></div>
              <div className="field"><label>ElevenLabs API key (texto→voz)</label><input value={form.elevenlabs_api_key} onChange={e=>set('elevenlabs_api_key',e.target.value)} placeholder="xi-..." /></div>
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <h3>3. Twilio (numero del agente)</h3>
        <div className="form">
          <div className="row">
            <div className="field"><label>TWILIO_ACCOUNT_SID</label><input value={form.twilio_account_sid} onChange={e=>set('twilio_account_sid',e.target.value)} placeholder="AC..."/></div>
            <div className="field"><label>TWILIO_AUTH_TOKEN</label><input value={form.twilio_auth_token} onChange={e=>set('twilio_auth_token',e.target.value)} placeholder="token"/></div>
          </div>
          <div className="row">
            <div className="field"><label>Numero del agente (Twilio, E.164)</label><input value={form.twilio_phone_number} onChange={e=>set('twilio_phone_number',e.target.value)} placeholder="+34..."/></div>
            <div className="field"><label>URL publica (ngrok/cloudflare)</label><input value={form.public_base_url} onChange={e=>set('public_base_url',e.target.value)} placeholder="https://xxxx.ngrok-free.app"/></div>
          </div>
          <div className="row" style={{alignItems:'center'}}>
            <button className="btn" onClick={save} disabled={!!busy}>{busy==='save'?'Guardando...':'Guardar configuracion'}</button>
            <button className="btn secondary" onClick={test} disabled={!!busy}>Probar credenciales</button>
            <button className="btn secondary" onClick={hook} disabled={!!busy}>Configurar webhooks</button>
          </div>
          <div className="notice">Webhook de voz: <span className="code">{base}/twilio/voice</span> · Estado: <span className="code">{base}/twilio/status</span>. Se configuran solos al guardar si el numero ya existe en tu cuenta Twilio.</div>
        </div>
      </div>

      <div className="grid cols-2">
        <div className="card">
          <h3>4. Comprar numero automaticamente (opcional)</h3>
          <p className="muted" style={{marginTop:0,lineHeight:1.6}}>Busca y compra un numero con voz en tu cuenta Twilio y lo deja listo con los webhooks.</p>
          <div className="row">
            <div className="field" style={{maxWidth:120}}><label>Pais</label><input value={country} onChange={e=>setCountry(e.target.value.toUpperCase())} placeholder="ES"/></div>
            <div className="field"><label>Contiene (opcional)</label><input value={contains} onChange={e=>setContains(e.target.value)} placeholder="91"/></div>
          </div>
          <div className="row" style={{marginTop:12}}>
            <button className="btn secondary" onClick={search} disabled={!!busy}>Buscar disponibles</button>
            <button className="btn" onClick={buy} disabled={!!busy}>{busy==='buy'?'Comprando...':'Comprar y configurar'}</button>
          </div>
          {avail.length>0 && <div style={{marginTop:12,display:'grid',gap:6}}>{avail.slice(0,6).map((n:any)=><div key={n.phone_number} className="status-item"><span>{n.friendly_name}</span><span className="muted">{n.locality||n.region||''}</span></div>)}</div>}
        </div>
        <div className="card">
          <h3>5. Probar de punta a punta</h3>
          <div className="status-grid" style={{marginBottom:12}}>
            <div className="status-item"><span>Twilio</span><span className={status?.has_twilio?'ok':'bad'}>{status?.has_twilio?'conectado':'falta'}</span></div>
            <div className="status-item"><span>Numero agente</span><span className={status?.has_number?'ok':'bad'}>{status?.agent_number||'falta'}</span></div>
            <div className="status-item"><span>Tu movil</span><span className={status?.has_mobile?'ok':'warn'}>{status?.mobile_number||'opcional'}</span></div>
            <div className="status-item"><span>OpenAI</span><span className={status?.has_openai?'ok':'bad'}>{status?.has_openai?'ok':'falta'}</span></div>
          </div>
          <p className="muted" style={{lineHeight:1.6}}>Pulsa para que el agente te llame a tu movil (requiere URL publica + Twilio + numero configurado).</p>
          <div className="row"><button className="btn" onClick={callMe} disabled={!!busy}>{busy==='call'?'Llamando...':'Llamarme ahora'}</button></div>
          {msg && <div className="notice" style={{marginTop:12}}>{msg}</div>}
        </div>
      </div>
    </div>
  )
}

function LiveView({calls, liveCalls, selected, setSelected, detail, events}:{calls:CallRow[];liveCalls:CallRow[];selected:string|null;setSelected:(s:string)=>void;detail:CallDetail|null;events:LiveEvent[]}) {
  const lastPartial = [...events].reverse().find(e=>e.type==='call.partial')?.payload?.text
  return (
    <div className="grid cols-2">
      <div className="card">
        <h3>Llamadas activas ({liveCalls.length})</h3>
        <div className="call-list">
          {(liveCalls.length?liveCalls:calls.slice(0,8)).map(c => (
            <div key={c.id} className="call-row" data-active={selected===c.id} onClick={()=>setSelected(c.id)}>
              <div>
                <div className="who">{c.from_number || 'Numero desconocido'}</div>
                <div className="meta">{c.intent || 'detectando intencion'} · {new Date(c.started_at).toLocaleTimeString()}</div>
              </div>
              <span className={`badge ${c.status==='active'?'ok':c.status==='transferred'?'warn':''}`}>{c.status}</span>
            </div>
          ))}
          {calls.length===0 && <div className="empty">Sin llamadas aun. Ve a "Puesta en marcha" para configurar tu numero y movil.</div>}
        </div>
      </div>
      <div className="card">
        <h3>Transcripcion en vivo {lastPartial ? <span className="muted">· escuchando…</span> : null}</h3>
        <div className="transcript">
          {detail?.messages?.map(m => (
            <div key={m.id} className={`msg ${m.role==='user'?'user':'assistant'}`}>
              <div className="role">{m.role==='user'?'Cliente':'Sofia (IA)'}</div>
              <div className="text">{m.content}</div>
            </div>
          ))}
          {lastPartial && <div className="msg user"><div className="role">Cliente (parcial)</div><div className="text muted">{lastPartial}</div></div>}
          {!detail?.messages?.length && <div className="empty">Selecciona una llamada para ver la conversacion.</div>}
        </div>
      </div>
      <div className="card" style={{gridColumn:'1 / -1'}}>
        <h3>Tools usadas en tiempo real</h3>
        <ToolCalls events={events} persisted={detail?.tool_calls || []} />
      </div>
    </div>
  )
}

function ToolCalls({events, persisted}:{events:LiveEvent[]; persisted:any[]}) {
  const fromEvents = events.filter(e=>e.type==='tool.call').map((e,i)=>({
    id: `ev-${i}-${e.at}`, name: e.payload.name, arguments: e.payload.arguments, result: e.payload.result,
    status: e.payload.status || 'success', latency_ms: e.payload.latency_ms || 0
  }))
  const map = new Map<string, any>()
  for (const t of persisted) map.set(t.id, t)
  for (const t of fromEvents) map.set(t.id, t)
  const items = Array.from(map.values()).slice(-12)
  if (!items.length) return <div className="empty">Sin tool calls todavia.</div>
  return (
    <ToolCallGroup label={`Usadas ${items.length} herramientas`} defaultOpen>
      {items.map((t:any)=> (
        <ToolCallCard key={t.id} name={t.name} status={t.status==='error'?'error':'success'}
          summary={`${t.latency_ms || 0} ms`} args={t.arguments} result={t.result} defaultOpen={false} />
      ))}
    </ToolCallGroup>
  )
}

function TraceView({detail, events}:{detail:CallDetail|null; events:LiveEvent[]}) {
  const steps = events.filter(e=>['call.started','call.state','call.transcript','tool.call','call.transfer','call.ended','call.error'].includes(e.type))
  return (
    <div className="grid cols-2">
      <div className="card">
        <h3>Traza de eventos</h3>
        <div className="trace-list">
          {steps.map((e,i)=> (
            <div className="trace-step" key={i}>
              <div className="trace-time">{new Date(e.at).toLocaleTimeString()}</div>
              <div className="trace-body">
                <div className="trace-title">{labelEvent(e.type)}</div>
                <div className="trace-detail">{summarize(e)}</div>
              </div>
            </div>
          ))}
          {!steps.length && <div className="empty">Sin eventos. Selecciona una llamada activa o reciente.</div>}
        </div>
      </div>
      <div className="card">
        <h3>Estado del agente</h3>
        {detail ? (
          <div className="trace-list">
            <Info label="Llamada" value={detail.call.id} />
            <Info label="Desde" value={detail.call.from_number || '-'} />
            <Info label="Estado" value={detail.call.status} />
            <Info label="Intencion" value={detail.call.intent || 'pendiente'} />
            <Info label="Outcome" value={detail.call.outcome || 'pendiente'} />
            <Info label="Resumen" value={detail.call.summary || 'Se genera al finalizar.'} />
          </div>
        ) : <div className="empty">Sin llamada seleccionada.</div>}
      </div>
    </div>
  )
}

function AnalyticsView({calls}:{calls:CallRow[]}) {
  const total = calls.length
  const resolved = calls.filter(c=>c.outcome==='resolved' || c.status==='completed').length
  const escalated = calls.filter(c=>c.outcome==='escalated' || c.status==='transferred').length
  const active = calls.filter(c=>c.status==='active').length
  const intents = countBy(calls.map(c=>c.intent||'sin_clasificar'))
  const max = Math.max(1, ...Object.values(intents))
  return (
    <div>
      <div className="kpis">
        <Kpi label="Llamadas" value={String(total)} sub="total registradas" />
        <Kpi label="Resueltas" value={String(resolved)} sub={pct(resolved,total)} />
        <Kpi label="Escaladas" value={String(escalated)} sub={pct(escalated,total)} />
        <Kpi label="Activas" value={String(active)} sub="ahora mismo" />
      </div>
      <div className="grid cols-2">
        <div className="card">
          <h3>Intenciones detectadas</h3>
          <div className="bars">
            {Object.entries(intents).map(([k,v])=> (
              <div className="bar-row" key={k}><div className="muted">{k}</div><div className="bar-track"><div className="bar-fill" style={{width:`${(v/max)*100}%`}}/></div><div>{v}</div></div>
            ))}
            {!Object.keys(intents).length && <div className="empty">Sin datos.</div>}
          </div>
        </div>
        <div className="card">
          <h3>Notas</h3>
          <p className="muted" style={{lineHeight:1.7}}>Las metricas se calculan sobre las llamadas guardadas en base de datos. La conversion real de venta se marca cuando la tool <code>actualizar_crm</code> registra etapa "venta" (extensible en el grafo).</p>
        </div>
      </div>
    </div>
  )
}

function HistoryView({calls,onSelect}:{calls:CallRow[]; onSelect:(id:string)=>void}) {
  return (
    <div className="card">
      <h3>Historial</h3>
      <table className="table">
        <thead><tr><th>Inicio</th><th>Desde</th><th>Estado</th><th>Intencion</th><th>Outcome</th><th>Resumen</th></tr></thead>
        <tbody>
          {calls.map(c=> (
            <tr key={c.id} onClick={()=>onSelect(c.id)} style={{cursor:'pointer'}}>
              <td>{new Date(c.started_at).toLocaleString()}</td>
              <td>{c.from_number || '-'}</td>
              <td><span className={`badge ${c.status==='active'?'ok':c.status==='transferred'?'warn':''}`}>{c.status}</span></td>
              <td>{c.intent || '-'}</td>
              <td>{c.outcome || '-'}</td>
              <td className="muted">{(c.summary||'').slice(0,90)}</td>
            </tr>
          ))}
          {!calls.length && <tr><td colSpan={6} className="muted">Sin llamadas.</td></tr>}
        </tbody>
      </table>
    </div>
  )
}

function Kpi({label,value,sub}:{label:string;value:string;sub:string}){ return <div className="card"><h3>{label}</h3><div className="metric">{value}</div><div className="metric-sub">{sub}</div></div> }
function Info({label,value}:{label:string;value:string}){ return <div className="trace-step"><div className="trace-time">{label}</div><div className="trace-body"><div className="trace-detail" style={{marginTop:0,color:'var(--ink)'}}>{value}</div></div></div> }
function pct(n:number,total:number){ return total?`${Math.round((n/total)*100)}%`:'0%' }
function countBy(arr:string[]){ const o:Record<string,number>={}; for(const k of arr) o[k]=(o[k]||0)+1; return o }
function labelEvent(t:string){ return ({'call.started':'Llamada iniciada','call.state':'Cambio de estado','call.transcript':'Transcripcion','tool.call':'Tool call','call.transfer':'Transferencia','call.ended':'Llamada finalizada','call.error':'Error'} as any)[t] || t }
function summarize(e:LiveEvent){ const p=e.payload||{}; if(e.type==='call.transcript') return `${p.role}: ${p.text}`; if(e.type==='tool.call') return `${p.name} (${p.status}) ${p.latency_ms||0}ms`; if(e.type==='call.state') return `etapa=${p.stage||'-'} intent=${p.intent||'-'}`; return JSON.stringify(p).slice(0,180) }
