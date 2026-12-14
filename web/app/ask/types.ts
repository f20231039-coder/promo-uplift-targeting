export type Cell = string | number | boolean | null;

export interface AgentAnswer {
  answer: string;
  sql: string | null;
  columns: string[];
  rows: Cell[][];
  blocked: boolean;
  refused: boolean;
  reason: string | null;
  retries: number;
  latency_ms: number;
  model: string;
  provider?: string;
  fallback?: boolean;
}
