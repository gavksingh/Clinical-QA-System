import type { QuestionRequest, QuestionResponse, HealthResponse } from "../types/api";

const API_BASE = `${import.meta.env.VITE_API_URL || ""}/api/v1`;

export async function askQuestion(req: QuestionRequest): Promise<QuestionResponse> {
  const res = await fetch(`${API_BASE}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) throw new Error("Health check failed");
  return res.json();
}
