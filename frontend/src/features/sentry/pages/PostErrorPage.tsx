import { useSearchParams } from "react-router-dom";

import { CustomEventForm } from "@/features/sentry/components/CustomEventForm";
import { SeededBugsPanel } from "@/features/sentry/components/SeededBugsPanel";

const TABS = { seeded: "Seeded bugs", custom: "Custom event" } as const;
type Tab = keyof typeof TABS;

export function PostErrorPage() {
  const [params, setParams] = useSearchParams();
  const tab: Tab = params.get("tab") === "custom" ? "custom" : "seeded";

  return (
    <>
      <h1>Post error</h1>
      <div className="tabs" role="tablist">
        {(Object.keys(TABS) as Tab[]).map((key) => (
          <button
            key={key}
            role="tab"
            aria-selected={tab === key}
            className={tab === key ? "tab active" : "tab"}
            onClick={() => setParams({ tab: key })}
          >
            {TABS[key]}
          </button>
        ))}
      </div>
      {tab === "seeded" ? <SeededBugsPanel /> : <CustomEventForm />}
    </>
  );
}
