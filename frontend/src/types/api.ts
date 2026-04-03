export interface ApiResponse<T> {
  data: T;
  message?: string;
}

export interface ValidationResponse {
  valid: boolean;
  detected_type: string;
  errors: string[];
  warnings: string[];
  suggested_type?: string;
  template_url?: string;
}
