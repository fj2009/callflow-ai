export type CallRow = {
  id: string; twilio_call_sid: string; from_number: string; to_number: string;
  status: string; started_at: string; ended_at: string | null; intent: string;
  outcome: string; sentiment: string; summary: string;
};
export type MessageRow = { id: string; role: string; content: string; created_at: string; meta: any };
export type ToolRow = { id: string; name: string; arguments: any; result: any; status: string; latency_ms: number; created_at: string };
export type CallDetail = { call: CallRow; messages: MessageRow[]; tool_calls: ToolRow[] };

const BASE = '';

async function j(r: Response) { if (!r.ok) throw new Error(await r.text()); return r.json(); }

export async function getConfig() { return j(await fetch(`${BASE}/api/config`)); }
export async function listCalls(): Promise<CallRow[]> { const r = await fetch(`${BASE}/api/calls`); return r.ok ? r.json() : []; }
export async function getCall(id: string): Promise<CallDetail> { return j(await fetch(`${BASE}/api/calls/${id}`)); }
export async function getSetup() { return j(await fetch(`${BASE}/api/setup/config`)); }
export async function getSetupStatus() { return j(await fetch(`${BASE}/api/setup/status`)); }
export async function saveSetup(payload: any) { return j(await fetch(`${BASE}/api/setup/config`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })); }
export async function listNumbers() { return j(await fetch(`${BASE}/api/setup/numbers`)); }
export async function availableNumbers(country='ES', contains='') { return j(await fetch(`${BASE}/api/setup/available-numbers?country=${encodeURIComponent(country)}&contains=${encodeURIComponent(contains)}`)); }
export async function buyNumber(country='ES', contains='') { return j(await fetch(`${BASE}/api/setup/buy-number`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ country_code: country, contains }) })); }
export async function configureWebhooks() { return j(await fetch(`${BASE}/api/setup/configure-webhooks`, { method: 'POST' })); }
export async function testSetup() { return j(await fetch(`${BASE}/api/setup/test`, { method: 'POST' })); }

export async function testCall(to_number: string) { return j(await fetch(`${BASE}/api/setup/test-call`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ to_number }) })); }

export function openEvents(onEvent: (ev: any) => void, callId?: string) {
  const url = callId ? `${BASE}/api/events?call_id=${encodeURIComponent(callId)}` : `${BASE}/api/events`;
  const es = new EventSource(url);
  es.onmessage = (e) => { try { onEvent(JSON.parse(e.data)); } catch {} };
  es.onerror = () => {};
  return () => es.close();
}
