/** Empty state for panels with no data. */

export function EmptyState({ message = "No data yet" }: { message?: string }) {
  return (
    <div className="flex items-center justify-center p-8 text-center">
      <span className="text-sm text-bone-faint">{message}</span>
    </div>
  );
}
