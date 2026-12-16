export function SkeletonCards({ count = 2 }: { count?: number }) {
  return (
    <div className="cards-grid" aria-busy="true" aria-label="Loading content">
      {Array.from({ length: count }).map((_, idx) => (
        <div key={idx} className="card skeleton-card">
          <div className="skeleton-line w-40" />
          <div className="skeleton-line w-80" />
          <div className="skeleton-line w-60" />
          <div className="skeleton-bar" />
        </div>
      ))}
    </div>
  );
}
