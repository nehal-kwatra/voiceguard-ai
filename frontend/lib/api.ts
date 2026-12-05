import type { Alert, AnalyticsSummary, AuditPage, AuditResult, ViolationPage } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`VoiceGuard API returned ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  analytics: () => getJson<AnalyticsSummary>("/v1/analytics/summary"),
  audits: (limit = 25) => getJson<AuditPage>(`/v1/audits?limit=${limit}`),
  violations: (limit = 25) => getJson<ViolationPage>(`/v1/violations?limit=${limit}`),
  audit: (callId: string) => getJson<AuditResult>(`/v1/calls/${callId}`),
  alerts: (callId: string) => getJson<Alert[]>(`/v1/calls/${callId}/alerts`)
};
