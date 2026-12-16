// Mirrors backend/app/api/schemas.py. Change both files together.

export interface AppConfig {
  departments: string[];
  file_types: string[];
  max_upload_mb: number;
  admin_password_required: boolean;
}

export interface LibraryDocument {
  id: string;
  name: string;
  file_type: string;
  department: string;
  size_bytes: number;
  status: "processing" | "ready" | "failed";
  error_message: string | null;
  page_count: number | null;
  chunk_count: number;
  flagged_passages: number;
  uploaded_at: string;
}

export interface SearchScope {
  documentId: string;
  department: string;
}

export interface Claim {
  text: string;
  chunk_ids: number[];
}

export interface Evidence {
  chunk_id: number;
  document_id: string;
  document_name: string;
  department: string;
  citation_label: string;
  section_heading: string;
  page_number: number | null;
  content: string;
  bm25_rank: number | null;
  dense_rank: number | null;
  similarity: number | null;
  rrf_score: number;
  relevance: number;
}

export interface Answer {
  status: "answered" | "abstained" | "blocked";
  message: string;
  reason: string;
  claims: Claim[];
  not_covered: string;
  removed_claims: number;
  evidence: Evidence[];
  min_relevance: number;
  min_similarity: number;
  retrieval_ms: number;
  rerank_ms: number;
  generation_ms: number;
  total_ms: number;
  prompt_tokens: number;
  completion_tokens: number;
}

export interface QueryLog {
  id: number;
  created_at: string;
  question: string;
  department: string | null;
  document_id: string | null;
  status: "answered" | "abstained" | "blocked" | "error";
  reason: string;
  answer: string;
  citations: string[];
  top_relevance: number;
  retrieval_ms: number;
  rerank_ms: number;
  generation_ms: number;
  total_ms: number;
  prompt_tokens: number;
  completion_tokens: number;
}

export interface UsageSummary {
  total_queries: number;
  answered: number;
  abstained: number;
  blocked: number;
  errors: number;
  prompt_tokens: number;
  completion_tokens: number;
  avg_retrieval_ms: number;
  avg_answer_ms: number;
}

export interface Activity {
  summary: UsageSummary;
  logs: QueryLog[];
}
