import * as React from "react";

import { cn } from "@/lib/utils";
import { fieldBase, fieldSize, type FieldSize } from "./field-styles";
import { FieldShell, describedBy, useFieldIds, type FieldProps } from "./field";

export interface TextareaProps extends React.ComponentProps<"textarea">, FieldProps {
  size?: FieldSize;
}

/** The single multi-line input. Same props and look as Input. */
const Textarea = React.forwardRef<HTMLTextAreaElement, TextareaProps>(
  ({ label, error, hint, size = "default", className, id, name, ...rest }, ref) => {
    const ids = useFieldIds(id, name);
    const withField = Boolean(label || error || hint);
    const control = (
      <textarea
        ref={ref}
        id={ids.controlId}
        name={name}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(ids, { error, hint }, rest["aria-describedby"])}
        className={cn(fieldBase, fieldSize[size], "min-h-[5rem] resize-y", !withField && className)}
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
Textarea.displayName = "Textarea";

export { Textarea };
