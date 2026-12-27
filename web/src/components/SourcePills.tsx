import { Badge } from "@/components/ui/badge";

export function SourcePills({ sources }: { sources?: string[] }) {
  if (!Array.isArray(sources) || sources.length === 0) {
    return null;
  }

  const seen = new Set<string>();
  const unique: string[] = [];
  for (const raw of sources) {
    const label = String(raw || "").trim();
    if (!label || seen.has(label)) continue;
    seen.add(label);
    unique.push(label);
  }

  if (unique.length === 0) {
    return null;
  }

  return (
    <div className="mt-2 flex flex-wrap gap-1.5">
      {unique.map((label) => (
        <Badge
          key={label}
          variant="outline"
          className="wrap-anywhere max-w-full rounded-md font-normal text-[var(--ink-muted)]"
        >
          {label}
        </Badge>
      ))}
    </div>
  );
}
