export const config = {
  sentryApiUrl: (import.meta.env.VITE_SENTRY_API_URL as string | undefined) ?? "http://localhost:8000",
  org: (import.meta.env.VITE_SENTRY_ORG as string | undefined) ?? "acme",
  sentryToken: (import.meta.env.VITE_SENTRY_TOKEN as string | undefined) ?? "",
};
