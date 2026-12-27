import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export default function TicketsLoading() {
  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-6">
      <Card>
        <CardHeader className="border-b border-[var(--hairline)]">
          <Skeleton className="h-6 w-36" />
          <Skeleton className="h-4 w-64" />
        </CardHeader>
        <CardContent className="space-y-3 p-6">
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-20 w-full" />
        </CardContent>
      </Card>
    </main>
  );
}
