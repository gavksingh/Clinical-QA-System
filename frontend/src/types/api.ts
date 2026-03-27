export interface QuestionFilters {
  date_range?: string;
  study_status?: string[];
  source_preference?: string;
}

export interface QuestionRequest {
  question: string;
  filters?: QuestionFilters;
}

export interface Citation {
  id: number;
  source: "clinicaltrials" | "pubmed";
  title: string;
  identifier: string;
  url: string;
  snippet: string;
}

export interface ResponseMetadata {
  sources_queried: string[];
  total_sources_found: number;
  processing_time_ms: number;
}

export interface QuestionResponse {
  question_id: string;
  answer: string;
  confidence: "high" | "medium" | "low";
  citations: Citation[];
  metadata: ResponseMetadata;
}

export interface HealthResponse {
  status: string;
  database: string;
  clinicaltrials_api: string;
  pubmed_api: string;
}
