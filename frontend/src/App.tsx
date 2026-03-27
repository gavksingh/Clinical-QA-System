import { useState } from "react";
import StatusBar from "./components/StatusBar";
import SearchBox from "./components/SearchBox";
import LoadingSteps from "./components/LoadingSteps";
import AnswerCard from "./components/AnswerCard";
import CitationList from "./components/CitationList";
import { askQuestion } from "./api/client";
import type { QuestionResponse } from "./types/api";

export default function App() {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<QuestionResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (question: string, source: string) => {
    setLoading(true);
    setResult(null);
    setError(null);

    try {
      const data = await askQuestion({
        question,
        filters: source !== "both" ? { source_preference: source } : undefined,
      });
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container">
      <div className="header">
        <h1>Clinical QA System</h1>
        <p>Evidence-based answers from ClinicalTrials.gov and PubMed</p>
        <StatusBar />
      </div>

      <SearchBox onSubmit={handleSubmit} loading={loading} />

      {error && <div className="error-msg visible">{error}</div>}

      {loading && <LoadingSteps />}

      {result && (
        <div className="result-section visible">
          <AnswerCard data={result} />
          <CitationList citations={result.citations} />
        </div>
      )}
    </div>
  );
}
