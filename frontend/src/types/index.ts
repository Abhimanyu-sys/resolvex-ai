export type SessionUser = {
  id: number;
  email: string;
  full_name: string;
  role: 'admin' | 'operator' | 'reviewer' | 'demo';
  is_active: boolean;
};

export type CaseRecord = {
  id: number;
  supplier_id: number | null;
  purchase_order_id: number | null;
  goods_receipt_id: number | null;
  supplier_invoice_id: number | null;
  supplier_name: string;
  po_number: string;
  po_quantity: number;
  grn_quantity: number;
  invoice_quantity: number;
  unit_price: number;
  currency: string;
  status: string;
  discrepancy_summary: string | null;
  resolution_summary: string | null;
  created_at: string;
  updated_at: string;
};

export type CaseEvent = {
  id: number;
  event_type: string;
  actor: string;
  details: string;
  created_at: string;
};

export type ApprovalRecord = {
  id: number;
  case_id: number;
  status: 'pending' | 'approved' | 'rejected';
  proposal: string;
  comment: string | null;
  created_at: string;
  decided_at: string | null;
};

export type NewCase = {
  supplier_name: string;
  po_number: string;
  po_quantity: number;
  grn_quantity: number;
  invoice_quantity: number;
  unit_price: number;
  currency: string;
};

export type SupplierMessageRecord = {
  id: number;
  direction: 'inbound' | 'outbound';
  channel: string;
  body: string;
  created_at: string;
};

export type AgentRunRecord = {
  id: number;
  agent_name: string;
  execution_status: string;
  input_data: Record<string, unknown> | null;
  output_data: Record<string, unknown> | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
};


export type CaseDocumentRecord = {
  id: number;
  document_type: 'purchase_order' | 'goods_receipt' | 'supplier_invoice';
  original_filename: string;
  mime_type: string | null;
  extraction_status: string;
  extracted_data: { text?: string; note?: string | null; requires_human_review?: boolean } | null;
  uploaded_at: string;
};
