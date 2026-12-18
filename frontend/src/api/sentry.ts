import { query, request } from "@/api/http";
import type { EventIn, EventSummary, Issue, IssueStatus, Project, SeededBug, SentryEvent } from "@/api/types";
import { config } from "@/lib/config";

const org = () => encodeURIComponent(config.org);

export interface IssueFilters {
  project?: string;
  status?: IssueStatus | "";
  statsPeriod?: string;
  sort?: "date" | "freq" | "new";
}

export const sentryApi = {
  listProjects: () => request<Project[]>(`/api/0/organizations/${org()}/projects/`),

  listIssues: ({ project, status, statsPeriod, sort }: IssueFilters) => {
    const q = query({ query: status ? `is:${status}` : "", statsPeriod, sort, limit: 100 });
    return project
      ? request<Issue[]>(`/api/0/projects/${org()}/${encodeURIComponent(project)}/issues/${q}`)
      : request<Issue[]>(`/api/0/organizations/${org()}/issues/${q}`);
  },

  getIssue: (id: string) => request<Issue>(`/api/0/issues/${id}/`),

  updateIssueStatus: (id: string, status: IssueStatus) =>
    request<Issue>(`/api/0/issues/${id}/`, { method: "PUT", body: JSON.stringify({ status }) }),

  latestEvent: (id: string) => request<SentryEvent>(`/api/0/issues/${id}/events/latest/`),

  listEvents: (id: string) => request<EventSummary[]>(`/api/0/issues/${id}/events/`),

  postEvent: (project: string, event: EventIn) =>
    request<{ id: string; issue_id: string }>(
      `/api/0/projects/${org()}/${encodeURIComponent(project)}/events/`,
      { method: "POST", body: JSON.stringify(event) },
    ),

  // Mock-only endpoints
  listSeededBugs: () => request<{ org: string; bugs: SeededBug[] }>(`/api/mock/seeded-bugs`),

  fireSeededBug: (id: string, occurrences: number) =>
    request<{ bug: string; issue_id: string; events: number }>(
      `/api/mock/seeded-bugs/${encodeURIComponent(id)}/fire${query({ occurrences })}`,
      { method: "POST" },
    ),

  seedAll: () => request<{ seeded: { bug: string; events: number }[] }>(`/api/mock/seed-all`, { method: "POST" }),

  reset: () => request<{ ok: boolean }>(`/api/mock/reset`, { method: "POST" }),
};
