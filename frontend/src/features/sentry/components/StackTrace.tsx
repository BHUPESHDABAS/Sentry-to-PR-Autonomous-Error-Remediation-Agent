import { useState } from "react";

import type { ExceptionValue, Frame } from "@/api/types";

function FrameView({ frame, defaultOpen }: { frame: Frame; defaultOpen: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  const hasContext = frame.context.length > 0;
  return (
    <li className={`frame ${frame.inApp ? "in-app" : "system"}`}>
      <button className="frame-head" onClick={() => setOpen(!open)} disabled={!hasContext}>
        <span className="frame-file">{frame.filename}</span>
        {frame.function && (
          <>
            {" in "}
            <span className="frame-fn">{frame.function}</span>
          </>
        )}
        {frame.lineNo != null && <span className="muted"> at line {frame.lineNo}</span>}
        {!frame.inApp && <span className="tag">system</span>}
      </button>
      {open && hasContext && (
        <div className="frame-body">
          <pre className="code">
            {frame.context.map(([n, line]) => (
              <div key={n} className={n === frame.lineNo ? "code-line hit" : "code-line"}>
                <span className="ln">{n}</span>
                {line || " "}
              </div>
            ))}
          </pre>
          {frame.vars && Object.keys(frame.vars).length > 0 && (
            <table className="vars">
              <tbody>
                {Object.entries(frame.vars).map(([k, v]) => (
                  <tr key={k}>
                    <th>{k}</th>
                    <td>
                      <code>{v}</code>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </li>
  );
}

/** Sentry's default: most recent call first, in-app frames expanded. */
export function StackTrace({ values }: { values: ExceptionValue[] }) {
  const [appOnly, setAppOnly] = useState(false);
  return (
    <div>
      <label className="toggle">
        <input type="checkbox" checked={appOnly} onChange={(e) => setAppOnly(e.target.checked)} /> Only in-app
        frames
      </label>
      {[...values].reverse().map((exc, i) => {
        const frames = [...exc.stacktrace.frames].reverse().filter((f) => !appOnly || f.inApp);
        const firstApp = frames.findIndex((f) => f.inApp);
        return (
          <section key={i} className="exception">
            <h3>
              {exc.type}
              <span className="muted">: {exc.value}</span>
            </h3>
            <ol className="frames">
              {frames.map((frame, j) => (
                <FrameView key={j} frame={frame} defaultOpen={j === firstApp} />
              ))}
            </ol>
          </section>
        );
      })}
    </div>
  );
}
