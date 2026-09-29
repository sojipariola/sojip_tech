import * as React from "react";

import { cn } from "@/lib/utils";
import { fieldBase, fieldSize, type FieldSize } from "./field-styles";
import { FieldShell, describedBy, useFieldIds, type FieldProps } from "./field";

export interface InputProps
  extends Omit<React.ComponentProps<"input">, "size">,
    FieldProps {
  size?: FieldSize;
}

/**
 * The single text input. Give it `label`/`error`/`hint` and it renders the
 * whole labelled field (with aria wiring); give it none and it's just the
 * control, for use inside a layout you've built yourself.
 */
const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ label, error, hint, size = "default", className, id, name, type, ...rest }, ref) => {
    const ids = useFieldIds(id, name);
    const withField = Boolean(label || error || hint);
    const control = (
      <input
        ref={ref}
        id={ids.controlId}
        name={name}
        type={type}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(ids, { error, hint }, rest["aria-describedby"])}
        className={cn(fieldBase, fieldSize[size], !withField && className)}
        {...rest}
      />
    );
    if (!withField) return control;
    return (
      <FieldShell {...ids} label={label} error={error} hint={hint} className={className}>
        {control}
      </FieldShell>
    );
  }
);
Input.displayName = "Input";

export { Input };
