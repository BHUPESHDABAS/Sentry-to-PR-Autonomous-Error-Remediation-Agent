import { useState } from "react";
import { Link } from "react-router-dom";

import { sentryApi, type IssueFilters } from "@/api/sentry";
import { ErrorBanner, Loading } from "@/components/Feedback";
import { LevelBadge, StatusBadge } from "@/components/StatusBadge";
import { timeAgo } from "@/lib/format";
import { useAsync } from "@/lib/useAsync";

const PERIODS = [
  { value: "24h", label: "Last 24 hours" },
  { value: "7d", label: "Last 7 days" },
  { value: "14d", label: "Last 14 days" },
  { value: "", label: "All time" },
];

export function IssuesPage() {
  const [filters, setFilters] = useState<IssueFilters>({ status: "unresolved", statsPeriod: "24h", sort: "freq" });
  const projects = useAsync(() => sentryApi.listProjects(), []);
  const issues = useAsync(() => sentryApi.listIssues(filters), [JSON.stringify(filters)]);
  const set = (patch: Partial<IssueFilters>) => setFilters((f) => ({ ...f, ...patch }));

  return (
    <>
      <div className="page-head">
        <h1>Issues</h1>
        <button onClick={issues.reload}>Refresh</button>
      </div>

      <div className="filters">
        <select value={filters.project ?? ""} onChange={(e) => set({ project: e.target.value || undefined })}>
          <option value="">All projects</option>
          {projects.data?.map((p) => (
            <option key={p.id} value={p.slug}>
              {p.slug}
            </option>
          ))}
        </select>
        <select value={filters.status} onChange={(e) => set({ status: e.target.value as IssueFilters["status"] })}>
          <option value="unresolved">Unresolved</option>
          <option value="resolved">Resolved</option>
          <option value="ignored">Ignored</option>
          <option value="">Any status</option>
        </select>
        <select value={filters.statsPeriod} onChange={(e) => set({ statsPeriod: e.target.value })}>
          {PERIODS.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </select>
        <select value={filters.sort} onChange={(e) => set({ sort: e.target.value as IssueFilters["sort"] })}>
          <option value="freq">Most events</option>
          <option value="date">Last seen</option>
          <option value="new">First seen</option>
        </select>
      </div>

      <ErrorBanner error={issues.error ?? projects.error} />
      {issues.loading && !issues.data ? (
        <Loading />
      ) : issues.data?.length === 0 ? (
        <p className="empty">
          No issues match. <Link to="/post-error">Post an error</Link> to create one.
        </p>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>Issue</th>
              <th>Project</th>
              <th className="num">Events</th>
              <th>Last seen</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {issues.data?.map((issue) => (
              <tr key={issue.id}>
                <td>
                  <Link to={`/issues/${issue.id}`} className="issue-title">
                    {issue.title}
                  </Link>
                  <div className="muted small">
                    <LevelBadge level={issue.level} /> {issue.shortId} · {issue.culprit}
                  </div>
                </td>
                <td>{issue.project.slug}</td>
                <td className="num">{issue.count}</td>
                <td title={issue.lastSeen}>{timeAgo(issue.lastSeen)}</td>
                <td>
                  <StatusBadge status={issue.status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
