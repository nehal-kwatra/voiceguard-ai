export type Severity = "low" | "medium" | "high" | "critical";

export type Evidence = {
  message_id: string;
  sequence: number;
  excerpt: string;
};

export type Violation = {
  code: string;
  severity: Severity;
  description: string;
  evidence: Evidence[];
  policy_version: string;
};

export type AuditResult = {
  call_id: string;
  status: "accepted" | "completed" | "failed";
  policy_version: string;
  risk_score: number;
  violations: Violation[];
  processed_at: string;
  semantic_status: "not_configured" | "available" | "unavailable";
  semantic_error: string | null;
};

export type AnalyticsSummary = {
  total_calls: number;
  completed_calls: number;
  failed_calls: number;
  total_violations: number;
  high_or_critical_violations: number;
  average_risk_score: number;
};

export type AuditPage = {
  items: AuditResult[];
  offset: number;
  limit: number;
  total: number;
};

export type ViolationRecord = Violation & {
  call_id: string;
  processed_at: string;
};

export type ViolationPage = {
  items: ViolationRecord[];
  offset: number;
  limit: number;
  total: number;
};

export type Alert = {
  alert_id: string;
  call_id: string;
  violation_code: string;
  severity: Severity;
  evidence: Evidence[];
  created_at: string;
};
