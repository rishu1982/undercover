import { usePoll } from "./api";

export function Instructions() {
  const { data, failed } = usePoll<{ text: string }>("/api/instructions");
  return (
    <section>
      <h1>Agent instructions</h1>
      <p className="muted">
        What the UnderCover Agent is told before it works a claim. Read only.
      </p>
      <div className="panel">
        {data ? (
          <pre className="instructions">{data.text}</pre>
        ) : (
          <p className="muted">
            {failed ? "Can't reach the backend." : "Loading the instructions"}
          </p>
        )}
      </div>
    </section>
  );
}
