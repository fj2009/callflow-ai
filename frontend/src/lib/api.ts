export type CallRow = {
  id: string; twilio_call_sid: string; from_number: string; to_number: string;
  status: string; started_at: string; ended_at: string | null; intent: string;
  outcome: string; sentiment: string; summary: string;
};
export type MessageRow = { id: string; role: string; content: string; created_at: string; meta: any };
export type ToolRow = { id: string; name: string; arguments: any; result: any; status: string; latency_ms: number; created_at: string };
export type CallDetail = { call: CallRow; messages: MessageRow[]; tool_calls: ToolRow[] };

const BASE = '';

export async function getConfig() {
  const r = await fetch(`${BASE}/api/config`);
  return r.json();
}
export async function listCalls(): Promise<CallRow[]> {
  const r = await fetch(`${BASE}/api/calls`);
  if (!r.ok) return [];
  return r.json();
}
export async function getCall(id: string): Promise<CallDetail> {
  const r = await fetch(`${BASE}/api/calls/${id}`);
  if (!r.ok) throw new Error('No se pudo cargar la llamada');
  return r.json();
}
export function openEvents(onEvent: (ev: any) => void, callId?: string) {
  const url = callId ? `${BASE}/api/events?call_id=${encodeURIComponent(callId)}` : `${BASE}/api/events`;
  const es = new EventSource(url);
  es.onmessage = (e) => { try { onEvent(JSON.parse(e.data)); } catch {} };
  es.onerror = () => { /* navegador reconecta solo */ };
  return () => es.close();
}
