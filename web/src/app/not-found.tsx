import Link from "next/link";
import { Card, CardContent } from "@/components/ui/card";

export default function NotFound() {
  return (
    <main className="flex min-h-screen items-center justify-center px-4 py-12">
      <Card className="w-full max-w-md text-center">
        <CardContent className="p-8">
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--ink-faint)]">
            404
          </p>
          <h1 className="mt-2 text-2xl font-bold text-[var(--ink)]">
            Page not found
          </h1>
          <p className="mt-2 text-sm text-[var(--ink-muted)]">
            This QuickBasket page does not exist.
          </p>
          <Link
            href="/"
            className="mt-6 inline-flex h-10 items-center justify-center rounded-md bg-[var(--primary)] px-5 text-sm font-semibold text-[var(--on-primary)] hover:bg-[var(--primary-active)]"
          >
            Go home
          </Link>
        </CardContent>
      </Card>
    </main>
  );
}
