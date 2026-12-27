import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-medium leading-snug transition-colors",
  {
    variants: {
      variant: {
        default:
          "border-transparent bg-[var(--canvas-soft)] text-[var(--ink-secondary)]",
        outline:
          "border-[var(--hairline)] bg-[var(--surface)] text-[var(--ink-muted)]",
        info: "border-[#cfe4f9] bg-[#f2f8fe] text-[var(--secondary)]",
        success: "border-[#c7ecd0] bg-[#f1fbf3] text-[#146c27]",
        warning: "border-[#f6d9be] bg-[#fff7ef] text-[#793400]",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <span className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}
