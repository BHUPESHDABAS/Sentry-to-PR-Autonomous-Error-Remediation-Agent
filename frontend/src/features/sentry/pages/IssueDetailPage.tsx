import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { sentryApi } from "@/api/sentry";
import type { IssueStatus } from "@/api/types";
import { ErrorBanner, Loading } from "@/components/Feedback";
import { LevelBadge, StatusBadge } from "@/components/StatusBadge";
import { StackTrace } from "@/features/sentry/components/StackTrace";
import { formatDate, timeAgo } from "@/lib/format";
import { useAsync } from "@/lib/useAsync";

export function IssueDetailPage() {
  const { issueId = "" } = useParams();
  const issue = useAsync(() => sentryApi.getIssue(issueId), [issueId]);
  const event = useAsync(() => sentryApi.latestEvent(issueId), [issueId]);
  const events = useAsync(() => sentryApi.listEvents(issueId), [issueId]);
  const [actionError, setActionError] = useState<Error>();

  const setStatus = async (status: IssueStatus) => {
    try {
      await sentryApi.updateIssueStatus(issueId, status);
      setActionError(undefined);
      issue.reload();
    } catch (err) {
      setActionError(err as Error);
    }
  };

  if (issue.loading && !issue.data) return <Loading />;
  if (!issue.data) return <ErrorBanner error={issue.error} />;
  const i = issue.data;
  const exception = event.data?.entries.find((e) => e.type === "exception");

  return (
    <>
      <p className="crumbs">
        <Link to="/issues">Issues</Link> / {i.shortId}
      </p>
      <div className="page-head">
        <div>
          <h1>{i.title}</h1>
          <p className="muted">
            <LevelBadge level={i.level} /> {i.culprit}
          </p>
        </div>
        <div className="actions">
          <StatusBadge status={i.status} />
          {i.status !== "resolved" && <button onClick={() => setStatus("resolved")}>Resolve</button>}
          {i.status !== "ignored" && <button onClick={() => setStatus("ignored")}>Ignore</button>}
          {i.status !== "unresolved" && <button onClick={() => setStatus("unresolved")}>Unresolve</button>}
        </div>
      </div>
      <ErrorBanner error={actionError} />

      <dl className="stats">
        <div>
          <dt>Events</dt>
          <dd>{i.count}</dd>
        </div>
        <div>
          <dt>First seen</dt>
          <dd title={formatDate(i.firstSeen)}>{timeAgo(i.firstSeen)}</dd>
        </div>
        <div>
          <dt>Last seen</dt>
          <dd title={formatDate(i.lastSeen)}>{timeAgo(i.lastSeen)}</dd>
        </div>
        <div>
          <dt>Project</dt>
          <dd>{i.project.slug}</dd>
        </div>
      </dl>
      {Object.keys(i.statusDetails ?? {}).length > 0 && (
        <pre className="code small">{JSON.stringify(i.statusDetails, null, 2)}</pre>
      )}

      <h2>Latest event</h2>
      <ErrorBanner error={event.error} />
      {event.data && (
        <>
          <p className="muted small">
            {event.data.eventID} · {formatDate(event.data.dateCreated)}
          </p>
          <div className="tags">
            {event.data.tags.map((t) => (
              <span key={t.key} className="tag">
                {t.key}: <b>{t.value}</b>
              </span>
            ))}
          </div>
          {exception && <StackTrace values={exception.data.values} />}
        </>
      )}

      <h2>Recent events</h2>
      <ul className="event-list">
        {events.data?.map((e) => (
          <li key={e.id}>
            <code>{e.id.slice(0, 12)}</code> <span className="muted">{formatDate(e.dateCreated)}</span>
          </li>
        ))}
      </ul>
    </>
  );
}
