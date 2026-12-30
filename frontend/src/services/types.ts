export type ResultStatus = "low" | "normal" | "high" | "unknown";

export interface LabResultRecord {
  id: string;
  patient_id: string;
  timestamp: string;
  test_name: string;
  standardized_test_name: string;
  value: number;
  unit: string;
  reference_low: number | null;
  reference_high: number | null;
  status: ResultStatus;
  specimen_type: string;
  source: string;
  is_synthetic: boolean;
}

export interface DashboardSummary {
  total_tests: number;
  counts: Record<ResultStatus, number>;
  distinct_tests: string[];
  has_synthetic_data: boolean;
}

export interface StatSummary {
  test_name: string;
  n: number;
  mean: number;
  median: number;
  std: number;
  min: number;
  max: number;
  latest_value: number | null;
  latest_status: ResultStatus | null;
}

export interface ChangeSummary {
  test_name: string;
  period: string;
  first_value: number;
  last_value: number;
  absolute_change: number;
  percent_change: number;
  direction: string;
  data_sufficiency: string;
}

export interface ExperimentProposal {
  experiment_id: string;
  target_test: string;
  task_type: string;
  candidate_features: string[];
  n_available_rows: number;
  data_sufficiency_warning: string | null;
  recommended_metrics: string[];
  dataset_is_synthetic: boolean;
}

export interface ModelResult {
  model_name: string;
  mae: number;
  rmse: number;
  r2: number;
}

export interface ExperimentResult {
  experiment_id: string;
  prediction_id: string;
  target_test: string;
  features_used: string[];
  model_results: ModelResult[];
  best_model: string;
  predicted_value: number | null;
  input_values: Record<string, number> | null;
  dataset_is_synthetic: boolean;
  disclaimer: string;
}

export interface FeatureContribution {
  feature: string;
  contribution: number;
}

export interface ExplanationResult {
  prediction_id: string;
  method: string;
  predicted_value: number;
  contributions: FeatureContribution[];
  note: string;
}

export interface AgentAction {
  type: string;
  payload: Record<string, unknown>;
}

export interface ToolTrace {
  tool_name: string;
  arguments: Record<string, unknown>;
  result_summary: string;
}

export interface ChatMessage {
  role: "user" | "assistant" | "tool";
  content: string;
}

export interface ChatResponse {
  message: string;
  actions: AgentAction[];
  tool_trace: ToolTrace[];
  used_llm: boolean;
}

export interface ReportSection {
  title: string;
  content: string;
  is_medical_conclusion: boolean;
}

export interface ReportResponse {
  generated_at: string;
  sections: ReportSection[];
  limitations: string;
}

// ---------------------------------------------------------------------------
// Upload / ingestion
// ---------------------------------------------------------------------------

export interface UploadResponse {
  accepted: number;
  rejected: number;
  unrecognized_columns: string[];
  warnings: string[];
  results: LabResultRecord[];
}