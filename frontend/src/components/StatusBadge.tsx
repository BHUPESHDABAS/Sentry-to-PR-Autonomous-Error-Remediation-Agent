import type { IssueStatus, Level } from "@/api/types";

export function StatusBadge({ status }: { status: IssueStatus }) {
  return <span className={`badge badge-${status}`}>{status}</span>;
}

export function LevelBadge({ level }: { level: Level }) {
  return <span className={`badge level-${level}`}>{level}</span>;
}
