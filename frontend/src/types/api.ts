// Mirror of backend/app/schemas.py. Keep these in sync by hand until step 3
// when we'll likely auto-generate from the OpenAPI doc.

export type SeverityLevel = "critical" | "high" | "medium" | "low" | "info";

export type ClauseType =
  | "non_compete"
  | "non_solicitation"
  | "arbitration"
  | "jurisdiction"
  | "ip_assignment"
  | "confidentiality"
  | "termination"
  | "auto_renewal"
  | "payment"
  | "liability_limitation"
  | "indemnification"
  | "warranty"
  | "data_collection"
  | "data_sharing"
  | "governing_law"
  | "amendment"
  | "severability"
  | "force_majeure"
  | "other";

export type RiskCategory =
  | "financial"
  | "employment"
  | "privacy"
  | "ip"
  | "liability"
  | "compliance"
  | "operational";

export interface SourceCitation {
  page: number;
  char_start: number;
  char_end: number;
  quote: string;
}

export interface BenchmarkHit {
  contract_id: string;
  clause_type: ClauseType;
  excerpt: string;
  similarity: number;
  delta_explanation: string;
}

export interface ConsequenceScenario {
  trigger: string;
  timeline: string;
  impact: string;
  estimated_cost: string | null;
}

export interface Risk {
  id: string;
  severity: SeverityLevel;
  category: RiskCategory;
  title: string;
  plain_language: string;
  lawyer_view: string;
  adversary_view: string;
  synthesis: string;
  consequences: ConsequenceScenario[];
  citations: SourceCitation[];
  benchmark_hits: BenchmarkHit[];
  redline_suggestion: string | null;
}

export interface Clause {
  id: string;
  type: ClauseType;
  heading: string | null;
  text: string;
  citation: SourceCitation;
  risks: Risk[];
}

export interface DocumentMeta {
  filename: string;
  page_count: number;
  word_count: number;
  sha256: string;
}

export interface AnalyzeResponse {
  document: DocumentMeta;
  overall_severity: SeverityLevel;
  summary: string;
  clauses: Clause[];
}
