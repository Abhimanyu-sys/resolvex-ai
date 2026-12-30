import { FormEvent, useEffect, useMemo, useState } from 'react';
import { Activity, ArrowRight, CheckCircle2, ClipboardList, LogOut, Plus, RefreshCw, ShieldCheck, Sparkles, XCircle } from 'lucide-react';
import { api } from '../services/api';
import type { AgentRunRecord, ApprovalRecord, CaseEvent, CaseRecord, CaseDocumentRecord, NewCase, SessionUser, SupplierMessageRecord } from '../types';
import { StatusPill } from '../components/StatusPill';

const emptyCase: NewCase = {
  supplier_name: '',
  po_number: '',
  po_quantity: 100,
  grn_quantity: 80,
  invoice_quantity: 100,
  unit_price: 10,
  currency: 'USD',
};

function LoginScreen({ onAuthenticated }: { onAuthenticated: (user: SessionUser, token: string) => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [name, setName] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      if (mode === 'register') {
        await api.register({ email, full_name: name, password });
      }
      const result = await api.login(email, password);
      sessionStorage.setItem('resolvex_access_token', result.access_token);
      const user = await api.me();
      onAuthenticated(user, result.access_token);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Authentication failed');
    } finally {
      setBusy(false);
    }
  }

  async function startDemo() {
    setBusy(true);
    setError('');
    try {
      const result = await api.demoLogin();
      sessionStorage.setItem('resolvex_access_token', result.access_token);
      const user = await api.me();
      onAuthenticated(user, result.access_token);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Demo sign-in failed');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-shell">
      <section className="auth-card">
        <div className="brand-mark"><Activity size={22} /></div>
        <div className="eyebrow">AUTONOMOUS BUSINESS EXCEPTION RESOLUTION</div>
        <h1>ResolveX <span>AI</span></h1>
        <p className="muted">Sign in to your procurement exception workspace.</p>
        <div className="auth-tabs">
          <button className={mode === 'login' ? 'selected' : ''} onClick={() => { setMode('login'); setError(''); }}>Sign in</button>
          <button className={mode === 'register' ? 'selected' : ''} onClick={() => { setMode('register'); setError(''); }}>Create operator account</button>
        </div>
        <form onSubmit={submit} className="form-stack">
          {mode === 'register' && <label>Full name<input required minLength={2} maxLength={150} value={name} onChange={event => setName(event.target.value)} placeholder="Your full name" /></label>}
          <label>Email address<input required type="email" value={email} onChange={event => setEmail(event.target.value)} placeholder="you@company.com" /></label>
          <label>Password<input required type="password" minLength={12} value={password} onChange={event => setPassword(event.target.value)} placeholder="At least 12 characters" /></label>
          {error && <div className="error">{error}</div>}
          <button className="primary wide" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'} <ArrowRight size={16} /></button>
        </form>
        <button type="button" className="wide" disabled={busy} onClick={startDemo}>Try the demo with synthetic data <ArrowRight size={16} /></button>
        <p className="auth-note">New accounts receive the operator role. Create the first administrator using the backend setup command.</p>
      </section>
    </main>
  );
}

export default function Dashboard() {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [authChecking, setAuthChecking] = useState(true);
  const [cases, setCases] = useState<CaseRecord[]>([]);
  const [selected, setSelected] = useState<CaseRecord | null>(null);
  const [events, setEvents] = useState<CaseEvent[]>([]);
  const [messages, setMessages] = useState<SupplierMessageRecord[]>([]);
  const [agentRuns, setAgentRuns] = useState<AgentRunRecord[]>([]);
  const [documents, setDocuments] = useState<CaseDocumentRecord[]>([]);
  const [documentAnalysis, setDocumentAnalysis] = useState<{ extracted_documents: Array<{ document_type: string; filename: string; fields: Record<string, unknown> }>; warnings: Array<{ code: string; message: string }>; candidate_case_values: Record<string, number | null>; auto_applied: boolean } | null>(null);
  const [documentType, setDocumentType] = useState<'purchase_order' | 'goods_receipt' | 'supplier_invoice'>('purchase_order');
  const [documentFile, setDocumentFile] = useState<File | null>(null);
  const [approvals, setApprovals] = useState<ApprovalRecord[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState<NewCase>(emptyCase);
  const [supplierMessage, setSupplierMessage] = useState('');
  const [approvalComment, setApprovalComment] = useState('');

  useEffect(() => {
    const token = sessionStorage.getItem('resolvex_access_token');
    if (!token) {
      setAuthChecking(false);
      return;
    }
    api.me()
      .then(setUser)
      .catch(() => sessionStorage.removeItem('resolvex_access_token'))
      .finally(() => setAuthChecking(false));
  }, []);

  async function loadDashboard() {
    if (!user) return;
    setBusy(true);
    try {
      const data = await api.cases();
      setCases(data);
      setSelected(current => current ? data.find(item => item.id === current.id) || null : null);
      if (user.role === 'admin' || user.role === 'reviewer' || user.role === 'demo') {
        setApprovals(await api.approvals());
      } else {
        setApprovals([]);
      }
      setError('');
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Unable to load workspace');
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (user) void loadDashboard();
  }, [user?.id]);

  async function inspect(record: CaseRecord) {
    setSelected(record);
    setDocumentAnalysis(null);
    setError('');
    try {
      const [latest, timeline, messageHistory, runs, caseDocuments] = await Promise.all([api.case(record.id), api.events(record.id), api.messages(record.id), api.agentRuns(record.id), api.documents(record.id)]);
      setSelected(latest);
      setEvents(timeline);
      setMessages(messageHistory);
      setAgentRuns(runs);
      setDocuments(caseDocuments);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Unable to load case details');
    }
  }

  async function createCase(event: FormEvent) {
    event.preventDefault();
    setCreating(true);
    setError('');
    try {
      const created = await api.createCase(form);
      setForm(emptyCase);
      await loadDashboard();
      await inspect(created);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Unable to create case');
    } finally {
      setCreating(false);
    }
  }

  async function uploadDocument(event: FormEvent) {
    event.preventDefault();
    if (!selected || !documentFile) return;
    setBusy(true);
    setError('');
    try {
      await api.uploadDocument(selected.id, documentType, documentFile);
      setDocumentFile(null);
      await inspect(await api.case(selected.id));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Unable to upload document');
    } finally {
      setBusy(false);
    }
  }

  async function analyzeDocuments() {
    if (!selected) return;
    setBusy(true);
    setError('');
    try {
      const result = await api.analyzeDocuments(selected.id);
      setDocumentAnalysis(result);
      setEvents(await api.events(selected.id));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Unable to analyze procurement documents');
    } finally {
      setBusy(false);
    }
  }

  async function runWorkflow() {
    if (!selected) return;
    setBusy(true);
    setError('');
    try {
      await api.run(selected.id);
      const latest = await api.case(selected.id);
      setSelected(latest);
      setEvents(await api.events(selected.id));
      await loadDashboard();
      setSelected(latest);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Workflow failed');
    } finally {
      setBusy(false);
    }
  }

  async function recordSupplierResponse(event: FormEvent) {
    event.preventDefault();
    if (!selected || !supplierMessage.trim()) return;
    setBusy(true);
    setError('');
    try {
      await api.supplierResponse(selected.id, supplierMessage);
      setSupplierMessage('');
      await inspect(await api.case(selected.id));
      await loadDashboard();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Unable to record supplier response');
    } finally {
      setBusy(false);
    }
  }

  async function prepareResolution() {
    if (!selected) return;
    setBusy(true);
    setError('');
    try {
      await api.prepareResolution(selected.id);
      await inspect(await api.case(selected.id));
      await loadDashboard();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Unable to prepare resolution');
    } finally {
      setBusy(false);
    }
  }

  async function decide(approval: ApprovalRecord, decision: 'approved' | 'rejected') {
    setBusy(true);
    setError('');
    try {
      await api.decide(approval.id, decision, approvalComment);
      setApprovalComment('');
      await loadDashboard();
      const current = cases.find(item => item.id === approval.case_id);
      if (current) await inspect(await api.case(current.id));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Unable to record approval decision');
    } finally {
      setBusy(false);
    }
  }

  function logout() {
    sessionStorage.removeItem('resolvex_access_token');
    setUser(null);
    setCases([]);
    setSelected(null);
    setEvents([]);
    setMessages([]);
    setAgentRuns([]);
    setApprovals([]);
  }

  const awaitingApproval = useMemo(() => cases.filter(item => item.status === 'AWAITING_HUMAN_APPROVAL').length, [cases]);
  const discrepancies = useMemo(() => cases.filter(item => Boolean(item.discrepancy_summary)).length, [cases]);

  if (authChecking) return <main className="auth-shell"><div className="loading-card">Checking session…</div></main>;
  if (!user) return <LoginScreen onAuthenticated={setUser} />;

  return (
    <main className="shell">
      <header className="topbar">
        <div>
          <div className="eyebrow">AUTONOMOUS BUSINESS EXCEPTION RESOLUTION</div>
          <h1>ResolveX <span>AI</span></h1>
          <p>Procurement exception command center</p>
        </div>
        <div className="top-actions">
          <div className="user-chip"><span className="avatar">{user.full_name.slice(0, 1).toUpperCase()}</span><span><b>{user.full_name}</b><small>{user.role}</small></span></div>
          <button className="icon-button" onClick={() => void loadDashboard()} disabled={busy} title="Refresh"><RefreshCw size={16} /></button>
          <button className="icon-button" onClick={logout} title="Sign out"><LogOut size={16} /></button>
        </div>
      </header>

      {error && <div className="error global-error">{error}<button onClick={() => setError('')}><XCircle size={15} /></button></div>}

      <section className="stats">
        <div><small>TOTAL CASES</small><strong>{cases.length}</strong><span>All procurement exceptions</span></div>
        <div><small>AWAITING APPROVAL</small><strong>{awaitingApproval}</strong><span>Requires reviewer action</span></div>
        <div><small>DISCREPANCIES</small><strong>{discrepancies}</strong><span>Quantity mismatches identified</span></div>
      </section>

      <section className="workspace-grid">
        <aside className="sidebar-column">
          <div className="panel create-panel">
            <div className="panel-title"><div><span className="section-icon"><Plus size={16} /></span><div><h2>New exception case</h2><p>Enter the PO, GRN and invoice quantities.</p></div></div></div>
            <form className="case-form" onSubmit={createCase}>
              <label>Supplier name<input required maxLength={200} value={form.supplier_name} onChange={e => setForm({ ...form, supplier_name: e.target.value })} placeholder="Northstar Components" /></label>
              <label>Purchase order number<input required maxLength={100} value={form.po_number} onChange={e => setForm({ ...form, po_number: e.target.value })} placeholder="PO-2026-001" /></label>
              <div className="form-two">
                <label>PO quantity<input type="number" required min="1" value={form.po_quantity} onChange={e => setForm({ ...form, po_quantity: Number(e.target.value) })} /></label>
                <label>GRN received<input type="number" required min="0" value={form.grn_quantity} onChange={e => setForm({ ...form, grn_quantity: Number(e.target.value) })} /></label>
              </div>
              <div className="form-two">
                <label>Invoice quantity<input type="number" required min="0" value={form.invoice_quantity} onChange={e => setForm({ ...form, invoice_quantity: Number(e.target.value) })} /></label>
                <label>Unit price<input type="number" required min="0.0001" step="0.0001" value={form.unit_price} onChange={e => setForm({ ...form, unit_price: Number(e.target.value) })} /></label>
              </div>
              <label>Currency<input required minLength={3} maxLength={8} value={form.currency} onChange={e => setForm({ ...form, currency: e.target.value.toUpperCase() })} /></label>
              <button className="primary wide" disabled={creating}>{creating ? 'Creating…' : 'Create case'} <ArrowRight size={15} /></button>
            </form>
          </div>

          <div className="panel case-list-panel">
            <div className="panel-heading"><div><h2>Exception cases</h2><p>{cases.length} cases in workspace</p></div><ClipboardList size={18} /></div>
            {cases.length === 0 ? <div className="empty-state"><ClipboardList size={24} /><p>No cases yet. Create a case to begin reconciliation.</p></div> : <div className="case-list">
              {cases.map(record => <button className={`case-row ${selected?.id === record.id ? 'active' : ''}`} key={record.id} onClick={() => void inspect(record)}>
                <div className="case-row-main"><b>{record.po_number}</b><small>{record.supplier_name}</small><span>Case #{record.id}</span></div>
                <StatusPill status={record.status} />
              </button>)}
            </div>}
          </div>
        </aside>

        <section className="panel detail-panel">
          <div className="panel-heading detail-heading"><div><h2>Case investigation</h2><p>Evidence, workflow actions and audit history</p></div>{selected && <StatusPill status={selected.status} />}</div>
          {!selected ? <div className="empty-detail"><div className="empty-orbit"><Sparkles size={28} /></div><h3>Select a case to inspect</h3><p>Choose an exception from the list or create a new case to view its reconciliation and workflow.</p></div> : <>
            <div className="case-title"><div><div className="eyebrow">CASE #{selected.id}</div><h3>{selected.po_number}</h3><p>{selected.supplier_name} · {selected.currency} {Number(selected.unit_price).toFixed(4)} per unit</p></div><div className="case-actions"><button className="secondary" disabled={busy || selected.status !== 'DOCUMENTS_RECEIVED'} onClick={() => void runWorkflow()}><Activity size={15} /> {busy ? 'Working…' : 'Run reconciliation'}</button><button className="icon-button" onClick={() => void inspect(selected)} title="Reload case"><RefreshCw size={15} /></button></div></div>

            <div className="quantity-grid">
              <div><small>PO ORDERED</small><strong>{selected.po_quantity.toLocaleString()}</strong><span>Ordered quantity</span></div>
              <div><small>GRN RECEIVED</small><strong>{selected.grn_quantity.toLocaleString()}</strong><span>Goods received</span></div>
              <div><small>INVOICE BILLED</small><strong>{selected.invoice_quantity.toLocaleString()}</strong><span>Supplier invoiced</span></div>
            </div>

            <div className="section-block">
              <h4>Reconciliation findings</h4>
              <div className={selected.discrepancy_summary ? 'finding warning-finding' : 'finding'}>{selected.discrepancy_summary || 'Reconciliation has not been run yet.'}</div>
            </div>

            <div className="action-card">
              <div><h4>Procurement documents</h4><p>Upload a PO, goods receipt or supplier invoice. Extracted text is evidence for human review and never changes case quantities automatically.</p></div>
              <form className="inline-form" onSubmit={uploadDocument}>
                <div className="form-two">
                  <label>Document type<select value={documentType} onChange={event => setDocumentType(event.target.value as typeof documentType)}><option value="purchase_order">Purchase order</option><option value="goods_receipt">Goods receipt</option><option value="supplier_invoice">Supplier invoice</option></select></label>
                  <label>PDF or image<input type="file" accept="application/pdf,image/png,image/jpeg" onChange={event => setDocumentFile(event.target.files?.[0] || null)} /></label>
                </div>
                <button className="secondary" disabled={busy || !documentFile}>Upload document</button>
              </form>
              {documents.length > 0 && <div className="message-list">{documents.map(document => <article className="message-record" key={document.id}><div><b>{document.document_type.replaceAll('_', ' ')}</b><small>{document.original_filename} · {document.extraction_status}</small></div><p>{document.extracted_data?.note || (document.extracted_data?.text ? document.extracted_data.text.slice(0, 900) : 'No text extracted. Manual review required.')}</p></article>)}</div>}
              {documents.length > 0 && <button className="secondary" disabled={busy} onClick={() => void analyzeDocuments()}>Analyze uploaded documents</button>}
              {documentAnalysis && <div className="finding"><b>Document intelligence · human verification required</b><p>Candidate values: {JSON.stringify(documentAnalysis.candidate_case_values)}</p>{documentAnalysis.warnings.map((warning, index) => <p key={`${warning.code}-${index}`}>{warning.code}: {warning.message}</p>)}<small>Extracted values are suggestions only. Nothing was automatically applied to the case.</small></div>}
            </div>

            {selected.status === 'AWAITING_SUPPLIER_CLARIFICATION' || selected.status === 'SUPPLIER_RESPONSE_RECEIVED' ? <div className="action-card">
              <div><h4>Supplier clarification</h4><p>Record a simulated inbound supplier response. This does not send an email.</p></div>
              <form className="inline-form" onSubmit={recordSupplierResponse}><textarea required maxLength={5000} value={supplierMessage} onChange={e => setSupplierMessage(e.target.value)} placeholder="Enter the supplier's response…" /><button className="secondary" disabled={busy || !supplierMessage.trim()}>Record response</button></form>
              <button className="primary" disabled={busy || !messages.some(message => message.direction === 'inbound' && message.body.trim())} onClick={() => void prepareResolution()}>Prepare resolution proposal <ArrowRight size={15} /></button>
              {!messages.some(message => message.direction === 'inbound' && message.body.trim()) && <p className="muted">Record a supplier response before preparing a proposal. The response will be included as evidence for human review.</p>}
            </div> : null}

            {selected.resolution_summary && <div className="section-block"><h4>Resolution proposal</h4><div className="proposal-box">{selected.resolution_summary}</div></div>}

            {agentRuns.length > 0 && <div className="section-block"><h4>Agent execution trace</h4><p className="muted">Inspect persisted inputs, structured outputs and failures for each agent run.</p><div className="agent-run-list">{agentRuns.map(run => <details className="agent-run" key={run.id}><summary><span>{run.agent_name}</span><StatusPill status={run.execution_status} /></summary><div className="trace-content"><b>Input</b><pre>{JSON.stringify(run.input_data, null, 2)}</pre><b>Output</b><pre>{JSON.stringify(run.output_data, null, 2)}</pre>{run.error_message && <p className="warning-finding">{run.error_message}</p>}<small>{run.started_at ? `Started ${new Date(run.started_at).toLocaleString()}` : 'Start time unavailable'}{run.completed_at ? ` · Completed ${new Date(run.completed_at).toLocaleString()}` : ''}</small></div></details>)}</div></div>}

            {messages.length > 0 && <div className="section-block"><h4>Supplier communication record</h4><div className="message-list">{messages.map(message => <article className="message-record" key={message.id}><div><b>{message.direction === 'outbound' ? 'Outbound draft' : 'Inbound response'}</b><small>{message.channel} · {new Date(message.created_at).toLocaleString()}</small></div><p>{message.body}</p></article>)}</div></div>}

            <div className="section-block history-block"><h4>Execution history</h4>
              {events.length === 0 ? <p className="muted">No events recorded yet.</p> : <div className="timeline">{events.map(event => <div className="event" key={event.id}><span className="event-dot" /><div><b>{event.event_type.replaceAll('_', ' ')}</b><small>{new Date(event.created_at).toLocaleString()} · {event.actor}</small><p>{event.details}</p></div></div>)}</div>}
            </div>
          </>}
        </section>
      </section>

      {(user.role === 'admin' || user.role === 'reviewer' || user.role === 'demo') && <section className="panel approvals-panel">
        <div className="panel-heading"><div><h2>Human approval queue</h2><p>Reviewers must decide on proposed resolutions.</p></div><ShieldCheck size={19} /></div>
        {approvals.filter(item => item.status === 'pending').length === 0 ? <p className="muted">No pending approvals.</p> : <div className="approval-list">{approvals.filter(item => item.status === 'pending').map(approval => <article className="approval-card" key={approval.id}>
          <div className="approval-meta"><b>Approval #{approval.id} · Case #{approval.case_id}</b><StatusPill status={approval.status} /></div>
          <p>{approval.proposal}</p>
          <input value={approvalComment} onChange={e => setApprovalComment(e.target.value)} placeholder="Optional reviewer comment" maxLength={2000} />
          <div className="approval-actions"><button className="approve-button" disabled={busy} onClick={() => void decide(approval, 'approved')}><CheckCircle2 size={15} /> Approve proposal</button><button className="reject-button" disabled={busy} onClick={() => void decide(approval, 'rejected')}><XCircle size={15} /> Reject proposal</button></div>
        </article>)}</div>}
      </section>}

      <footer>ResolveX AI · Development prototype · Synthetic data only · Financial execution is disabled</footer>
    </main>
  );
}
