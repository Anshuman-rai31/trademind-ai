/** Loading skeleton for panels and tiles. */

export function PanelSkeleton({ lines = 4 }: { lines?: number }) {
  return (
    <div className="space-y-3 p-4">
      {Array.from({ length: lines }).map((_, i) => (
        <div key={i} className="skeleton-bar h-4" style={{ width: `${80 - i * 10}%` }} />
      ))}
    </div>
  );
}

export function TileSkeleton() {
  return (
    <div className="panel p-5">
      <div className="skeleton-bar mb-3 h-3 w-20" />
      <div className="skeleton-bar h-8 w-32" />
    </div>
  );
}

export function ChartSkeleton() {
  return (
    <div className="panel p-4">
      <div className="skeleton-bar mb-4 h-4 w-24" />
      <div className="skeleton-bar h-48 w-full" />
    </div>
  );
}
