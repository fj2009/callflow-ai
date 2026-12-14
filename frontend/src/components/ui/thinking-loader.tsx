"use client";
import { useEffect, useLayoutEffect, useRef, useState } from "react";

/* Thinking Loader (affectui, MIT) vendored for CallFlow AI. */
export type ThinkingLoaderProps = {
  phases?: string[]; interval?: number; phase?: number; loop?: boolean;
  done?: boolean; doneLabel?: string | ((seconds: number) => string);
  size?: "sm" | "md"; variant?: "pill" | "plain"; className?: string;
};
const DEFAULT_PHASES = ["Pensando", "Buscando contexto", "Consultando herramientas", "Generando respuesta"];
const RAYS = Array.from({ length: 8 }, (_, i) => i);
const took = (s: number) => { if (s < 60) return `${s}s`; const m = Math.floor(s / 60); if (m < 60) return `${m}m ${s % 60}s`; const h = Math.floor(m / 60); return h < 24 ? `${h}h ${String(m % 60).padStart(2, "0")}m` : `${Math.floor(h / 24)}d ${h % 24}h`; };

export function ThinkingLoader({ phases: phasesProp = DEFAULT_PHASES, interval: intervalProp = 2200, phase, loop = false, done = false, doneLabel = (s) => `Respondido en ${took(s)}`, size = "md", variant = "pill", className }: ThinkingLoaderProps) {
  const given = Array.isArray(phasesProp) ? phasesProp.map((p) => String(p ?? "")) : [];
  const phases = given.length ? given : DEFAULT_PHASES.slice(0, 1);
  const interval = Number.isFinite(intervalProp) && intervalProp > 0 ? Math.max(intervalProp, 200) : 2200;
  const [step, setStep] = useState(0); const [started, setStarted] = useState(() => Date.now()); const [seconds, setSeconds] = useState<number | null>(null);
  const elapsed = seconds ?? Math.max(1, Math.round((Date.now() - started) / 1000));
  if (done && seconds === null) setSeconds(elapsed);
  if (!done && seconds !== null) { setSeconds(null); setStarted(Date.now()); setStep(0); }
  useEffect(() => { if (done || (phase !== undefined && Number.isFinite(phase)) || phases.length < 2) return; const id = window.setInterval(() => { setStep((s) => (s + 1 < phases.length ? s + 1 : loop ? 0 : s)); }, interval); return () => window.clearInterval(id); }, [done, phase, phases.length, interval, loop]);
  const wanted = phase !== undefined && Number.isFinite(phase) ? Math.floor(phase) : step;
  const index = Math.min(Math.max(wanted, 0), Math.max(phases.length - 1, 0));
  const label = String((done ? (typeof doneLabel === "function" ? doneLabel(elapsed) : doneLabel) : phases[index]) ?? "");
  const [shown, setShown] = useState({ key: 0, text: label }); const [leaving, setLeaving] = useState<{ key: number; text: string } | null>(null);
  if (label !== shown.text) { setLeaving(shown); setShown({ key: shown.key + 1, text: label }); }
  const root = useRef<HTMLSpanElement>(null); const box = useRef<HTMLSpanElement>(null); const current = useRef<HTMLSpanElement>(null); const measured = useRef(false);
  const doneAtMount = useRef(done); const still = doneAtMount.current && done && shown.key === 0;
  const fit = useRef(() => {}); fit.current = () => {
    const r = root.current, b = box.current, c = current.current; if (!r || !b || !c) return;
    const full = c.scrollWidth + 1; const parent = r.parentElement; const was = { width: b.style.width, transition: b.style.transition };
    b.style.transition = "none"; b.style.width = `${full}px`;
    const pad = parent ? getComputedStyle(parent) : null; const inner = parent && pad ? parent.clientWidth - parseFloat(pad.paddingLeft) - parseFloat(pad.paddingRight) : 0;
    const room = parent ? Math.floor(inner - (r.offsetWidth - b.offsetWidth)) : full; b.style.width = was.width; b.getBoundingClientRect(); b.style.transition = was.transition;
    const cut = room > 0 && full > room; r.toggleAttribute("data-cut", cut); b.style.width = `${cut ? room : full}px`;
  };
  useLayoutEffect(() => { const b = box.current; if (!b || still) return; if (!measured.current) b.style.transition = "none"; fit.current(); if (!measured.current) { b.getBoundingClientRect(); b.style.transition = ""; measured.current = true; } }, [shown.key, still]);
  useEffect(() => { const parent = root.current?.parentElement; if (still || !parent || typeof ResizeObserver === "undefined") return; const ro = new ResizeObserver(() => fit.current()); ro.observe(parent); return () => ro.disconnect(); }, [still]);
  return (
    <span ref={root} className={["ui-tl", className].filter(Boolean).join(" ")} data-size={size} data-variant={variant} data-done={done || undefined} data-still={still || undefined} role="status" aria-live="polite">
      <style href="ui-thinking-loader" precedence="default">{css}</style>
      <span className="ui-tl__icon" aria-hidden="true">
        <svg className="ui-tl__spinner" viewBox="0 0 16 16">{RAYS.map((i) => <line key={i} x1="8" y1="1.75" x2="8" y2="4.75" transform={`rotate(${i * 45} 8 8)`} style={{ animationDelay: `${(i - 8) * 100}ms` }} />)}</svg>
        <svg className="ui-tl__check" viewBox="0 0 16 16"><path d="M3.5 8.4 6.6 11.3 12.5 4.9" pathLength={1} /></svg>
      </span>
      <span ref={box} className="ui-tl__text">
        {leaving && <span key={leaving.key} className="ui-tl__label ui-tl__label--out" aria-hidden="true" dir="auto" onAnimationEnd={() => setLeaving(null)}>{leaving.text}</span>}
        <span key={shown.key} ref={current} className={["ui-tl__label", shown.key > 0 && "ui-tl__label--in", !done && "ui-tl__shine"].filter(Boolean).join(" ")} data-text={shown.text} title={shown.text} dir="auto">{shown.text}</span>
      </span>
    </span>
  );
}
const css = `.ui-tl{--ui-tl-ink:#ededed;--ui-tl-text:#8f8f8f;--ui-tl-ray:#ededed;--ui-tl-bg:#161618;--ui-tl-line:rgba(255,255,255,.1);--ui-tl-shine:rgba(255,255,255,.95);--ui-tl-done:#ededed;--ui-tl-ease:cubic-bezier(.22,1,.36,1);--ui-tl-h:34px;--ui-tl-font:14px;--ui-tl-icon:15px;display:inline-flex;align-items:center;gap:8px;box-sizing:border-box;height:var(--ui-tl-h);padding:0 15px 0 12px;border-radius:999px;background:var(--ui-tl-bg);box-shadow:inset 0 0 0 1px var(--ui-tl-line);color:var(--ui-tl-text);font-family:Inter,ui-sans-serif,system-ui,sans-serif;font-size:var(--ui-tl-font);max-width:100%}
.ui-tl__icon{position:relative;flex:none;width:var(--ui-tl-icon);height:var(--ui-tl-icon)}.ui-tl__icon svg{position:absolute;inset:0;width:100%;height:100%}
.ui-tl__spinner line{stroke:var(--ui-tl-ray);stroke-width:1.6;stroke-linecap:round;opacity:.18;animation:ui-tl-ray .8s linear infinite}
.ui-tl__check{opacity:0;fill:none;stroke:var(--ui-tl-done);stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}.ui-tl__check path{stroke-dasharray:1;stroke-dashoffset:1}
.ui-tl[data-done] .ui-tl__spinner{opacity:0}.ui-tl[data-done] .ui-tl__check{opacity:1}.ui-tl[data-done] .ui-tl__check path{animation:ui-tl-draw 360ms var(--ui-tl-ease) 120ms forwards}
.ui-tl__text{position:relative;display:block;min-width:0;height:1.3em;overflow:hidden;transition:width 460ms var(--ui-tl-ease)}
.ui-tl__label{position:absolute;top:0;left:0;line-height:1.3em;white-space:nowrap}.ui-tl[data-done] .ui-tl__label{color:var(--ui-tl-ink)}
.ui-tl__label--in{animation:ui-tl-in 460ms var(--ui-tl-ease) both}.ui-tl__label--out{animation:ui-tl-out 320ms var(--ui-tl-ease) both}
.ui-tl__shine::after{content:attr(data-text);position:absolute;inset:0;white-space:nowrap;color:transparent;background:linear-gradient(90deg,transparent 38%,var(--ui-tl-shine) 50%,transparent 62%) 100% 0/300% 100% no-repeat;-webkit-background-clip:text;background-clip:text;animation:ui-tl-sweep 1.8s linear infinite;pointer-events:none}
@keyframes ui-tl-ray{0%{opacity:1}100%{opacity:.18}}@keyframes ui-tl-in{from{opacity:0;transform:translateY(70%);filter:blur(3px)}to{opacity:1;transform:none;filter:none}}
@keyframes ui-tl-out{from{opacity:1;transform:none}to{opacity:0;transform:translateY(-70%);filter:blur(3px)}}@keyframes ui-tl-draw{to{stroke-dashoffset:0}}@keyframes ui-tl-sweep{from{background-position:100% 0}to{background-position:0% 0}}`;
