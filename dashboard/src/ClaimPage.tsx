import { type Claim, type Handler, usePoll } from "./api";
import { Badge } from "./Badge";
import { DECISION_LABELS, day, money, words } from "./format";
import { SignOff } from "./SignOff";
import { Steps } from "./Steps";

function DecisionPanel({
  claim,
  handlers,
  onSignedOff,
}: Readonly<{ claim: Claim; handlers: Handler[]; onSignedOff: () => void }>) {
  const { decision, payment } = claim;
  const signedOffBy = handlers.find(
    (handler) => handler.handler_id === payment?.signed_off_by,
  );
  if (!decision) {
    return (
      <div className="panel">
        <h2>Decision</h2>
        <p className="muted">
          {claim.status === "in_progress"
            ? "The agent hasn't decided yet."
            : "The agent hasn't worked this claim yet."}
        </p>
      </div>
    );
  }
  return (
    <div className="panel">
      <h2>Decision</h2>
      <p className={`verdict verdict-${decision.decision}`}>
        {DECISION_LABELS[decision.decision]}
        {decision.decision === "approve" && (
          <span className="mono"> {money(decision.payout)}</span>
        )}
      </p>
      <p>{decision.reason}</p>
      <p className="muted">
        Policy wording:{" "}
        <span className="section">{decision.policy_section}</span>
      </p>
      {payment && (
        <p className="paid">
          Paid <span className="mono">{money(payment.amount)}</span> on{" "}
          {day(payment.paid_at)}
          {signedOffBy && `, signed off by ${signedOffBy.name}`}
        </p>
      )}
      {claim.status === "awaiting_sign_off" && (
        <>
          <p className="alert">
            The payout is over $1,000.00, so the payment waits for a
            handler&apos;s sign-off.
          </p>
          <SignOff
            claimId={claim.claim_id}
            payout={decision.payout}
            handlers={handlers}
            onSignedOff={onSignedOff}
          />
        </>
      )}
    </div>
  );
}

function StoryPanel({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <div className="panel">
      <h2>The claim</h2>
      <dl className="facts">
        <dt>Incident</dt>
        <dd>
          {day(claim.incident_date)}, {claim.incident_location}
        </dd>
        <dt>Submitted</dt>
        <dd>{day(claim.submitted_on)}</dd>
      </dl>
      <blockquote className="story">{claim.story}</blockquote>
      <h3>Items claimed</h3>
      <table>
        <tbody>
          {claim.items.map((item) => (
            <tr key={item.description}>
              <td>{item.description}</td>
              <td className="muted">{words(item.category)}</td>
              <td className="num mono">{money(item.amount)}</td>
            </tr>
          ))}
          <tr className="total">
            <td colSpan={2}>Total claimed</td>
            <td className="num mono">{money(claim.amount_claimed)}</td>
          </tr>
        </tbody>
      </table>
      <h3>Documents</h3>
      {claim.documents.map((document) => (
        <div className="document" key={document.name}>
          <p className="document-name">
            {document.name}{" "}
            <span className="muted small">{words(document.type)}</span>
          </p>
          <p>{document.content}</p>
        </div>
      ))}
    </div>
  );
}

function PolicyPanel({ claim }: Readonly<{ claim: Claim }>) {
  const { policy } = claim;
  return (
    <div className="panel">
      <h2>Policy</h2>
      <dl className="facts">
        <dt>Policy</dt>
        <dd className="mono">{policy.policy_id}</dd>
        <dt>Plan</dt>
        <dd>{claim.plan.name}</dd>
        <dt>Add-ons</dt>
        <dd>{claim.add_ons.map((a) => a.name).join(", ") || "None"}</dd>
        <dt>Deductible</dt>
        <dd className="mono">{money(claim.plan.deductible)}</dd>
        <dt>Bought</dt>
        <dd>
          {day(policy.purchased_on)}, {policy.sold_through}
        </dd>
        <dt>Trip</dt>
        <dd>
          {policy.trip.destination}, {day(policy.trip.departs_on)} to{" "}
          {day(policy.trip.returns_on)}
        </dd>
        <dt>Trip cost</dt>
        <dd className="mono">{money(policy.trip.trip_cost)}</dd>
        <dt>Travelers</dt>
        <dd>{policy.travelers.join(", ")}</dd>
      </dl>
    </div>
  );
}

function HistoryPanel({ claim }: Readonly<{ claim: Claim }>) {
  const { customer } = claim;
  return (
    <div className="panel">
      <h2>{customer.name}</h2>
      <p className="muted">Customer since {day(customer.customer_since)}</p>
      <h3>Earlier claims</h3>
      {customer.previous_claims.length === 0 ? (
        <p className="muted">None</p>
      ) : (
        <ul className="history">
          {customer.previous_claims.map((earlier) => (
            <li key={earlier.claim_id}>
              <span className="mono">{earlier.claim_id}</span>{" "}
              {day(earlier.filed_on)}: {earlier.summary}.{" "}
              {words(earlier.outcome)}
              {earlier.amount_paid > 0 && `, ${money(earlier.amount_paid)}`}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function ClaimPage({ claimId }: Readonly<{ claimId: string }>) {
  const {
    data: claim,
    failed,
    reload,
  } = usePoll<Claim>(`/api/claims/${claimId}`);
  const { data: handlers = [] } = usePoll<Handler[]>("/api/handlers", 60000);

  if (!claim) {
    return (
      <p className="muted">
        {failed ? `Can't load claim ${claimId}.` : "Loading the claim"}
      </p>
    );
  }

  return (
    <section>
      <a className="back" href="#/">
        Back to the queue
      </a>
      <div className="claim-head">
        <div>
          <h1>
            <span className="mono">{claim.claim_id}</span> {claim.summary}
          </h1>
          <p className="muted">
            {claim.customer.name} · {words(claim.claim_type)} ·{" "}
            {money(claim.amount_claimed)} claimed
          </p>
        </div>
        <Badge status={claim.status} />
      </div>
      <div className="columns">
        <div className="column">
          <DecisionPanel
            claim={claim}
            handlers={handlers}
            onSignedOff={reload}
          />
          <Steps claimId={claim.claim_id} status={claim.status} />
          <StoryPanel claim={claim} />
        </div>
        <div className="column">
          <PolicyPanel claim={claim} />
          <HistoryPanel claim={claim} />
        </div>
      </div>
    </section>
  );
}
