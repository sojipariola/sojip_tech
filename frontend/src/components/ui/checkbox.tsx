import * as React from "react";

import { cn } from "@/lib/utils";

/** The single checkbox: native (keyboard and screen-reader behaviour for free), brand-coloured. */
const Checkbox = React.forwardRef<HTMLInputElement, Omit<React.ComponentProps<"input">, "type">>(
  ({ className, ...rest }, ref) => (
    <input
      ref={ref}
      type="checkbox"
      className={cn(
        "h-4 w-4 shrink-0 rounded border-slate-300 accent-primary",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/40",
        "disabled:cursor-not-allowed disabled:opacity-50",
        className
      )}
      {...rest}
    />
  )
);
Checkbox.displayName = "Checkbox";

export { Checkbox };
