import { useEffect, useState } from "react";

const STEPS = [
  "Parsing your question...",
  "Searching ClinicalTrials.gov & PubMed...",
  "Ranking and deduplicating sources...",
  "Synthesizing answer with Gemini AI...",
];

export default function LoadingSteps() {
  const [activeStep, setActiveStep] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => {
      setActiveStep((prev) => (prev < STEPS.length ? prev + 1 : prev));
    }, 2500);
    return () => clearInterval(timer);
  }, []);

  return (
    <div className="loading-section visible">
      <div className="spinner" />
      <div className="loading-steps">
        {STEPS.map((step, i) => {
          const state = i < activeStep ? "done" : i === activeStep ? "active" : "";
          return (
            <div key={i} className={`step ${state}`}>
              <div className="step-icon">
                {i < activeStep ? "✓" : ""}
              </div>
              {step}
            </div>
          );
        })}
      </div>
    </div>
  );
}
