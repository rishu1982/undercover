import { type Status, type Step, usePoll } from "./api";
import { time } from "./format";

const PREVIEW_LENGTH = 90;

function preview(content: string): string {
  const flat = content.replaceAll(/\s+/g, " ");
  return flat.length > PREVIEW_LENGTH
    ? `${flat.slice(0, PREVIEW_LENGTH)}…`
    : flat;
}

function StepContent({ step }: Readonly<{ step: Step }>) {
  if (step.kind === "tool_call") {
    return (
      <p>
        <span className="step-label">Called</span>{" "}
        <code className="mono">{step.content}</code>
      </p>
    );
  }
  if (step.kind === "tool_result") {
    return (
      <details>
        <summary>
          <span className="step-label">Result</span> {preview(step.content)}
        </summary>
        <pre className="step-result">{step.content}</pre>
      </details>
    );
  }
  return (
    <p>
      <span className="step-label">
        {step.kind === "error" ? "Stopped" : "Agent"}
      </span>{" "}
      {step.content}
    </p>
  );
}

export function Steps({
  claimId,
  status,
}: Readonly<{ claimId: string; status: Status }>) {
  const { data: steps } = usePoll<Step[]>(`/api/claims/${claimId}/steps`);
  return (
    <div className="panel">
      <h2>Agent steps</h2>
      {status === "in_progress" && (
        <p className="working">
          The agent is working on this claim. Steps appear as it takes them.
        </p>
      )}
      {steps && steps.length > 0 ? (
        <ol className="steps">
          {steps.map((step) => (
            <li key={step.step_id} className={`step step-${step.kind}`}>
              <span className="step-time mono">{time(step.created_at)}</span>
              <div className="step-body">
                <StepContent step={step} />
              </div>
            </li>
          ))}
        </ol>
      ) : (
        <p className="muted">No steps yet.</p>
      )}
    </div>
  );
}
