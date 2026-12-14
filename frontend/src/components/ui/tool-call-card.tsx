"use client";

import {
  Children,
  isValidElement,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type ReactElement,
  type ReactNode,
} from "react";

/*
 * Tool Call Card (affectui, MIT) – vendored locally for CallFlow AI dashboard.
 * Shows agent tool calls: args/result, status, duration, errors.
 */

export type ToolCallStatus = "running" | "success" | "error";

export type ToolCallCardProps = {
  name: string;
  summary?: ReactNode;
  icon?: ReactNode;
  status: ToolCallStatus;
  args?: unknown;
  result?: unknown;
  error?: string;
  startedAt?: number;
  duration?: number;
  defaultOpen?: boolean;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  openOnError?: boolean;
  onRetry?: () => void;
  maxCodeHeight?: number;
  className?: string;
};

export type ToolCallGroupProps = {
  children: ReactNode;
  label?: string;
  runningLabel?: string;
  duration?: number;
  defaultOpen?: boolean;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  className?: string;
};

export function ToolCallCard({
  name, summary, icon, status, args, result, error, startedAt, duration,
  defaultOpen = false, open: openProp, onOpenChange, openOnError = true,
  onRetry, maxCodeHeight = 220, className,
}: ToolCallCardProps) {
  const id = useId();
  const [openState, setOpenState] = useState(defaultOpen);
  const open = openProp ?? openState;
  const setOpen = (next: boolean) => { if (openProp === undefined) setOpenState(next); onOpenChange?.(next); };
  const [prevStatus, setPrevStatus] = useState(status);
  const [autoOpened, setAutoOpened] = useState(false);
  if (status !== prevStatus) {
    setPrevStatus(status);
    if (openProp === undefined && openOnError) {
      if (status === "error" && !openState) { setOpenState(true); setAutoOpened(true); }
      else if (prevStatus === "error" && autoOpened) { setOpenState(false); setAutoOpened(false); }
    }
  }
  const measured = useStopwatch(status === "running", startedAt, false);
  const ms = status === "running" ? (measured ?? 0) : (duration ?? measured);
  const announce = status === "running" ? `${name} running` : status === "success" ? `${name} finished` : `${name} failed${error ? `: ${error}` : ""}`;

  return (
    <div className={["ui-tcl", className].filter(Boolean).join(" ")} data-status={status} data-open={open || undefined}>
      <style href="ui-tool-call" precedence="default">{css}</style>
      <span className="ui-tcl-sr" role="status" aria-live="polite">{announce}</span>
      <button type="button" className="ui-tcl__head" aria-expanded={open} aria-controls={`${id}-body`}
        onClick={() => { setAutoOpened(false); setOpen(!open); }}>
        <span className="ui-tcl__icon" aria-hidden="true">{icon ?? <WrenchIcon />}</span>
        <span className="ui-tcl__main">
          <code className="ui-tcl__name" title={name}>{name}</code>
          {summary != null && <span className="ui-tcl__summary" dir="auto" title={typeof summary === "string" ? summary : undefined}>{summary}</span>}
        </span>
        <span className="ui-tcl__status" key={status}>
          {status === "running" && <Spinner />}
          {status === "success" && <svg className="ui-tcl__ok" viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 8.4 6.6 11.3 12.5 4.9" pathLength={1} /></svg>}
          {status === "error" && <ErrorIcon />}
          <span className="ui-tcl__time">{status === "error" ? "Failed" : ms != null ? formatMs(ms, status === "running") : null}</span>
        </span>
        <Chevron />
      </button>
      <div className="ui-tcl__body" id={`${id}-body`} inert={!open as any}>
        <div className="ui-tcl__clip">
          <div className="ui-tcl__sections">
            {status === "error" && (
              <div className="ui-tcl__error">
                <ErrorIcon />
                <p className="ui-tcl__error-text" dir="auto">{error ?? "The tool call failed."}</p>
                {onRetry && <button type="button" className="ui-tcl__retry" onClick={onRetry}><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.75 8a5.25 5.25 0 1 0 1.6-3.77" /><path d="M2.5 2.5v2.75h2.75" /></svg>Retry</button>}
              </div>
            )}
            {args !== undefined && <CodeSection label="Arguments" value={args} cap={maxCodeHeight} />}
            {result !== undefined ? <CodeSection label="Result" value={result} cap={maxCodeHeight} /> : status === "running" ? (
              <div className="ui-tcl__section"><div className="ui-tcl__section-head"><span className="ui-tcl__label">Result</span></div><p className="ui-tcl__pending">Waiting for result…</p></div>
            ) : null}
            {args === undefined && result === undefined && status === "success" && <p className="ui-tcl__pending">No arguments or result.</p>}
          </div>
        </div>
      </div>
    </div>
  );
}

export function ToolCallGroup({ children, label, runningLabel = "Using tools…", duration, defaultOpen = false, open: openProp, onOpenChange, className }: ToolCallGroupProps) {
  const id = useId();
  const [openState, setOpenState] = useState(defaultOpen);
  const open = openProp ?? openState;
  const calls = Children.toArray(children).filter(isValidElement).map((c) => (c as ReactElement<Partial<ToolCallCardProps>>).props);
  const running = calls.some((c) => c.status === "running");
  const failed = calls.filter((c) => c.status === "error").length;
  const since = calls.reduce<number | undefined>((min, c) => (c.status === "running" && c.startedAt != null && (min == null || c.startedAt < min) ? c.startedAt : min), undefined);
  const measured = useStopwatch(running, since, true);
  const sum = calls.length && calls.every((c) => c.duration != null) ? calls.reduce((t, c) => t + (c.duration ?? 0), 0) : null;
  const ms = running ? measured : (duration ?? sum ?? measured);
  const count = `Used ${calls.length.toLocaleString("en-US")} ${calls.length === 1 ? "tool" : "tools"}`;
  const title = running ? runningLabel : (label ?? count);
  const icons = calls.slice(-3);
  return (
    <div className={["ui-tcl-group", className].filter(Boolean).join(" ")} data-running={running || undefined} data-open={open || undefined}>
      <style href="ui-tool-call" precedence="default">{css}</style>
      <span className="ui-tcl-sr" role="status" aria-live="polite">{running ? runningLabel : `${count}${failed ? `, ${failed} failed` : ""}`}</span>
      <button type="button" className="ui-tcl-group__head" aria-expanded={open} aria-controls={`${id}-list`}
        onClick={() => { if (openProp === undefined) setOpenState(!open); onOpenChange?.(!open); }}>
        <span className="ui-tcl-group__stack" aria-hidden="true">{icons.map((c, i) => <span className="ui-tcl__icon" key={calls.length - icons.length + i}>{c.icon ?? <WrenchIcon />}</span>)}</span>
        <span className="ui-tcl-group__title" key={running ? "busy" : "done"}>
          <span className={running ? "ui-tcl-group__label ui-tcl__shine" : "ui-tcl-group__label"} data-text={title}>{title}</span>
          {!running && failed > 0 && <span className="ui-tcl-group__failed">· {failed} failed</span>}
          {ms != null && <span className="ui-tcl-group__time">· {formatMs(ms, running)}</span>}
        </span>
        <Chevron />
      </button>
      <div className="ui-tcl__body" id={`${id}-list`} inert={!open as any}>
        <div className="ui-tcl__clip"><div className="ui-tcl-group__list">{children}</div></div>
      </div>
    </div>
  );
}

const OPEN_MAX = 640;
function CodeSection({ label, value, cap }: { label: string; value: unknown; cap: number }) {
  const { text, json } = toText(value);
  const pre = useRef<HTMLPreElement>(null);
  const [full, setFull] = useState(false);
  const [height, setHeight] = useState(0);
  useLayoutEffect(() => {
    const el = pre.current; const inner = el?.firstElementChild; if (!el || !inner) return;
    const measure = () => setHeight(el.scrollHeight); measure();
    const ro = new ResizeObserver(measure); ro.observe(inner); return () => ro.disconnect();
  }, [text]);
  const capped = height > cap + 24;
  return (
    <div className="ui-tcl__section">
      <div className="ui-tcl__section-head"><span className="ui-tcl__label">{label}</span><CopyButton text={text} label={label.toLowerCase()} /></div>
      <pre ref={pre} className="ui-tcl__code" data-capped={(capped && !full) || undefined} data-scroll={(capped && full && height > OPEN_MAX) || undefined}
        style={capped ? { maxHeight: full ? Math.min(height, OPEN_MAX) : cap } : undefined}><code>{json ? highlight(text) : text}</code></pre>
      {capped && <button type="button" className="ui-tcl__more" aria-expanded={full} onClick={() => setFull(!full)}>{full ? "Show less" : "Show all"}</button>}
    </div>
  );
}
function CopyButton({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => { if (!copied) return; const t = window.setTimeout(() => setCopied(false), 1400); return () => window.clearTimeout(t); }, [copied]);
  return (
    <button type="button" className="ui-tcl__copy" data-copied={copied || undefined} aria-label={copied ? "Copied" : `Copy ${label}`}
      title={copied ? "Copied" : `Copy ${label}`} onClick={() => copyText(text).then((ok) => ok && setCopied(true))}>
      <svg className="ui-tcl__copy-icon" viewBox="0 0 16 16" aria-hidden="true"><rect x="5.25" y="5.25" width="8" height="8" rx="2" /><path d="M10.75 5.25v-1a1.5 1.5 0 0 0-1.5-1.5h-4.5a2 2 0 0 0-2 2v4.5a1.5 1.5 0 0 0 1.5 1.5h1" /></svg>
      <svg className="ui-tcl__copy-done" viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 8.4 6.6 11.3 12.5 4.9" pathLength={1} /></svg>
    </button>
  );
}
function Spinner() { return <svg className="ui-tcl__spinner" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="5.75" /><path d="M8 2.25a5.75 5.75 0 0 1 5.75 5.75" /></svg>; }
function ErrorIcon() { return <svg className="ui-tcl__err" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6" /><path d="M8 5v3.4M8 10.9v.1" /></svg>; }
function Chevron() { return <svg className="ui-tcl__chevron" viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 6.25 8 9.75l3.5-3.5" /></svg>; }
function WrenchIcon() { return <svg viewBox="0 0 16 16"><path d="M10.2 2.4a3.5 3.5 0 0 0-4.3 4.6L2.6 10.3a1.4 1.4 0 0 0 2 2L7.9 9a3.5 3.5 0 0 0 4.6-4.3l-2 2-1.6-.4-.4-1.6 1.7-2.3Z" /></svg>; }

function useStopwatch(running: boolean, startedAt: number | undefined, accumulate: boolean) {
  const start = useRef<number | null>(null); const base = useRef(0); const [ms, setMs] = useState<number | null>(null);
  useEffect(() => {
    if (!running) { if (start.current !== null) { base.current += Date.now() - start.current; start.current = null; setMs(base.current); } return; }
    if (!accumulate) base.current = 0; start.current = startedAt ?? Date.now();
    const tick = () => setMs(base.current + Date.now() - (start.current ?? Date.now())); tick();
    const t = window.setInterval(tick, 100); return () => window.clearInterval(t);
  }, [running, startedAt, accumulate]);
  return ms;
}
function formatMs(ms: number, live: boolean) {
  if (!live && ms < 1000) return `${Math.max(1, Math.round(ms))}ms`;
  if (ms < 60_000) return `${(Math.floor(ms / 100) / 10).toFixed(1)}s`;
  const s = Math.floor(ms / 1000); if (s < 3600) return `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, "0")}s`;
  const h = Math.floor(s / 3600); if (h < 24) return `${h}h ${String(Math.floor(s / 60) % 60).padStart(2, "0")}m`;
  return `${Math.floor(h / 24)}d ${h % 24}h`;
}
function toText(value: unknown): { text: string; json: boolean } {
  if (typeof value === "string") { const t = value.trim(); if (t.startsWith("{") || t.startsWith("[")) { try { return { text: JSON.stringify(JSON.parse(t), null, 2), json: true }; } catch {} } return { text: value, json: false }; }
  try { const s = JSON.stringify(value, null, 2); return s === undefined ? { text: String(value), json: false } : { text: s, json: true }; } catch { return { text: String(value), json: false }; }
}
const TOKEN = /("(?:[^"\\]|\\.)*")(\s*:)?|\b(?:true|false|null)\b|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g;
function highlight(text: string): ReactNode[] {
  const out: ReactNode[] = []; const re = new RegExp(TOKEN.source, "g"); let last = 0; let m: RegExpExecArray | null;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    if (m[1] && m[2]) { out.push(<span key={m.index} className="ui-tcl__t-key">{m[1]}</span>, m[2]); }
    else { const kind = m[1] ? "str" : /^[tfn]/.test(m[0]) ? "lit" : "num"; out.push(<span key={m.index} className={`ui-tcl__t-${kind}`}>{m[0]}</span>); }
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push(text.slice(last)); return out;
}
async function copyText(text: string) {
  try { await navigator.clipboard.writeText(text); return true; } catch {
    const area = document.createElement("textarea"); area.value = text; area.style.cssText = "position:fixed;opacity:0"; document.body.appendChild(area); area.select(); const ok = document.execCommand("copy"); area.remove(); return ok;
  }
}
const css = `/* affectui tool-call-card (MIT) styles trimmed for brevity - full styles in source */ 
.ui-tcl,.ui-tcl-group{--ui-tcl-ink:#ededed;--ui-tcl-text:#a1a1a1;--ui-tcl-muted:#7c7c7c;--ui-tcl-bg:#161618;--ui-tcl-line:rgba(255,255,255,.1);--ui-tcl-hover:rgba(255,255,255,.035);--ui-tcl-tile:#1d1d20;--ui-tcl-code:#1d1d20;--ui-tcl-ring:#161618;--ui-tcl-red:#ff8a7a;--ui-tcl-red-bg:rgba(255,107,95,.08);--ui-tcl-red-line:rgba(255,107,95,.2);--ui-tcl-key:#ededed;--ui-tcl-str:#4fc3b4;--ui-tcl-num:#f2a15c;--ui-tcl-lit:#cfaef5;--ui-tcl-shine:rgba(255,255,255,.95);--ui-tcl-focus:rgba(77,141,255,.8);--ui-tcl-ease:cubic-bezier(.22,1,.36,1);--ui-tcl-mono:ui-monospace,"SF Mono",Menlo,monospace;box-sizing:border-box;min-width:0;color:var(--ui-tcl-text);font-family:Inter,ui-sans-serif,system-ui,sans-serif;font-size:13.5px;line-height:1.4}
.ui-tcl *,.ui-tcl-group *{box-sizing:border-box}
.ui-tcl{position:relative;border-radius:12px;background:var(--ui-tcl-bg);box-shadow:inset 0 0 0 1px var(--ui-tcl-line)}
.ui-tcl-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.ui-tcl__head{all:unset;box-sizing:border-box;display:flex;align-items:center;gap:10px;width:100%;min-height:44px;padding:8px 10px 8px 9px;border-radius:12px;cursor:pointer}
.ui-tcl__icon{display:grid;place-items:center;flex:none;width:26px;height:26px;border-radius:7px;background:var(--ui-tcl-tile);box-shadow:inset 0 0 0 1px var(--ui-tcl-line);color:var(--ui-tcl-ink)}
.ui-tcl__icon>svg{width:14px;height:14px;fill:none;stroke:currentColor;stroke-width:1.4}
.ui-tcl__main{display:flex;align-items:baseline;gap:8px;flex:1;min-width:0}
.ui-tcl__name{max-width:55%;overflow:hidden;color:var(--ui-tcl-ink);font-family:var(--ui-tcl-mono);font-size:12.5px;font-weight:500;text-overflow:ellipsis;white-space:nowrap}
.ui-tcl__summary{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ui-tcl__status{display:inline-flex;align-items:center;gap:6px;flex:none;color:var(--ui-tcl-muted);font-size:12.5px;font-variant-numeric:tabular-nums}
.ui-tcl[data-status="error"] .ui-tcl__status{color:var(--ui-tcl-red)}
.ui-tcl__status>svg{width:14px;height:14px;flex:none;fill:none;stroke-linecap:round;stroke-linejoin:round}
.ui-tcl__spinner circle{stroke:currentColor;stroke-width:1.6;opacity:.22}.ui-tcl__spinner path{stroke:var(--ui-tcl-ink);stroke-width:1.6}.ui-tcl__spinner{animation:ui-tcl-spin .8s linear infinite}
.ui-tcl__ok{stroke:var(--ui-tcl-ink);stroke-width:1.8}.ui-tcl__err{stroke:var(--ui-tcl-red);stroke-width:1.5}
.ui-tcl__chevron{flex:none;width:14px;height:14px;fill:none;stroke:var(--ui-tcl-muted);stroke-width:1.5;transition:transform 360ms var(--ui-tcl-ease)}
.ui-tcl[data-open]>.ui-tcl__head .ui-tcl__chevron,.ui-tcl-group[data-open]>.ui-tcl-group__head .ui-tcl__chevron{transform:rotate(180deg)}
.ui-tcl__body{display:grid;grid-template-rows:0fr;opacity:0;transition:grid-template-rows 380ms var(--ui-tcl-ease),opacity 240ms ease}
.ui-tcl[data-open]>.ui-tcl__body,.ui-tcl-group[data-open]>.ui-tcl__body{grid-template-rows:1fr;opacity:1}
.ui-tcl__clip{min-height:0;overflow:hidden}.ui-tcl__sections{display:grid;gap:12px;padding:12px;border-top:1px solid var(--ui-tcl-line)}
.ui-tcl__section{display:grid;gap:6px;min-width:0}.ui-tcl__section-head{display:flex;align-items:center;justify-content:space-between;gap:8px}
.ui-tcl__label{color:var(--ui-tcl-muted);font-size:12px;font-weight:500}.ui-tcl__pending{margin:0;color:var(--ui-tcl-muted);font-size:12.5px}
.ui-tcl__copy{all:unset;position:relative;display:grid;place-items:center;width:24px;height:24px;border-radius:6px;color:var(--ui-tcl-muted);cursor:pointer}
.ui-tcl__copy svg{position:absolute;width:14px;height:14px;fill:none;stroke:currentColor;stroke-width:1.4}
.ui-tcl__copy-done{opacity:0}.ui-tcl__copy[data-copied] .ui-tcl__copy-icon{opacity:0}.ui-tcl__copy[data-copied] .ui-tcl__copy-done{opacity:1}
.ui-tcl__code{position:relative;margin:0;padding:10px 12px;overflow:hidden;border-radius:8px;background:var(--ui-tcl-code);box-shadow:inset 0 0 0 1px var(--ui-tcl-line);color:var(--ui-tcl-muted);font-family:var(--ui-tcl-mono);font-size:12px;line-height:1.6;white-space:pre-wrap;overflow-wrap:anywhere}
.ui-tcl__code[data-scroll]{overflow-y:auto}.ui-tcl__t-key{color:var(--ui-tcl-key)}.ui-tcl__t-str{color:var(--ui-tcl-str)}.ui-tcl__t-num{color:var(--ui-tcl-num)}.ui-tcl__t-lit{color:var(--ui-tcl-lit)}
.ui-tcl__more{all:unset;padding:2px 4px;color:var(--ui-tcl-text);font-size:12.5px;cursor:pointer}
.ui-tcl__error{display:flex;align-items:flex-start;gap:8px;padding:9px 10px;border-radius:8px;background:var(--ui-tcl-red-bg);box-shadow:inset 0 0 0 1px var(--ui-tcl-red-line)}
.ui-tcl__error>.ui-tcl__err{flex:none;width:14px;height:14px;margin-top:2px}
.ui-tcl__error-text{flex:1;margin:0;color:var(--ui-tcl-red);font-size:13px;white-space:pre-line}
.ui-tcl__retry{all:unset;display:inline-flex;align-items:center;gap:5px;height:26px;padding:0 10px;border-radius:7px;background:var(--ui-tcl-bg);box-shadow:inset 0 0 0 1px var(--ui-tcl-line);color:var(--ui-tcl-ink);font-size:12.5px;cursor:pointer}
.ui-tcl__retry svg{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:1.5}
.ui-tcl-group__head{all:unset;box-sizing:border-box;display:flex;align-items:center;gap:9px;min-height:36px;padding:4px 10px 4px 5px;border-radius:10px;color:var(--ui-tcl-text);cursor:pointer}
.ui-tcl-group__stack{display:flex}.ui-tcl-group__stack .ui-tcl__icon{width:24px;height:24px}.ui-tcl-group__stack .ui-tcl__icon+.ui-tcl__icon{margin-left:-5px}
.ui-tcl-group__title{display:flex;align-items:baseline;gap:5px;min-width:0;white-space:nowrap}
.ui-tcl-group__label{position:relative;min-width:0;overflow:hidden;text-overflow:ellipsis;font-weight:500}
.ui-tcl-group__failed{color:var(--ui-tcl-red)}.ui-tcl-group__time{color:var(--ui-tcl-muted);font-variant-numeric:tabular-nums}
.ui-tcl-group__list{display:grid;gap:8px;padding-top:8px}
@keyframes ui-tcl-spin{to{transform:rotate(360deg)}}`;
