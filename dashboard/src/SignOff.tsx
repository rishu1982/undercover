import { type SyntheticEvent, useState } from "react";
import { type Handler, postJson } from "./api";
import { money } from "./format";

export function SignOff({
  claimId,
  payout,
  handlers,
  onSignedOff,
}: Readonly<{
  claimId: string;
  payout: number;
  handlers: Handler[];
  onSignedOff: () => void;
}>) {
  const [handlerId, setHandlerId] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = (event: SyntheticEvent) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    postJson(`/api/claims/${claimId}/sign-off`, { handler_id: handlerId })
      .then(onSignedOff)
      .catch((failure: unknown) => {
        setError(String(failure instanceof Error ? failure.message : failure));
      })
      .finally(() => {
        setBusy(false);
      });
  };

  return (
    <form className="sign-off" onSubmit={submit}>
      <label>
        Handler
        <select
          value={handlerId}
          onChange={(event) => {
            setHandlerId(event.target.value);
          }}
        >
          <option value="">Choose a handler</option>
          {handlers
            .filter((handler) => handler.can_approve_over_limit)
            .map((handler) => (
              <option key={handler.handler_id} value={handler.handler_id}>
                {handler.name}, {handler.role}
              </option>
            ))}
        </select>
      </label>
      <button type="submit" disabled={!handlerId || busy}>
        Sign off and pay {money(payout)}
      </button>
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
    </form>
  );
}
