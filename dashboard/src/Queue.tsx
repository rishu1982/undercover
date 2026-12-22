import { useState } from "react";
import { type QueueClaim, type Status, usePoll } from "./api";
import { Badge } from "./Badge";
import { DECISION_LABELS, STATUS_LABELS, day, money, words } from "./format";

type Filter = Status | "all";

const FILTERS: Filter[] = [
  "all",
  "waiting",
  "in_progress",
  "awaiting_sign_off",
  "decided",
];

function outcome(claim: QueueClaim): string {
  if (!claim.decision) return "";
  const label = DECISION_LABELS[claim.decision];
  return claim.decision === "approve" && claim.payout !== null
    ? `${label}, ${money(claim.payout)}`
    : label;
}

export function Queue() {
  const { data: claims, failed } = usePoll<QueueClaim[]>("/api/claims");
  const [filter, setFilter] = useState<Filter>("all");

  if (!claims) {
    return (
      <p className="muted">
        {failed ? "Can't reach the backend." : "Loading the queue"}
      </p>
    );
  }

  const inFilter = (f: Filter) =>
    f === "all" ? claims : claims.filter((claim) => claim.status === f);

  return (
    <section>
      <h1>Claims queue</h1>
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
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
