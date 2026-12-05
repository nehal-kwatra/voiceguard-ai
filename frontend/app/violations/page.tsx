"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Sidebar } from "@/app/components/sidebar";
import { api } from "@/lib/api";
import type { ViolationPage } from "@/lib/types";

function shortId(value: string) { return `${value.slice(0, 8)}…${value.slice(-4)}`; }
function formatDate(value: string) { return new Date(value).toLocaleString(); }

export default function ViolationsPage() {
  const [violations, setViolations] = useState<ViolationPage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.violations(100).then(setViolations).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Unable to load violations"));
  }, []);

  return <div className="shell"><Sidebar active="violations" /><main className="main">
    <header className="topbar"><div><h1>Violation review</h1><p className="subtitle">Evidence-linked findings requiring safety and policy review.</p></div><div className="live"><span className="dot" /> Live monitoring</div></header>
    {error && <div className="error">{error}. Confirm the FastAPI service is running at http://localhost:8000.</div>}
    <section className="panel"><div className="panel-head"><h2>Detected violations</h2><span className="panel-note">{violations ? `${violations.total} total` : "Loading…"}</span></div>
      {violations?.items.length ? <div className="violation-list">{violations.items.map((violation, index) => <Link className="violation-item" href={`/calls/${violation.call_id}`} key={`${violation.call_id}-${violation.code}-${index}`}><span className={`badge ${violation.severity}`}>{violation.severity}</span><span><div className="violation-code">{violation.code}</div><div className="violation-desc">{violation.description}</div><div className="muted" style={{ marginTop: 8, fontSize: 12 }}>Call {shortId(violation.call_id)} · Policy {violation.policy_version} · {formatDate(violation.processed_at)}</div>{violation.evidence.map((evidence) => <div className="evidence" key={`${evidence.message_id}-${evidence.sequence}`}>Message {evidence.sequence}: “{evidence.excerpt}”</div>)}</span></Link>)}</div> : !error && <div className="empty">No violations detected.</div>}
    </section>
  </main></div>;
}

