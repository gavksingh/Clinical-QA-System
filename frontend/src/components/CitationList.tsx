import type { Citation } from "../types/api";

interface Props {
  citations: Citation[];
}

export default function CitationList({ citations }: Props) {
  return (
    <div className="citations-card">
      <div className="citations-header">
        <span>Sources & Citations</span>
        <span className="citations-count">{citations.length} sources</span>
      </div>
      {citations.map((c) => (
        <div key={c.id} className="citation-item">
          <div className="citation-num">{c.id}</div>
          <div className="citation-content">
            <div className="citation-title">
              <a href={c.url} target="_blank" rel="noopener noreferrer">
                {c.title}
              </a>
            </div>
            <div className="citation-meta">
              <span className={`source-tag ${c.source}`}>
                {c.source === "clinicaltrials" ? "ClinicalTrials.gov" : "PubMed"}
              </span>
              <span className="citation-id">{c.identifier}</span>
            </div>
            {c.snippet && (
              <div className="citation-snippet">{c.snippet}</div>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}
