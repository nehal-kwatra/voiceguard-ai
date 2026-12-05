"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Sidebar } from "@/app/components/sidebar";
import { api } from "@/lib/api";
import type { Alert, AuditResult } from "@/lib/types";

export default function CallDetail() {
  const params = useParams<{ callId: string }>();
  const [audit, setAudit] = useState<AuditResult | null>(null);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { if (params.callId) Promise.all([api.audit(params.callId), api.alerts(params.callId)]).then(([result, nextAlerts]) => { setAudit(result); setAlerts(nextAlerts); }).catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Unable to load call")); }, [params.callId]);

  return <div className="shell"><Sidebar active="overview" /><main className="main"><Link className="back" href="/">← Back to overview</Link><header className="topbar"><div><h1>Call investigation</h1><p className="subtitle mono">{params.callId}</p></div></header>{error && <div className="error">{error}</div>}{audit && <><section className="metrics"><Metric label="Risk score" value={audit.risk_score} foot="Explainable score / 100" /><Metric label="Violations" value={audit.violations.length} foot="Evidence-linked findings" /><Metric label="Policy" value={audit.policy_version} foot="Deterministic policy version" /><Metric label="Semantic status" value={audit.semantic_status} foot="Optional detector" /></section><div className="detail-grid"><section className="panel"><div className="panel-head"><h2>Violations</h2><span className="panel-note">{audit.violations.length} findings</span></div>{audit.violations.map((violation) => <div className="violation-item" key={violation.code}><span className={`badge ${violation.severity}`}>{violation.severity}</span><span><div className="violation-code">{violation.code}</div><div className="violation-desc">{violation.description}</div>{violation.evidence.map((evidence) => <div className="evidence" key={evidence.message_id}>Message {evidence.sequence}: “{evidence.excerpt}”</div>)}</span></div>)}</section><section className="panel"><div className="panel-head"><h2>Alerts</h2><span className="panel-note">{alerts.length} generated</span></div>{alerts.length ? alerts.map((alert) => <div className="violation-item" key={alert.alert_id}><span className={`badge ${alert.severity}`}>{alert.severity}</span><span><div className="violation-code">{alert.violation_code}</div><div className="violation-desc">Created {new Date(alert.created_at).toLocaleString()}</div></span></div>) : <div className="empty">No high-severity alerts.</div>}</section></div></>}</main></div>;
}

function Metric({ label, value, foot }: { label: string; value: string | number; foot: string }) { return <div className="metric"><div className="metric-label">{label}</div><div className="metric-value">{value}</div><div className="metric-foot">{foot}</div></div>; }

