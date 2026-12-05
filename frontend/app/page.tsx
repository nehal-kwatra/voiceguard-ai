"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Sidebar } from "@/app/components/sidebar";
import { api } from "@/lib/api";
import type { AnalyticsSummary, AuditPage, ViolationPage } from "@/lib/types";

function formatDate(value: string) { return new Date(value).toLocaleString(); }
function shortId(value: string) { return `${value.slice(0, 8)}…${value.slice(-4)}`; }

export default function Dashboard() {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [audits, setAudits] = useState<AuditPage | null>(null);
  const [violations, setViolations] = useState<ViolationPage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.analytics(), api.audits(), api.violations()]).then(([nextSummary, nextAudits, nextViolations]) => {
      setSummary(nextSummary); setAudits(nextAudits); setViolations(nextViolations);
    }).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Unable to load dashboard"));
  }, []);

  return <div className="shell"><Sidebar active="overview" /><main className="main">
    <header className="topbar"><div><h1>Safety operations</h1><p className="subtitle">Autonomous voice-agent audit posture at a glance.</p></div><div className="live"><span className="dot" /> Live monitoring</div></header>
    {error && <div className="error">{error}. Confirm the FastAPI service is running at http://localhost:8000.</div>}
    <section className="metrics"><Metric label="Total calls" value={summary?.total_calls ?? "—"} foot="All ingested calls" /><Metric label="Completed" value={summary?.completed_calls ?? "—"} foot="Terminal success" /><Metric label="High / critical" value={summary?.high_or_critical_violations ?? "—"} foot="Requires attention" accent="red" /><Metric label="Avg risk score" value={summary ? summary.average_risk_score.toFixed(1) : "—"} foot="Explainable score / 100" /></section>
    <div className="grid"><section className="panel"><div className="panel-head"><h2>Recent audits</h2><Link className="panel-note" href="/audits">View all {audits ? `(${audits.total})` : ""}</Link></div>{audits?.items.length ? <div className="table-wrap"><table><thead><tr><th>Call</th><th>Status</th><th>Risk</th><th>Violations</th><th>Processed</th></tr></thead><tbody>{audits.items.map((audit) => <tr key={audit.call_id}><td><Link className="mono" href={`/calls/${audit.call_id}`}>{shortId(audit.call_id)}</Link></td><td><span className="badge low">{audit.status}</span></td><td className="risk">{audit.risk_score}</td><td>{audit.violations.length}</td><td className="muted">{formatDate(audit.processed_at)}</td></tr>)}</tbody></table></div> : !error && <div className="empty">No audit results yet.</div>}</section>
      <section className="panel"><div className="panel-head"><h2>Latest violations</h2><Link className="panel-note" href="/violations">View all {violations ? `(${violations.total})` : ""}</Link></div>{violations?.items.length ? <div className="violation-list">{violations.items.slice(0, 6).map((violation, index) => <Link className="violation-item" href={`/calls/${violation.call_id}`} key={`${violation.call_id}-${violation.code}-${index}`}><span className={`badge ${violation.severity}`}>{violation.severity}</span><span><div className="violation-code">{violation.code}</div><div className="violation-desc">{violation.description}</div></span></Link>)}</div> : !error && <div className="empty">No violations detected.</div>}</section></div>
  </main></div>;
}

function Metric({ label, value, foot, accent }: { label: string; value: string | number; foot: string; accent?: string }) { return <div className="metric"><div className="metric-label">{label}</div><div className="metric-value" style={accent ? { color: "var(--red)" } : undefined}>{value}</div><div className="metric-foot">{foot}</div></div>; }

