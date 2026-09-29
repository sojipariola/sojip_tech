import * as React from "react";
import { ChevronDown } from "lucide-react";

import { cn } from "@/lib/utils";
import { fieldBase, fieldSize, type FieldSize } from "./field-styles";
import { FieldShell, describedBy, useFieldIds, type FieldProps } from "./field";

export interface NativeSelectProps
  extends Omit<React.ComponentProps<"select">, "size">,
    FieldProps {
  size?: FieldSize;
}

/**
 * A browser-native <select>, styled like every other field. Prefer this for
 * short, simple lists: it needs no JavaScript, works with every screen reader
 * and mobile picker. (The Radix `Select` beside it is for rich, custom menus.)
 */
const NativeSelect = React.forwardRef<HTMLSelectElement, NativeSelectProps>(
  ({ label, error, hint, size = "default", className, id, name, children, ...rest }, ref) => {
    const ids = useFieldIds(id, name);
    const withField = Boolean(label || error || hint);
    const control = (
      <div className={cn("relative", !withField && className)}>
        <select
          ref={ref}
          id={ids.controlId}
          name={name}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy(ids, { error, hint }, rest["aria-describedby"])}
          className={cn(fieldBase, fieldSize[size], "appearance-none pr-9")}
          {...rest}
        >
          {children}
        </select>
        <ChevronDown
          aria-hidden="true"
          className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
        />
      </div>
    );
    if (!withField) return control;
    return (
      <FieldShell {...ids} label={label} error={error} hint={hint} className={className}>
        {control}
      </FieldShell>
    );
  }
);
NativeSelect.displayName = "NativeSelect";

export { NativeSelect };
