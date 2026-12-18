import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { sentryApi } from "@/api/sentry";
import type { EventIn, FrameIn, Level } from "@/api/types";
import { ErrorBanner, Notice } from "@/components/Feedback";
import { useAsync } from "@/lib/useAsync";

const LEVELS: Level[] = ["fatal", "error", "warning", "info", "debug"];
const emptyFrame = (): FrameIn => ({ filename: "", function: "", lineno: null, context_line: "", in_app: true });

/** Hand-craft an event in the SDK ingest format, either via fields or raw JSON. */
export function CustomEventForm() {
  const projects = useAsync(() => sentryApi.listProjects(), []);
  const [project, setProject] = useState("orders-service");
  const [level, setLevel] = useState<Level>("error");
  const [excType, setExcType] = useState("ZeroDivisionError");
  const [excValue, setExcValue] = useState("division by zero");
  const [release, setRelease] = useState("1.4.2");
  const [environment, setEnvironment] = useState("production");
  const [frames, setFrames] = useState<FrameIn[]>([
    { filename: "orders/pricing.py", function: "apply_discount", lineno: 21, context_line: "unit_price = total / quantity", in_app: true },
  ]);
  const [rawMode, setRawMode] = useState(false);
  const [raw, setRaw] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error>();
  const [result, setResult] = useState<{ id: string; issue_id: string }>();

  const event: EventIn = useMemo(
    () => ({
      level,
      release: release || undefined,
      environment: environment || undefined,
      timestamp: new Date().toISOString(),
      exception: {
        values: [{ type: excType, value: excValue, stacktrace: { frames: frames.filter((f) => f.filename) } }],
      },
    }),
    [level, release, environment, excType, excValue, frames],
  );

  const updateFrame = (index: number, patch: Partial<FrameIn>) =>
    setFrames(frames.map((f, i) => (i === index ? { ...f, ...patch } : f)));

  const toggleRaw = () => {
    if (!rawMode) setRaw(JSON.stringify(event, null, 2));
    setRawMode(!rawMode);
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(undefined);
    setResult(undefined);
    try {
      const payload = rawMode ? (JSON.parse(raw) as EventIn) : event;
      setResult(await sentryApi.postEvent(project, payload));
      projects.reload();
    } catch (err) {
      setError(err instanceof SyntaxError ? new Error(`Invalid JSON: ${err.message}`) : (err as Error));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="form" onSubmit={submit}>
      <p className="muted">
        Posts to <code>POST /api/0/projects/&#123;org&#125;/&#123;project&#125;/events/</code>. Frames are listed
        oldest call first; the last in-app frame is the culprit.
      </p>

      <div className="grid">
        <label>
          Project
          <input list="project-options" value={project} onChange={(e) => setProject(e.target.value)} required />
          <datalist id="project-options">
            {projects.data?.map((p) => <option key={p.id} value={p.slug} />)}
          </datalist>
        </label>
        <label>
          Level
          <select value={level} onChange={(e) => setLevel(e.target.value as Level)}>
            {LEVELS.map((l) => (
              <option key={l}>{l}</option>
            ))}
          </select>
        </label>
        <label>
          Release
          <input value={release} onChange={(e) => setRelease(e.target.value)} />
        </label>
        <label>
          Environment
          <input value={environment} onChange={(e) => setEnvironment(e.target.value)} />
        </label>
      </div>

      <label className="toggle">
        <input type="checkbox" checked={rawMode} onChange={toggleRaw} /> Edit raw JSON
      </label>

      {rawMode ? (
        <textarea className="raw" rows={22} value={raw} onChange={(e) => setRaw(e.target.value)} spellCheck={false} />
      ) : (
        <>
          <div className="grid">
            <label>
              Exception type
              <input value={excType} onChange={(e) => setExcType(e.target.value)} required />
            </label>
            <label className="span-3">
              Message
              <input value={excValue} onChange={(e) => setExcValue(e.target.value)} />
            </label>
          </div>

          <h3>Stack frames</h3>
          <table className="table frames-table">
            <thead>
              <tr>
                <th>Filename</th>
                <th>Function</th>
                <th>Line</th>
                <th>Context line</th>
                <th>In app</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {frames.map((f, i) => (
                <tr key={i}>
                  <td>
                    <input value={f.filename} onChange={(e) => updateFrame(i, { filename: e.target.value })} />
                  </td>
                  <td>
                    <input value={f.function} onChange={(e) => updateFrame(i, { function: e.target.value })} />
                  </td>
                  <td>
                    <input
                      type="number"
                      className="count-input"
                      value={f.lineno ?? ""}
                      onChange={(e) => updateFrame(i, { lineno: e.target.value ? Number(e.target.value) : null })}
                    />
                  </td>
                  <td>
                    <input value={f.context_line} onChange={(e) => updateFrame(i, { context_line: e.target.value })} />
                  </td>
                  <td>
                    <input type="checkbox" checked={f.in_app} onChange={(e) => updateFrame(i, { in_app: e.target.checked })} />
                  </td>
                  <td>
                    <button type="button" onClick={() => setFrames(frames.filter((_, j) => j !== i))} disabled={frames.length === 1}>
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <button type="button" onClick={() => setFrames([...frames, emptyFrame()])}>
            Add frame
          </button>
        </>
      )}

      <ErrorBanner error={error} />
      {result && (
        <Notice>
          Event <code>{result.id.slice(0, 12)}</code> stored in{" "}
          <Link to={`/issues/${result.issue_id}`}>issue {result.issue_id}</Link>.
        </Notice>
      )}
      <div>
        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Posting…" : "Post event"}
        </button>
      </div>
    </form>
  );
}
