export type JobStatus = 'queued' | 'running' | 'completed' | 'failed';

export interface AnalysisJob {
  id: string;
  file_id: string;
  analysis_type: string;
  status: JobStatus;
  progress_pct: number;
  error_message?: string;
  created_at: string;
  completed_at?: string;
}

export interface AnalysisResult {
  id: string;
  job_id: string;
  stats_json: Record<string, unknown>;
  charts_json: Record<string, string>;
  interpretation_text: string;
  recommendations?: string;
}

export interface ValidationErrors {
  errors: string[];
  warnings: string[];
  detected_type?: string;
  suggested_template?: string;
  shape?: { rows: number; columns: number };
}

export interface UploadedFile {
  id: string;
  original_name: string;
  detected_type?: string;
  validation_status: string;
  validation_errors?: ValidationErrors;
  created_at: string;
}
