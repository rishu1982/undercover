import { useEffect, useState } from "react";
import { ClaimPage } from "./ClaimPage";
import { Instructions } from "./Instructions";
import { Queue } from "./Queue";

function useHash(): string {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const onChange = () => {
      setHash(window.location.hash);
    };
    window.addEventListener("hashchange", onChange);
    return () => {
      window.removeEventListener("hashchange", onChange);
    };
  }, []);
  return hash;
}

export function App() {
  const hash = useHash();
  const claimId = /^#\/claims\/([\w-]+)$/.exec(hash)?.[1];
  const onInstructions = hash === "#/instructions";

  let page = <Queue />;
  if (claimId) page = <ClaimPage key={claimId} claimId={claimId} />;
  else if (onInstructions) page = <Instructions />;

  return (
    <>
      <header className="topbar">
        <a className="brand" href="#/">
          UnderCover <span className="tagline">Claims desk</span>
        </a>
        <nav aria-label="Main">
          <a href="#/" aria-current={onInstructions ? undefined : "page"}>
            Queue
          </a>
          <a
            href="#/instructions"
            aria-current={onInstructions ? "page" : undefined}
          >
            Agent instructions
          </a>
        </nav>
      </header>
      <main>{page}</main>
    </>
  );
}
