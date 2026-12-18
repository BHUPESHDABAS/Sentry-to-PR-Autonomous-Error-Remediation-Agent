import { Navigate, Route, Routes } from "react-router-dom";

import { Layout } from "@/components/Layout";
import { IssueDetailPage } from "@/features/sentry/pages/IssueDetailPage";
import { IssuesPage } from "@/features/sentry/pages/IssuesPage";
import { PostErrorPage } from "@/features/sentry/pages/PostErrorPage";

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Navigate to="/issues" replace />} />
        <Route path="/issues" element={<IssuesPage />} />
        <Route path="/issues/:issueId" element={<IssueDetailPage />} />
        <Route path="/post-error" element={<PostErrorPage />} />
        <Route path="*" element={<p>Not found.</p>} />
      </Route>
    </Routes>
  );
}
