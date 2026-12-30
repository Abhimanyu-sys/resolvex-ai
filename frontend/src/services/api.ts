import type { AgentRunRecord, ApprovalRecord, CaseRecord, CaseEvent, NewCase, SessionUser, SupplierMessageRecord, CaseDocumentRecord } from '../types';

const BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = sessionStorage.getItem('resolvex_access_token');
  const headers = new Headers(init.headers || {});
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) headers.set('Authorization', `Bearer ${token}`);

  const response = await fetch(`${BASE}${path}`, { ...init, headers });
  if (!response.ok) {
    const body = await response.text();
    let detail = body;
    try {
      const parsed = JSON.parse(body) as { detail?: string };
      detail = parsed.detail || body;
    } catch {
      detail = body || response.statusText;
    }
    throw new Error(`${response.status}: ${detail}`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  login: async (email: string, password: string) => {
    const body = new URLSearchParams({ username: email, password });
    const response = await fetch(`${BASE}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body,
    });
    if (!response.ok) {
      const text = await response.text();
      throw new Error(`${response.status}: ${text}`);
    }
    return response.json() as Promise<{ access_token: string; token_type: string }>;
  },
  demoLogin: async () => {
    const response = await fetch(`${BASE}/api/demo/login`, { method: 'POST' });
    if (!response.ok) {
      throw new Error(response.status === 404 ? 'Demo mode is not enabled on this server.' : `${response.status}: ${await response.text()}`);
    }
    return response.json() as Promise<{ access_token: string; token_type: string }>;
  },
  register: (payload: { email: string; full_name: string; password: string }) =>
    request<SessionUser>('/api/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  me: () => request<SessionUser>('/api/auth/me'),
  cases: () => request<CaseRecord[]>('/api/cases'),
  case: (id: number) => request<CaseRecord>(`/api/cases/${id}`),
  events: (id: number) => request<CaseEvent[]>(`/api/cases/${id}/events`),
  messages: (id: number) => request<SupplierMessageRecord[]>(`/api/cases/${id}/messages`),
  agentRuns: (id: number) => request<AgentRunRecord[]>(`/api/cases/${id}/agent-runs`),
  documents: (id: number) => request<CaseDocumentRecord[]>(`/api/cases/${id}/documents`),
  analyzeDocuments: (id: number) => request<{ documents_analyzed: number; extracted_documents: Array<{ document_id: number; document_type: string; filename: string; fields: Record<string, unknown> }>; warnings: Array<{ code: string; message: string }>; candidate_case_values: Record<string, number | null>; auto_applied: boolean; requires_human_verification: boolean }>(`/api/cases/${id}/analyze-documents`, { method: 'POST' }),
  uploadDocument: (id: number, documentType: string, file: File) => {
    const body = new FormData();
    body.append('document_type', documentType);
    body.append('file', file);
    return request<{ id: number; extraction_status: string; extracted_text: string; extraction_note: string | null; requires_human_review: boolean }>(`/api/cases/${id}/documents`, { method: 'POST', body });
  },
  createCase: (payload: NewCase) => request<CaseRecord>('/api/cases', { method: 'POST', body: JSON.stringify(payload) }),
  run: (id: number) => request(`/api/cases/${id}/run`, { method: 'POST' }),
  supplierResponse: (id: number, message: string) =>
    request(`/api/cases/${id}/supplier-response`, { method: 'POST', body: JSON.stringify({ message }) }),
  prepareResolution: (id: number) =>
    request<{ approval_id: number; status: string; proposal: string; already_prepared: boolean }>(`/api/cases/${id}/prepare-resolution`, { method: 'POST' }),
  approvals: () => request<ApprovalRecord[]>('/api/approvals'),
  decide: (id: number, decision: 'approved' | 'rejected', comment: string) =>
    request(`/api/approvals/${id}/decision`, { method: 'POST', body: JSON.stringify({ decision, comment }) }),
};
