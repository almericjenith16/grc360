import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bot,
  Building2,
  CheckCircle2,
  ClipboardCheck,
  FileSpreadsheet,
  FileText,
  FolderOpen,
  LogOut,
  ScrollText,
  Shield,
  ShieldCheck,
  Sparkles,
  Wrench,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiFetch, downloadReport } from './api';

type ModuleKey =
  | 'executive'
  | 'enterprise'
  | 'risks'
  | 'compliance'
  | 'controls'
  | 'audits'
  | 'evidence'
  | 'policies'
  | 'remediations'
  | 'ai'
  | 'governance';

interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  role: string;
  organization_id: number;
  organization_name: string;
}

const MODULES: { key: ModuleKey; label: string; icon: React.ReactNode }[] = [
  { key: 'executive', label: 'Executive Reporting', icon: <BarChart3 className="w-4 h-4" /> },
  { key: 'enterprise', label: 'Enterprise & Assets', icon: <Building2 className="w-4 h-4" /> },
  { key: 'risks', label: 'Risk Management', icon: <AlertTriangle className="w-4 h-4" /> },
  { key: 'compliance', label: 'Compliance Frameworks', icon: <ShieldCheck className="w-4 h-4" /> },
  { key: 'controls', label: 'Security Controls', icon: <Shield className="w-4 h-4" /> },
  { key: 'audits', label: 'Internal Audits', icon: <ClipboardCheck className="w-4 h-4" /> },
  { key: 'evidence', label: 'Evidence Vault', icon: <FolderOpen className="w-4 h-4" /> },
  { key: 'policies', label: 'Policy Management', icon: <ScrollText className="w-4 h-4" /> },
  { key: 'remediations', label: 'Remediation Tracker', icon: <Wrench className="w-4 h-4" /> },
  { key: 'ai', label: 'AI Intelligence Center', icon: <Bot className="w-4 h-4" /> },
  { key: 'governance', label: 'Governance & Logs', icon: <Activity className="w-4 h-4" /> },
];

export default function App() {
  const [token, setToken] = useState<string | null>(localStorage.getItem('grc360_token'));
  const [user, setUser] = useState<AuthUser | null>(null);
  const [demoUsers, setDemoUsers] = useState<{ email: string; full_name: string; role: string }[]>([]);
  const [email, setEmail] = useState('analyst@apexfintech.com');
  const [password, setPassword] = useState('Grc360!DemoUser');
  const [activeModule, setActiveModule] = useState<ModuleKey>('executive');
  const [toast, setToast] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  // Module states
  const [execData, setExecData] = useState<any>(null);
  const [enterprise, setEnterprise] = useState<any>(null);
  const [risks, setRisks] = useState<any[]>([]);
  const [frameworks, setFrameworks] = useState<any[]>([]);
  const [controls, setControls] = useState<any[]>([]);
  const [audits, setAudits] = useState<any[]>([]);
  const [evidence, setEvidence] = useState<any[]>([]);
  const [policies, setPolicies] = useState<any[]>([]);
  const [remediations, setRemediations] = useState<any[]>([]);
  const [aiAnalyses, setAiAnalyses] = useState<any[]>([]);
  const [governance, setGovernance] = useState<any>(null);

  // Form states
  const [newRiskTitle, setNewRiskTitle] = useState('');
  const [newRiskLike, setNewRiskLike] = useState(4);
  const [newRiskImpact, setNewRiskImpact] = useState(5);
  const [aiType, setAiType] = useState('risk_intelligence');
  const [aiInput, setAiInput] = useState('Administrator account lacks Multi-Factor Authentication (MFA) on SSO gateway.');
  const [evTitle, setEvTitle] = useState('');
  const [evControlId, setEvControlId] = useState('1');
  const [evFile, setEvFile] = useState<File | null>(null);
  const [polTitle, setPolTitle] = useState('');
  const [polContent, setPolContent] = useState('');

  const notify = (type: 'ok' | 'err', text: string) => {
    setToast({ type, text });
    setTimeout(() => setToast(null), 4500);
  };

  useEffect(() => {
    apiFetch<{ email: string; full_name: string; role: string }[]>('/api/auth/demo-users', null)
      .then(setDemoUsers)
      .catch(() => {});
  }, []);

  const loadAllData = async (tok: string) => {
    try {
      const meRes = await apiFetch<AuthUser>('/api/auth/me', tok);
      setUser(meRes);
    } catch {
      localStorage.removeItem('grc360_token');
      setToken(null);
      setUser(null);
      return;
    }

    const tryLoad = async (fn: () => Promise<void>) => {
      try {
        await fn();
      } catch {
        // Role-restricted endpoints gracefully stay empty for lower-privilege roles
      }
    };

    await Promise.all([
      tryLoad(async () => setExecData(await apiFetch('/api/reports/summary', tok))),
      tryLoad(async () => setEnterprise(await apiFetch('/api/enterprise/overview', tok))),
      tryLoad(async () => setRisks(await apiFetch('/api/risks', tok))),
      tryLoad(async () => setFrameworks(await apiFetch('/api/compliance/frameworks', tok))),
      tryLoad(async () => setControls(await apiFetch('/api/controls', tok))),
      tryLoad(async () => setAudits(await apiFetch('/api/audits', tok))),
      tryLoad(async () => setEvidence(await apiFetch('/api/evidence', tok))),
      tryLoad(async () => setPolicies(await apiFetch('/api/policies', tok))),
      tryLoad(async () => setRemediations(await apiFetch('/api/remediations', tok))),
      tryLoad(async () => setAiAnalyses(await apiFetch('/api/ai/analyses', tok))),
      tryLoad(async () => setGovernance(await apiFetch('/api/governance/logs', tok))),
    ]);
  };

  useEffect(() => {
    if (token) {
      loadAllData(token);
    }
  }, [token]);

  const handleLogin = async (targetEmail = email) => {
    try {
      const res = await apiFetch<{ access_token: string; user: AuthUser }>('/api/auth/login', null, {
        method: 'POST',
        body: JSON.stringify({ email: targetEmail, password }),
      });
      localStorage.setItem('grc360_token', res.access_token);
      setToken(res.access_token);
      setUser(res.user);
      notify('ok', `Signed in as ${res.user.full_name} (${res.user.role})`);
    } catch (err: any) {
      notify('err', err.message || 'Login failed');
    }
  };

  const logout = () => {
    localStorage.removeItem('grc360_token');
    setToken(null);
    setUser(null);
  };

  const runAction = async (fn: () => Promise<void>, successMsg: string) => {
    try {
      await fn();
      notify('ok', successMsg);
      if (token) await loadAllData(token);
    } catch (err: any) {
      notify('err', err.message || 'Action denied or failed');
    }
  };

  if (!token || !user) {
    return (
      <div className="min-h-screen bg-slate-950 flex items-center justify-center p-6">
        <div className="w-full max-w-2xl bg-slate-900 border border-slate-800 rounded-2xl p-8 shadow-2xl">
          <div className="flex items-center gap-3 mb-2">
            <div className="p-2.5 rounded-xl bg-amber-500/15 border border-amber-500/40 text-amber-400">
              <ShieldCheck className="w-7 h-7" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-white">GRC360 Enterprise Platform</h1>
              <p className="text-sm text-slate-400">AI-Powered Governance, Risk &amp; Compliance Management</p>
            </div>
          </div>

          {toast && (
            <div className={`my-4 p-3 rounded-lg text-sm border ${toast.type === 'ok' ? 'bg-emerald-950/60 border-emerald-700 text-emerald-200' : 'bg-red-950/60 border-red-700 text-red-200'}`}>
              {toast.text}
            </div>
          )}

          <div className="grid md:grid-cols-2 gap-4 mt-6">
            <div>
              <label className="block text-xs font-mono uppercase text-slate-400 mb-1">Work Email</label>
              <input
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-mono uppercase text-slate-400 mb-1">Password</label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white"
              />
            </div>
          </div>

          <button
            onClick={() => handleLogin(email)}
            className="mt-4 w-full py-2.5 rounded-lg bg-amber-500 hover:bg-amber-400 text-slate-950 font-semibold text-sm transition"
          >
            Sign In to GRC360
          </button>

          <div className="mt-6 pt-5 border-t border-slate-800">
            <p className="text-xs font-mono uppercase text-slate-400 mb-3">Quick Role Switcher (8 Backend-Enforced RBAC Roles)</p>
            <div className="grid sm:grid-cols-2 gap-2">
              {demoUsers.map((du) => (
                <button
                  key={du.email}
                  onClick={() => {
                    setEmail(du.email);
                    handleLogin(du.email);
                  }}
                  className="text-left p-2.5 rounded-lg bg-slate-950 hover:bg-slate-800 border border-slate-800 transition"
                >
                  <div className="text-xs font-semibold text-amber-400">{du.role}</div>
                  <div className="text-xs text-slate-400 truncate">{du.email}</div>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex">
      {/* Sidebar */}
      <aside className="w-64 bg-slate-900/90 border-r border-slate-800 flex flex-col shrink-0">
        <div className="p-5 border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="w-6 h-6 text-amber-400" />
            <span className="font-bold text-lg tracking-tight">GRC360</span>
          </div>
          <p className="text-xs text-slate-400 mt-1 truncate">{user.organization_name}</p>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {MODULES.map((m) => (
            <button
              key={m.key}
              onClick={() => setActiveModule(m.key)}
              className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition ${
                activeModule === m.key
                  ? 'bg-amber-500/15 text-amber-300 border border-amber-500/30'
                  : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/60'
              }`}
            >
              {m.icon}
              <span>{m.label}</span>
            </button>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-800 bg-slate-950/60">
          <div className="text-xs font-semibold text-white truncate">{user.full_name}</div>
          <div className="text-xs text-amber-400 font-mono">{user.role}</div>
          <button
            onClick={logout}
            className="mt-3 w-full flex items-center justify-center gap-1.5 py-1.5 rounded-md border border-slate-700 text-xs text-slate-300 hover:bg-slate-800"
          >
            <LogOut className="w-3.5 h-3.5" /> Sign Out / Switch Role
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-6 overflow-y-auto">
        {toast && (
          <div className={`mb-4 p-3 rounded-lg text-sm border flex items-center gap-2 ${toast.type === 'ok' ? 'bg-emerald-950/70 border-emerald-700 text-emerald-200' : 'bg-red-950/70 border-red-700 text-red-200'}`}>
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{toast.text}</span>
          </div>
        )}

        {/* J. Executive Reporting */}
        {activeModule === 'executive' && (
          <div className="space-y-6">
            <div className="flex flex-wrap justify-between items-center gap-4">
              <div>
                <h1 className="text-2xl font-bold">Executive Risk &amp; Compliance Posture</h1>
                <p className="text-sm text-slate-400">Real-time enterprise governance analytics and audit readiness exports.</p>
              </div>
              <div className="flex gap-2">
                <button
                  onClick={() => runAction(() => downloadReport('/api/reports/executive.pdf', 'GRC360_Executive_Report.pdf', token), 'Downloaded Executive PDF Report')}
                  className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-red-600 hover:bg-red-500 text-white text-sm font-semibold"
                >
                  <FileText className="w-4 h-4" /> Export PDF
                </button>
                <button
                  onClick={() => runAction(() => downloadReport('/api/reports/executive.xlsx', 'GRC360_Executive_Report.xlsx', token), 'Downloaded Excel Workbook')}
                  className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold"
                >
                  <FileSpreadsheet className="w-4 h-4" /> Export Excel
                </button>
              </div>
            </div>

            {execData && (
              <>
                <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
                  <StatCard label="Compliance Posture" value={`${execData.summary.compliance_pct}%`} accent="text-amber-400" />
                  <StatCard label="Total Risks" value={execData.summary.total_risks} />
                  <StatCard label="Critical / High Risks" value={execData.summary.high_risks} accent="text-red-400" />
                  <StatCard label="Open Audit Findings" value={execData.summary.open_findings} />
                  <StatCard label="Open Remediations" value={execData.summary.open_remediations} />
                </div>

                <div className="grid lg:grid-cols-2 gap-6">
                  <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
                    <h2 className="font-semibold mb-4">Framework Readiness Scorecard (%)</h2>
                    <div className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={execData.frameworks}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                          <XAxis dataKey="code" stroke="#94a3b8" fontSize={12} />
                          <YAxis stroke="#94a3b8" fontSize={12} domain={[0, 100]} />
                          <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                          <Bar dataKey="readiness_pct" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
                    <h2 className="font-semibold mb-4">Department-Wise Inherent Risk Exposure</h2>
                    <div className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={execData.department_risk}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                          <XAxis dataKey="department" stroke="#94a3b8" fontSize={11} />
                          <YAxis stroke="#94a3b8" fontSize={12} />
                          <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                          <Bar dataKey="avg_inherent" fill="#ef4444" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>
              </>
            )}
          </div>
        )}

        {/* A. Enterprise Management */}
        {activeModule === 'enterprise' && enterprise && (
          <div className="space-y-6">
            <h1 className="text-2xl font-bold">Enterprise Management &amp; Asset Inventory</h1>
            <div className="grid lg:grid-cols-3 gap-4">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                <h2 className="font-semibold text-amber-400 mb-2">Organization</h2>
                <p className="font-medium">{enterprise.organization?.name}</p>
                <p className="text-xs text-slate-400">{enterprise.organization?.industry} &bull; {enterprise.organization?.domain}</p>
                <p className="text-xs text-slate-400 mt-1">Retention: {enterprise.organization?.retention_days} days</p>
              </div>
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 lg:col-span-2">
                <h2 className="font-semibold text-amber-400 mb-2">Departments &amp; Business Units</h2>
                <div className="grid sm:grid-cols-3 gap-2">
                  {enterprise.departments.map((d: any) => (
                    <div key={d.id} className="p-2.5 rounded-lg bg-slate-950 border border-slate-800">
                      <div className="font-medium text-sm">{d.name}</div>
                      <div className="text-xs text-slate-400">{d.business_unit}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
              <h2 className="font-semibold mb-3">Business Asset Inventory</h2>
              <table className="w-full text-sm text-left">
                <thead className="text-xs font-mono text-slate-400 border-b border-slate-800">
                  <tr><th className="py-2">Asset</th><th>Type</th><th>Criticality</th><th>Classification</th></tr>
                </thead>
                <tbody>
                  {enterprise.assets.map((a: any) => (
                    <tr key={a.id} className="border-b border-slate-800/60">
                      <td className="py-2.5 font-medium">{a.name}</td>
                      <td className="text-slate-400">{a.asset_type}</td>
                      <td><span className="px-2 py-0.5 rounded bg-red-500/15 text-red-300 text-xs">{a.criticality}</span></td>
                      <td className="text-slate-400">{a.data_classification}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
              <h2 className="font-semibold mb-3">Organization Users &amp; Roles</h2>
              <table className="w-full text-sm text-left">
                <thead className="text-xs font-mono text-slate-400 border-b border-slate-800">
                  <tr><th className="py-2">Name</th><th>Email</th><th>Role</th><th>MFA</th></tr>
                </thead>
                <tbody>
                  {enterprise.users.map((u: any) => (
                    <tr key={u.id} className="border-b border-slate-800/60">
                      <td className="py-2">{u.full_name}</td>
                      <td className="text-slate-400 font-mono text-xs">{u.email}</td>
                      <td className="text-amber-400">{u.role}</td>
                      <td>{u.mfa_enabled ? 'Enabled' : 'Disabled'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* B. Risk Management */}
        {activeModule === 'risks' && (
          <div className="space-y-6">
            <h1 className="text-2xl font-bold">Enterprise Risk Register &amp; 5&times;5 Heatmap</h1>

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
              <h2 className="font-semibold mb-3">Identify New Risk</h2>
              <div className="grid md:grid-cols-4 gap-3">
                <input
                  value={newRiskTitle}
                  onChange={(e) => setNewRiskTitle(e.target.value)}
                  placeholder="Risk title (e.g., Unpatched API Gateway)"
                  className="md:col-span-2 px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm"
                />
                <select value={newRiskLike} onChange={(e) => setNewRiskLike(Number(e.target.value))} className="px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm">
                  {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>Likelihood: {n}</option>)}
                </select>
                <select value={newRiskImpact} onChange={(e) => setNewRiskImpact(Number(e.target.value))} className="px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm">
                  {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>Impact: {n}</option>)}
                </select>
              </div>
              <button
                onClick={() => runAction(async () => {
                  await apiFetch('/api/risks', token, {
                    method: 'POST',
                    body: JSON.stringify({ title: newRiskTitle, likelihood: newRiskLike, impact: newRiskImpact }),
                  });
                  setNewRiskTitle('');
                }, 'Risk created in register')}
                className="mt-3 px-4 py-2 rounded-lg bg-amber-500 text-slate-950 font-semibold text-sm"
              >
                Record Risk
              </button>
            </div>

            <div className="grid lg:grid-cols-3 gap-6">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
                <h2 className="font-semibold mb-3">5&times;5 Risk Heatmap</h2>
                <div className="grid grid-cols-5 gap-1.5">
                  {[5, 4, 3, 2, 1].map((l) =>
                    [1, 2, 3, 4, 5].map((i) => {
                      const count = risks.filter((r) => r.likelihood === l && r.impact === i).length;
                      const score = l * i;
                      const color = score >= 15 ? 'bg-red-600/70' : score >= 9 ? 'bg-amber-600/60' : 'bg-emerald-700/50';
                      return (
                        <div key={`${l}-${i}`} className={`h-11 rounded flex items-center justify-center text-xs font-mono ${color}`}>
                          {count > 0 ? `${count} (${score})` : score}
                        </div>
                      );
                    })
                  )}
                </div>
                <p className="text-xs text-slate-400 mt-2">Rows: Likelihood (5&rarr;1) &bull; Cols: Impact (1&rarr;5)</p>
              </div>

              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 lg:col-span-2 overflow-x-auto">
                <h2 className="font-semibold mb-3">Risk Register &amp; Workflow Actions</h2>
                <table className="w-full text-sm text-left">
                  <thead className="text-xs font-mono text-slate-400 border-b border-slate-800">
                    <tr><th className="py-2">Code</th><th>Title</th><th>Inherent / Residual</th><th>Status</th><th>Actions</th></tr>
                  </thead>
                  <tbody>
                    {risks.map((r) => (
                      <tr key={r.id} className="border-b border-slate-800/60">
                        <td className="py-2.5 font-mono text-amber-400">{r.code}</td>
                        <td className="pr-3">{r.title}</td>
                        <td className="font-mono text-xs">{r.inherent_score} &rarr; {r.residual_score}</td>
                        <td><span className="px-2 py-0.5 rounded bg-slate-800 text-xs">{r.status}</span></td>
                        <td className="space-x-1 whitespace-nowrap">
                          <button
                            onClick={() => runAction(() => apiFetch(`/api/risks/${r.id}/assess`, token, { method: 'POST', body: JSON.stringify({ likelihood: r.likelihood, impact: r.impact, residual_likelihood: 1, residual_impact: 3, action_plan: 'Mitigate via control mapping' }) }), `Assessed ${r.code}`)}
                            className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-xs"
                          >
                            Assess
                          </button>
                          <button
                            onClick={() => runAction(() => apiFetch(`/api/risks/${r.id}/approve`, token, { method: 'POST', body: JSON.stringify({ decision: 'Approved', comments: 'Approved by Risk Manager' }) }), `Approved ${r.code}`)}
                            className="px-2 py-1 rounded bg-amber-500/20 text-amber-300 hover:bg-amber-500/30 text-xs"
                          >
                            Approve
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* C. Compliance Frameworks */}
        {activeModule === 'compliance' && (
          <div className="space-y-6">
            <h1 className="text-2xl font-bold">Compliance Frameworks &amp; Gap Readiness</h1>
            <p className="text-xs text-amber-300 bg-amber-950/40 border border-amber-800/60 rounded-lg p-3">
              Notice: Framework mappings support compliance readiness and audit preparation; they must be reviewed by a qualified person and do not independently certify an organization or issue a SOC 2 attestation.
            </p>
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
              {frameworks.map((fw) => (
                <div key={fw.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2">
                  <div className="flex justify-between items-center">
                    <span className="font-mono text-xs text-amber-400">{fw.code} v{fw.version}</span>
                    <span className="text-lg font-bold text-white">{fw.readiness_pct}%</span>
                  </div>
                  <h2 className="font-semibold text-base">{fw.name}</h2>
                  <p className="text-xs text-slate-400">{fw.description}</p>
                  <div className="pt-2 border-t border-slate-800 text-xs text-slate-300">
                    Requirements: {fw.requirements_count} &bull; Mapped Controls: {fw.mapped_controls}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* D. Security Controls */}
        {activeModule === 'controls' && (
          <div className="space-y-6">
            <h1 className="text-2xl font-bold">Central Security Control Library</h1>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs font-mono text-slate-400 border-b border-slate-800">
                  <tr><th className="py-2">Code</th><th>Control</th><th>Mapped Requirements</th><th>Status</th><th>Effectiveness</th><th>Auditor Test</th></tr>
                </thead>
                <tbody>
                  {controls.map((c) => (
                    <tr key={c.id} className="border-b border-slate-800/60">
                      <td className="py-2.5 font-mono text-amber-400">{c.control_code}</td>
                      <td>
                        <div className="font-medium">{c.title}</div>
                        <div className="text-xs text-slate-400">{c.description}</div>
                      </td>
                      <td className="font-mono text-xs text-slate-300">{c.mapped_requirements.join(', ') || 'None'}</td>
                      <td>{c.implementation_status}</td>
                      <td>{c.effectiveness}</td>
                      <td>
                        <button
                          onClick={() => runAction(() => apiFetch(`/api/controls/${c.id}/test`, token, { method: 'POST', body: JSON.stringify({ audit_id: audits[0]?.id || 1, procedure: 'Sample inspection & IdP check', result: 'Effective' }) }), `Tested ${c.control_code} as Effective`)}
                          className="px-2.5 py-1 rounded bg-emerald-600/25 text-emerald-300 hover:bg-emerald-600/40 text-xs"
                        >
                          Mark Effective
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* E. Internal Audits */}
        {activeModule === 'audits' && (
          <div className="space-y-6">
            <h1 className="text-2xl font-bold">Internal Audit Management</h1>
            {audits.map((a) => (
              <div key={a.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
                <div className="flex justify-between items-start">
                  <div>
                    <h2 className="font-semibold text-lg">{a.title}</h2>
                    <p className="text-xs text-slate-400">Scope: {a.scope} &bull; Scheduled: {a.scheduled_date}</p>
                  </div>
                  <span className="px-2.5 py-1 rounded bg-amber-500/15 text-amber-300 text-xs font-mono">{a.status}</span>
                </div>
                <div>
                  <h3 className="text-xs font-mono uppercase text-slate-400 mb-2">Audit Findings</h3>
                  <div className="space-y-2">
                    {a.findings.map((f: any) => (
                      <div key={f.id} className="p-3 rounded-lg bg-slate-950 border border-slate-800 flex justify-between items-center">
                        <div>
                          <div className="font-medium text-sm">{f.title}</div>
                          <div className="text-xs text-slate-400">{f.observation}</div>
                        </div>
                        <span className="px-2 py-0.5 rounded bg-red-500/15 text-red-300 text-xs">{f.severity} &bull; {f.status}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* F. Evidence Vault */}
        {activeModule === 'evidence' && (
          <div className="space-y-6">
            <h1 className="text-2xl font-bold">Evidence Vault &amp; Control Mapping</h1>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
              <h2 className="font-semibold mb-3">Upload Compliance Evidence</h2>
              <div className="grid md:grid-cols-3 gap-3">
                <input value={evTitle} onChange={(e) => setEvTitle(e.target.value)} placeholder="Evidence title (e.g., Admin MFA Policy Export)" className="px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm" />
                <select value={evControlId} onChange={(e) => setEvControlId(e.target.value)} className="px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm">
                  {controls.map((c) => <option key={c.id} value={c.id}>{c.control_code} — {c.title}</option>)}
                </select>
                <input type="file" onChange={(e) => setEvFile(e.target.files?.[0] || null)} className="text-xs text-slate-300 self-center" />
              </div>
              <button
                onClick={() => runAction(async () => {
                  const fd = new FormData();
                  fd.append('title', evTitle || 'Control Evidence Artifact');
                  fd.append('category', 'Configuration Export');
                  fd.append('control_id', evControlId);
                  fd.append('summary', 'Uploaded via GRC360 Evidence Vault');
                  if (evFile) fd.append('file', evFile);
                  await apiFetch('/api/evidence', token, { method: 'POST', body: fd });
                  setEvTitle('');
                }, 'Evidence uploaded & mapped to control')}
                className="mt-3 px-4 py-2 rounded-lg bg-amber-500 text-slate-950 font-semibold text-sm"
              >
                Upload Evidence
              </button>
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
              <table className="w-full text-sm text-left">
                <thead className="text-xs font-mono text-slate-400 border-b border-slate-800">
                  <tr><th className="py-2">Title</th><th>File</th><th>Expires</th><th>Status</th><th>Auditor Action</th></tr>
                </thead>
                <tbody>
                  {evidence.map((ev) => (
                    <tr key={ev.id} className="border-b border-slate-800/60">
                      <td className="py-2.5 font-medium">{ev.title}</td>
                      <td className="font-mono text-xs text-slate-400">{ev.file_name}</td>
                      <td className="text-xs text-slate-400">{ev.expires_at}</td>
                      <td>{ev.status}</td>
                      <td>
                        <button
                          onClick={() => runAction(() => apiFetch(`/api/evidence/${ev.id}/review`, token, { method: 'POST', body: JSON.stringify({ decision: 'Approved', notes: 'Verified by auditor' }) }), `Approved evidence #${ev.id}`)}
                          className="px-2.5 py-1 rounded bg-emerald-600/25 text-emerald-300 text-xs"
                        >
                          Approve
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* G. Policy Management */}
        {activeModule === 'policies' && (
          <div className="space-y-6">
            <h1 className="text-2xl font-bold">Policy Management Lifecycle</h1>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
              <h2 className="font-semibold">Draft New Security Policy</h2>
              <input value={polTitle} onChange={(e) => setPolTitle(e.target.value)} placeholder="Policy title" className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm" />
              <textarea value={polContent} onChange={(e) => setPolContent(e.target.value)} placeholder="Policy statement & obligations..." rows={3} className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm" />
              <button
                onClick={() => runAction(async () => {
                  await apiFetch('/api/policies', token, { method: 'POST', body: JSON.stringify({ title: polTitle, content: polContent }) });
                  setPolTitle('');
                  setPolContent('');
                }, 'Policy drafted')}
                className="px-4 py-2 rounded-lg bg-amber-500 text-slate-950 font-semibold text-sm"
              >
                Create Draft Policy
              </button>
            </div>

            <div className="grid md:grid-cols-2 gap-4">
              {policies.map((p) => (
                <div key={p.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
                  <div className="flex justify-between items-start">
                    <div>
                      <h3 className="font-semibold">{p.title}</h3>
                      <p className="text-xs text-slate-400">v{p.current_version} &bull; {p.category}</p>
                    </div>
                    <span className="px-2 py-0.5 rounded bg-slate-800 text-xs">{p.status}</span>
                  </div>
                  <p className="text-xs text-slate-300">{p.versions[p.versions.length - 1]?.content}</p>
                  <div className="flex gap-2">
                    <button
                      onClick={() => runAction(() => apiFetch(`/api/policies/${p.id}/review`, token, { method: 'POST', body: JSON.stringify({ comments: 'Ready for approval' }) }), `Submitted ${p.title} for review`)}
                      className="px-2.5 py-1 rounded bg-slate-800 text-xs"
                    >
                      Submit Review
                    </button>
                    <button
                      onClick={() => runAction(() => apiFetch(`/api/policies/${p.id}/publish`, token, { method: 'POST', body: JSON.stringify({ comments: 'Approved & published' }) }), `Published ${p.title}`)}
                      className="px-2.5 py-1 rounded bg-amber-500/20 text-amber-300 text-xs"
                    >
                      Approve &amp; Publish
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* H. Remediation Tracker */}
        {activeModule === 'remediations' && (
          <div className="space-y-6">
            <h1 className="text-2xl font-bold">Remediation Actions &amp; Closure Verification</h1>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs font-mono text-slate-400 border-b border-slate-800">
                  <tr><th className="py-2">Action</th><th>Priority</th><th>Due Date</th><th>Status</th><th>Verified</th><th>Workflow</th></tr>
                </thead>
                <tbody>
                  {remediations.map((rm) => (
                    <tr key={rm.id} className="border-b border-slate-800/60">
                      <td className="py-2.5 font-medium">{rm.title}</td>
                      <td><span className="px-2 py-0.5 rounded bg-red-500/15 text-red-300 text-xs">{rm.priority}</span></td>
                      <td className="font-mono text-xs text-slate-400">{rm.due_date}</td>
                      <td>{rm.status}</td>
                      <td>{rm.verified_by_auditor ? 'Auditor Verified' : 'Pending'}</td>
                      <td className="space-x-1 whitespace-nowrap">
                        <button
                          onClick={() => runAction(() => apiFetch(`/api/remediations/${rm.id}/update`, token, { method: 'POST', body: JSON.stringify({ status: 'Remediated', note: 'MFA enforced across admin accounts' }) }), 'Marked Remediated')}
                          className="px-2 py-1 rounded bg-slate-800 text-xs"
                        >
                          Mark Remediated
                        </button>
                        <button
                          onClick={() => runAction(() => apiFetch(`/api/remediations/${rm.id}/verify`, token, { method: 'POST' }), 'Auditor verified closure!')}
                          className="px-2 py-1 rounded bg-emerald-600/25 text-emerald-300 text-xs"
                        >
                          Auditor Verify
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* I. AI Intelligence Center */}
        {activeModule === 'ai' && (
          <div className="space-y-6">
            <div>
              <h1 className="text-2xl font-bold flex items-center gap-2"><Sparkles className="w-6 h-6 text-amber-400" /> AI Intelligence Center</h1>
              <p className="text-xs text-amber-300 mt-1">All AI-generated conclusions are treated as recommendations until reviewed and approved by a human analyst.</p>
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
              <div className="grid md:grid-cols-3 gap-3">
                <select value={aiType} onChange={(e) => setAiType(e.target.value)} className="px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm">
                  <option value="risk_intelligence">AI Risk Intelligence</option>
                  <option value="evidence_assistant">AI Evidence Assistant</option>
                  <option value="compliance_gap_assistant">AI Compliance Gap Assistant</option>
                  <option value="audit_assistant">AI Audit Assistant</option>
                  <option value="draft_report">Draft Executive Report</option>
                </select>
                <input value={aiInput} onChange={(e) => setAiInput(e.target.value)} className="md:col-span-2 px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm" />
              </div>
              <button
                onClick={() => runAction(() => apiFetch('/api/ai/analyze', token, { method: 'POST', body: JSON.stringify({ assistant_type: aiType, prompt_input: aiInput }) }), 'AI analysis generated (Pending Human Review)')}
                className="px-4 py-2 rounded-lg bg-amber-500 text-slate-950 font-semibold text-sm"
              >
                Generate AI Recommendation
              </button>
            </div>

            <div className="space-y-4">
              {aiAnalyses.map((a) => (
                <div key={a.id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
                  <div className="flex justify-between items-center">
                    <span className="font-mono text-xs text-amber-400">{a.assistant_type} &bull; {a.model_used}</span>
                    <span className="px-2 py-0.5 rounded bg-slate-800 text-xs font-mono">{a.review_status}</span>
                  </div>
                  <p className="text-sm text-slate-200">{a.output_summary}</p>
                  <div className="grid md:grid-cols-2 gap-2">
                    {a.recommendations.map((rec: any) => (
                      <div key={rec.id} className="p-3 rounded-lg bg-slate-950 border border-slate-800 text-xs">
                        <div className="font-semibold text-amber-300">{rec.type}: {rec.title}</div>
                        <div className="text-slate-400 mt-1">{rec.rationale}</div>
                      </div>
                    ))}
                  </div>
                  {a.review_status === 'PENDING_REVIEW' && (
                    <div className="flex gap-2">
                      <button
                        onClick={() => runAction(() => apiFetch(`/api/ai/analyses/${a.id}/review`, token, { method: 'POST', body: JSON.stringify({ decision: 'APPROVED' }) }), 'AI recommendation approved by analyst')}
                        className="px-3 py-1.5 rounded bg-emerald-600/25 text-emerald-300 text-xs font-semibold"
                      >
                        Approve Recommendation
                      </button>
                      <button
                        onClick={() => runAction(() => apiFetch(`/api/ai/analyses/${a.id}/review`, token, { method: 'POST', body: JSON.stringify({ decision: 'REJECTED' }) }), 'AI recommendation rejected')}
                        className="px-3 py-1.5 rounded bg-red-600/25 text-red-300 text-xs font-semibold"
                      >
                        Reject
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* K. Governance & Logs */}
        {activeModule === 'governance' && governance && (
          <div className="space-y-6">
            <h1 className="text-2xl font-bold">Governance, Approvals &amp; Immutable Activity Logs</h1>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs font-mono text-slate-400 border-b border-slate-800">
                  <tr><th className="py-2">Actor</th><th>Role</th><th>Action</th><th>Resource</th><th>Details</th></tr>
                </thead>
                <tbody>
                  {governance.activity_logs.map((l: any) => (
                    <tr key={l.id} className="border-b border-slate-800/60">
                      <td className="py-2 font-mono text-xs">{l.actor_email}</td>
                      <td className="text-amber-400 text-xs">{l.actor_role}</td>
                      <td className="font-mono text-xs">{l.action}</td>
                      <td className="font-mono text-xs text-slate-300">{l.resource}</td>
                      <td className="text-xs text-slate-400">{l.details}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

function StatCard({ label, value, accent = 'text-white' }: { label: string; value: string | number; accent?: string }) {
  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
      <div className="text-xs font-mono uppercase text-slate-400">{label}</div>
      <div className={`text-2xl font-bold mt-1 ${accent}`}>{value}</div>
    </div>
  );
}
