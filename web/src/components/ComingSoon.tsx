type ComingSoonProps = {
  title: string;
  description?: string;
};

export function ComingSoon({ title, description }: ComingSoonProps) {
  return (
    <section className="coming-soon" aria-labelledby="coming-soon-title">
      <p className="eyebrow">Coming Soon</p>
      <h1 id="coming-soon-title">{title}</h1>
      <p className="muted">
        {description ??
          "This feature is scaffolded but not implemented yet. See MVP_SPEC.md backlog."}
      </p>
      <button type="button" disabled className="btn-disabled">
        Unavailable
      </button>
    </section>
  );
}
