import { useEffect, useMemo, useState } from 'react'
import { motion, AnimatePresence } from 'motion/react'
import { ToolCallCard, ToolCallGroup } from './components/ui/tool-call-card'
import { ThinkingLoader } from './components/ui/thinking-loader'
import { useEvents, type LiveEvent } from './hooks/useEvents'
import { getCall, getConfig, listCalls, type CallDetail, type CallRow } from './lib/api'

type View = 'live' | 'trace' | 'analytics' | 'history'

export function App() {
  const [view, setView] = useState<View>('live')
  const [calls, setCalls] = useState<CallRow[]>([])
  const [selected, setSelected] = useState<string | null>(null)
  const [detail, setDetail] = useState<CallDetail | null>(null)
  const [config, setConfig] = useState<any>({})
  const events = useEvents()

  const refresh = async () => { const rows = await listCalls(); setCalls(rows); if (!selected && rows[0]) setSelected(rows[0].id) }
  useEffect(() => { refresh(); getConfig().then(setConfig).catch(() => {}); }, [])
  useEffect(() => { const t = setInterval(refresh, 5000); return () => clearInterval(t) }, [])
  useEffect(() => {
    // refresco rapido ante eventos relevantes
    const last = events[events.length - 1]
    if (!last) return
    if (['call.started', 'call.ended', 'call.state', 'tool.call', 'call.transcript'].includes(last.type)) refresh()
    if (last.call_id && !selected) setSelected(last.call_id)
  }, [events.length])
  useEffect(() => { if (selected) getCall(selected).then(setDetail).catch(() => setDetail(null)) }, [selected, events.length])

  const liveCalls = calls.filter(c => c.status === 'active')
  const selectedEvents = useMemo(() => events.filter(e => !selected || e.call_id === selected), [events, selected])

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">CF</div>
          <div><h1>CallFlow AI</h1><p>{config.business_name || 'Centro de llamadas IA'}</p></div>
        </div>
        <nav className="nav">
          {([['live','Llamadas en vivo'],['trace','Traza del agente'],['analytics','Analitica'],['history','Historial']] as [View,string][]).map(([k,label]) => (
            <button key={k} data-active={view===k} onClick={() => setView(k)}><span className="dot" />{label}</button>
          ))}
        </nav>
        <div className="side-footer">
          <span className="pill"><span style={{width:6,height:6,borderRadius:9,background:'#7ee787',display:'inline-block'}}/> {config.agent_name || 'Agente'} activo</span>
          <div>OpenAI: {config.has_openai ? 'ok' : 'sin clave'}</div>
          <div>Deepgram: {config.has_deepgram ? 'ok' : 'fallback'}</div>
          <div>ElevenLabs: {config.has_elevenlabs ? 'ok' : 'fallback'}</div>
          <div>Twilio: {config.has_twilio ? 'ok' : 'sin clave'}</div>
        </div>
      </aside>
      <main className="main">
        <header className="page-head">
          <div>
            <h2>{view==='live'?'Llamadas en vivo':view==='trace'?'Traza del agente':view==='analytics'?'Analitica':'Historial de llamadas'}</h2>
            <p>Supervision en tiempo real del agente de voz. Eventos via SSE.</p>
          </div>
          <ThinkingLoader phases={["Escuchando eventos","Sincronizando llamadas","Listo"]} done={events.length>0} doneLabel={(s)=>`Conectado · ${events.length} eventos`} />
        </header>
        <AnimatePresence mode="wait">
          <motion.div key={view} initial={{opacity:0,y:8}} animate={{opacity:1,y:0}} exit={{opacity:0,y:-6}} transition={{duration:.22}}>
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
          {calls.length===0 && <div className="empty">Sin llamadas aun. Llama al numero Twilio o simula via webhook.</div>}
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
  // combina eventos en vivo + persistidos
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
