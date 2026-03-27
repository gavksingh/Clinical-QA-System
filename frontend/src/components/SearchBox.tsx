import { useState } from "react";

const EXAMPLES = [
  "Latest trials for metformin in type 2 diabetes?",
  "Safety profile of immunotherapy for melanoma?",
  "Efficacy of GLP-1 agonists for weight loss?",
  "What are current Phase 3 trials for Alzheimer's disease?",
];

const SOURCES = [
  { label: "All Sources", value: "both" },
  { label: "ClinicalTrials.gov", value: "clinicaltrials" },
  { label: "PubMed Only", value: "pubmed" },
];

interface Props {
  onSubmit: (question: string, source: string) => void;
  loading: boolean;
}

export default function SearchBox({ onSubmit, loading }: Props) {
  const [query, setQuery] = useState("");
  const [source, setSource] = useState("both");

  const handleSubmit = () => {
    const q = query.trim();
    if (q.length >= 5 && !loading) onSubmit(q, source);
  };

  return (
    <div className="search-section">
      <div className="search-box">
        <input
          type="text"
          placeholder="Ask a clinical question..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSubmit()}
          autoFocus
        />
        <button onClick={handleSubmit} disabled={loading || query.trim().length < 5}>
          {loading ? "Searching..." : "Ask"}
        </button>
      </div>

      <div className="filters">
        {SOURCES.map((s) => (
          <span
            key={s.value}
            className={`filter-chip ${source === s.value ? "active" : ""}`}
            onClick={() => setSource(s.value)}
          >
            {s.label}
          </span>
        ))}
      </div>

      <div className="examples">
        {EXAMPLES.map((ex) => (
          <button
            key={ex}
            className="example-btn"
            onClick={() => {
              setQuery(ex);
              onSubmit(ex, source);
            }}
          >
            {ex}
          </button>
        ))}
      </div>
    </div>
  );
}
