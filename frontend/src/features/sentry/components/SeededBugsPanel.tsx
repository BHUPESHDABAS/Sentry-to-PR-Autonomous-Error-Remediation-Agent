import { useState } from "react";
import { Link } from "react-router-dom";

import { sentryApi } from "@/api/sentry";
import { ErrorBanner, Loading, Notice } from "@/components/Feedback";
import { useAsync } from "@/lib/useAsync";

/** Fire the seeded bugs: the backend runs the real buggy code and ingests the real traceback. */
export function SeededBugsPanel() {
  const bugs = useAsync(() => sentryApi.listSeededBugs(), []);
  const [occurrences, setOccurrences] = useState<Record<string, number>>({});
  const [busy, setBusy] = useState<string>();
  const [error, setError] = useState<Error>();
  const [notice, setNotice] = useState<React.ReactNode>();

  const run = async (key: string, action: () => Promise<React.ReactNode>) => {
    setBusy(key);
    setError(undefined);
    try {
      setNotice(await action());
    } catch (err) {
      setError(err as Error);
      setNotice(undefined);
    } finally {
      setBusy(undefined);
    }
  };

  const fire = (id: string) =>
    run(id, async () => {
      const res = await sentryApi.fireSeededBug(id, occurrences[id] ?? 1);
      return (
        <>
          {res.bug}: posted {res.events} event(s) to <Link to={`/issues/${res.issue_id}`}>issue {res.issue_id}</Link>
        </>
      );
    });

  const seedAll = () =>
    run("all", async () => {
      const res = await sentryApi.seedAll();
      const total = res.seeded.reduce((n, s) => n + s.events, 0);
      return (
        <>
          Seeded {res.seeded.length} bugs ({total} events). <Link to="/issues">View issues</Link>
        </>
      );
    });

  const reset = () => {
    if (!window.confirm("Delete every project, issue and event in the mock?")) return;
    void run("reset", async () => {
      await sentryApi.reset();
      return "Mock Sentry reset.";
    });
  };

  if (bugs.loading && !bugs.data) return <Loading />;

  return (
    <section>
      <div className="page-head">
        <p className="muted">
          Each button runs the bug's real code path in <code>target_repos/</code>, catches the exception and ingests
          its real stack trace.
        </p>
        <div className="actions">
          <button className="primary" disabled={!!busy} onClick={seedAll}>
            {busy === "all" ? "Seeding…" : "Seed all"}
          </button>
          <button className="danger" disabled={!!busy} onClick={reset}>
            Reset mock
          </button>
        </div>
      </div>
      <ErrorBanner error={error ?? bugs.error} />
      {notice && <Notice>{notice}</Notice>}
      <table className="table">
        <thead>
          <tr>
            <th>Bug</th>
            <th>Project</th>
            <th>Location</th>
            <th>Raises</th>
            <th className="num">Events</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {bugs.data?.bugs.map((bug) => (
            <tr key={bug.id}>
              <td>
                <b>{bug.id}</b>
                <div className="muted small">{bug.isNoise ? "noise (infrastructure)" : bug.category.replace(/_/g, " ")}</div>
              </td>
              <td>{bug.project}</td>
              <td>
                <code>
                  {bug.path}:{bug.function}
                </code>
              </td>
              <td>{bug.expectedException}</td>
              <td className="num">
                <input
                  type="number"
                  min={1}
                  max={50}
                  className="count-input"
                  value={occurrences[bug.id] ?? 1}
                  onChange={(e) => setOccurrences({ ...occurrences, [bug.id]: Number(e.target.value) || 1 })}
                />
              </td>
              <td>
                <button disabled={!!busy} onClick={() => fire(bug.id)}>
                  {busy === bug.id ? "Firing…" : "Fire"}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
