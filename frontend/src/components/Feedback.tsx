export function ErrorBanner({ error }: { error: Error | undefined }) {
  if (!error) return null;
  return (
    <div className="banner banner-error" role="alert">
      {error.message}
    </div>
  );
}

export function Notice({ children }: { children: React.ReactNode }) {
  return <div className="banner banner-ok">{children}</div>;
}

export function Loading() {
  return <p className="muted">Loading…</p>;
}
