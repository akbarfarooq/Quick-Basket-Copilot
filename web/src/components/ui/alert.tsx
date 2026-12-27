import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const alertVariants = cva(
  "relative flex w-full items-center justify-between gap-3 rounded-lg border px-4 py-3 text-sm",
  {
    variants: {
      variant: {
        default:
          "border-[var(--hairline)] bg-[var(--canvas-soft)] text-[var(--ink-secondary)]",
        destructive: "border-[#f3c6cb] bg-[#fff5f5] text-[#842029]",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

export interface AlertProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof alertVariants> {}

export function Alert({ className, variant, ...props }: AlertProps) {
  return (
    <div
      role="alert"
      className={cn(alertVariants({ variant }), className)}
      {...props}
    />
  );
}
