import { forwardRef, InputHTMLAttributes } from "react";

import { cn } from "./utils";

type InputProps = InputHTMLAttributes<HTMLInputElement> & {
  label?: string;
};

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  { label, className = "", ...props },
  ref
) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      {label ? <span className="text-foreground/90">{label}</span> : null}
      <input
        ref={ref}
        className={cn(
          "h-9 w-full rounded-md border border-gray-600 bg-gray-800 px-3 py-2 text-sm text-white placeholder-gray-400 outline-none transition-colors focus-visible:ring-2 focus-visible:ring-ring",
          className,
        )}
        {...props}
      />
    </label>
  );
});
