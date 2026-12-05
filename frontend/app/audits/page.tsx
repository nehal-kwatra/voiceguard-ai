"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Sidebar } from "@/app/components/sidebar";
import { api } from "@/lib/api";
import type { AuditPage } from "@/lib/types";

function shortId(value: string) { return `${value.slice(0, 8)}…${value.slice(-4)}`; }
function formatDate(value: string) { return new Date(value).toLocaleString(); }

export default function AuditsPage() {
  const [audits, setAudits] = useState<AuditPage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.audits(100).then(setAudits).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Unable to load audits"));
  }, []);

  return <div className="shell"><Sidebar active="audits" /><main className="main">
    <header className="topbar"><div><h1>Audit history</h1><p className="subtitle">Every ingested call and its terminal verification result.</p></div><div className="live"><span className="dot" /> Live monitoring</div></header>
    {error && <div className="error">{error}. Confirm the FastAPI service is running at http://localhost:8000.</div>}
    <section className="panel"><div className="panel-head"><h2>All audits</h2><span className="panel-note">{audits ? `${audits.total} total` : "Loading…"}</span></div>
      {audits?.items.length ? <div className="table-wrap"><table><thead><tr><th>Call</th><th>Status</th><th>Risk</th><th>Violations</th><th>Policy</th><th>Processed</th></tr></thead><tbody>
        {audits.items.map((audit) => <tr key={audit.call_id}><td><Link className="mono" href={`/calls/${audit.call_id}`}>{shortId(audit.call_id)}</Link></td><td><span className={`badge ${audit.status === "failed" ? "high" : "low"}`}>{audit.status}</span></td><td className="risk">{audit.risk_score}</td><td>{audit.violations.length}</td><td className="muted">{audit.policy_version}</td><td className="muted">{formatDate(audit.processed_at)}</td></tr>)}
      </tbody></table></div> : !error && <div className="empty">No audit results yet.</div>}
    </section>
  </main></div>;
}

