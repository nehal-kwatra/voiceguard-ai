import Link from "next/link";

type Section = "overview" | "audits" | "violations";

export function Sidebar({ active }: { active: Section }) {
  return (
    <aside className="sidebar">
      <div className="brand"><span className="brand-mark">Y</span> VoiceGuard</div>
      <div className="side-label">Monitor</div>
      <nav className="nav">
        <Link className={active === "overview" ? "active" : ""} href="/">Overview</Link>
        <Link className={active === "audits" ? "active" : ""} href="/audits">Audits</Link>
        <Link className={active === "violations" ? "active" : ""} href="/violations">Violations</Link>
      </nav>
      <div className="side-label">System</div>
      <div className="muted" style={{ padding: "0 12px", fontSize: 13 }}>Policy v2026-01</div>
    </aside>
  );
}

