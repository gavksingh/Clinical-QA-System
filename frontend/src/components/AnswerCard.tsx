import type { QuestionResponse } from "../types/api";

interface Props {
  data: QuestionResponse;
}

function formatAnswer(text: string): string {
  return text
    .replace(
      /\[(\d+)\]/g,
      '<span class="cite-ref">[$1]</span>'
    )
    .split("\n\n")
    .map((p) => `<p>${p}</p>`)
    .join("");
}

export default function AnswerCard({ data }: Props) {
  const { answer, confidence, metadata } = data;

  return (
    <div className="result-card">
      <div className="result-header">
        <h2>Answer</h2>
        <span className={`confidence-badge ${confidence}`}>
          {confidence} confidence
        </span>
      </div>
      <div
        className="answer-body"
        dangerouslySetInnerHTML={{ __html: formatAnswer(answer) }}
      />
      <div className="meta-bar">
        <div className="meta-item">
          <ClockIcon />
          {(metadata.processing_time_ms / 1000).toFixed(1)}s
        </div>
        <div className="meta-item">
          <SourceIcon />
          {metadata.total_sources_found} sources found
        </div>
        <div className="meta-item">
          <BookIcon />
          {metadata.sources_queried.join(", ")}
        </div>
      </div>
    </div>
  );
}

function ClockIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <circle cx="12" cy="12" r="10" />
      <path d="M12 6v6l4 2" />
    </svg>
  );
}

function SourceIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3" />
    </svg>
  );
}

function BookIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M2 3h6a4 4 0 014 4v14a3 3 0 00-3-3H2z" />
      <path d="M22 3h-6a4 4 0 00-4 4v14a3 3 0 013-3h7z" />
    </svg>
  );
}
