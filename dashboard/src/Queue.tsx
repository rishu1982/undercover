import { useState } from "react";
import {
  type ActionAnswer,
  type QueueClaim,
  type QueueState,
  type Status,
  postJson,
  usePoll,
} from "./api";
import { Badge } from "./Badge";
import { DECISION_LABELS, STATUS_LABELS, day, money, words } from "./format";

type Filter = Status | "all";

type Act = (path: string, done: (answer: ActionAnswer) => string) => void;

const FILTERS: Filter[] = [
  "all",
  "waiting",
  "in_progress",
  "awaiting_sign_off",
  "decided",
];

const RESET_ALL_WARNING =
  "Put every claim back to waiting? This clears all decisions, payments and agent steps.";

function outcome(claim: QueueClaim): string {
  if (!claim.decision) return "";
  const label = DECISION_LABELS[claim.decision];
  return claim.decision === "approve" && claim.payout !== null
    ? `${label}, ${money(claim.payout)}`
    : label;
}

function plural(count: number, noun: string): string {
  return `${String(count)} ${noun}${count === 1 ? "" : "s"}`;
}

function ClaimAction({
  claim,
  queued,
  pending,
  act,
}: Readonly<{
  claim: QueueClaim;
  queued: boolean;
  pending: boolean;
  act: Act;
}>) {
  const id = claim.claim_id;
  const waiting = claim.status === "waiting";
  if (claim.status === "in_progress" || (queued && !waiting)) {
    return <span className="muted small">Working</span>;
  }
  if (queued) {
    return (
      <button type="button" className="action" disabled>
        Queued
      </button>
    );
  }
  if (waiting) {
    return (
      <button
        type="button"
        className="action action-primary"
        aria-label={`Process ${id}`}
        disabled={pending}
        onClick={() => {
          act(`/api/claims/${id}/process`, () => `Queued ${id} for the agent.`);
        }}
      >
        Process
      </button>
    );
  }
  return (
    <button
      type="button"
      className="action"
      aria-label={`Reset ${id}`}
      disabled={pending}
      onClick={() => {
        act(`/api/claims/${id}/reset`, () => `${id} is back to waiting.`);
      }}
    >
      Reset
    </button>
  );
}

export function Queue() {
  const {
    data: claims,
    failed,
    reload: reloadClaims,
  } = usePoll<QueueClaim[]>("/api/claims");
  const { data: queue, reload: reloadQueue } =
    usePoll<QueueState>("/api/queue");
  const [filter, setFilter] = useState<Filter>("all");
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState<{ text: string; error: boolean }>();

  if (!claims) {
    return (
      <p className="muted">
        {failed ? "Can't reach the backend." : "Loading the queue"}
      </p>
    );
  }

  const queued = queue?.queued ?? [];
  const inFilter = (f: Filter) =>
    f === "all" ? claims : claims.filter((claim) => claim.status === f);
  const toProcess = claims.filter(
    (claim) => claim.status === "waiting" && !queued.includes(claim.claim_id),
  );

  const act: Act = (path, done) => {
    setPending(true);
    postJson<ActionAnswer>(path, {})
      .then((answer) => {
        setNotice({ text: done(answer), error: false });
      })
      .catch((failure: unknown) => {
        setNotice({
          text: failure instanceof Error ? failure.message : String(failure),
          error: true,
        });
      })
      .finally(() => {
        setPending(false);
        reloadClaims();
        reloadQueue();
      });
  };

  return (
    <section>
      <div className="queue-head">
        <h1>Claims queue</h1>
        <div className="queue-actions">
          <button
            type="button"
            className="action action-primary"
            disabled={pending || toProcess.length === 0}
            onClick={() => {
              act(
                "/api/queue/process",
                (answer) =>
                  `Queued ${plural(answer.queued?.length ?? 0, "claim")} for the agent.`,
              );
            }}
          >
            Process all
          </button>
          <button
            type="button"
            className="action"
            disabled={pending || queued.length > 0}
            onClick={() => {
              if (!window.confirm(RESET_ALL_WARNING)) return;
              act(
                "/api/queue/reset",
                (answer) =>
                  `${plural(answer.reset ?? 0, "claim")} back to waiting.`,
              );
            }}
          >
            Reset all
          </button>
        </div>
      </div>
      {notice && (
        <p
          className={notice.error ? "alert" : "notice"}
          role={notice.error ? "alert" : "status"}
        >
          {notice.text}
        </p>
      )}
      <div className="filters" role="group" aria-label="Filter by state">
        {FILTERS.map((f) => (
          <button
            key={f}
            type="button"
            aria-pressed={filter === f}
            onClick={() => {
              setFilter(f);
            }}
          >
            {f === "all" ? "All" : STATUS_LABELS[f]}
            <span className="count">{inFilter(f).length}</span>
          </button>
        ))}
      </div>
      <div className="panel table-panel">
        <table>
          <thead>
            <tr>
              <th>Claim</th>
              <th>Customer</th>
              <th>Type</th>
              <th>Submitted</th>
              <th className="num">Claimed</th>
              <th>State</th>
              <th>Decision</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {inFilter(filter).map((claim) => (
              <tr key={claim.claim_id}>
                <td className="nowrap">
                  <a className="mono" href={`#/claims/${claim.claim_id}`}>
                    {claim.claim_id}
                  </a>
                </td>
                <td>
                  {claim.customer_name}
                  <div className="muted small">{claim.summary}</div>
                </td>
                <td>{words(claim.claim_type)}</td>
                <td className="nowrap">{day(claim.submitted_on)}</td>
                <td className="num mono">{money(claim.amount_claimed)}</td>
                <td>
                  <Badge status={claim.status} />
                </td>
                <td className="nowrap">{outcome(claim)}</td>
                <td>
                  <ClaimAction
                    claim={claim}
                    queued={queued.includes(claim.claim_id)}
                    pending={pending}
                    act={act}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
