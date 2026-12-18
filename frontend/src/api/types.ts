/** Sentry public-API shapes (the subset the mock implements). */

export type IssueStatus = "unresolved" | "resolved" | "ignored";
export type Level = "fatal" | "error" | "warning" | "info" | "debug";

export interface Project {
  id: string;
  slug: string;
  name: string;
  platform: string;
}

export interface Issue {
  id: string;
  shortId: string;
  title: string;
  culprit: string;
  permalink: string;
  level: Level;
  status: IssueStatus;
  statusDetails: Record<string, unknown>;
  project: { id: string; name: string; slug: string };
  metadata: { type: string; value: string; filename: string; function: string };
  count: string;
  firstSeen: string;
  lastSeen: string;
}

export interface Frame {
  filename: string;
  absPath: string | null;
  module: string | null;
  function: string | null;
  lineNo: number | null;
  colNo: number | null;
  context: [number, string][];
  inApp: boolean;
  vars: Record<string, string> | null;
}

export interface ExceptionValue {
  type: string;
  value: string;
  module: string | null;
  stacktrace: { frames: Frame[] };
}

export interface SentryEvent {
  id: string;
  eventID: string;
  groupID: string;
  title: string;
  culprit: string;
  dateCreated: string;
  tags: { key: string; value: string }[];
  entries: { type: "exception"; data: { values: ExceptionValue[] } }[];
}

export interface EventSummary {
  id: string;
  title: string;
  dateCreated: string;
  tags: { key: string; value: string }[];
}

/** Ingest payload (snake_case, as SDKs send it). */
export interface FrameIn {
  filename: string;
  function: string;
  lineno: number | null;
  context_line: string;
  in_app: boolean;
}

export interface EventIn {
  title?: string;
  level: Level;
  timestamp?: string;
  release?: string;
  environment?: string;
  exception: { values: { type: string; value: string; stacktrace: { frames: FrameIn[] } }[] };
  tags?: Record<string, string>;
}

export interface SeededBug {
  id: string;
  project: string;
  category: string;
  module: string;
  function: string;
  path: string;
  expectedException: string;
  occurrences: number;
  isNoise: boolean;
}
