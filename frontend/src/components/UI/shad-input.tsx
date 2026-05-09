import * as React from "react";
import { cn } from "@/lib/utils";

export interface ShadInputProps extends React.InputHTMLAttributes<HTMLInputElement> {}

const ShadInput = React.forwardRef<HTMLInputElement, ShadInputProps>(
  ({ className, type, ...props }, ref) => (
    <input
      type={type}
      className={cn(
        "flex h-10 w-full rounded-md border border-input bg-gray-800 px-3 py-2 text-sm text-white placeholder:text-gray-400 ring-offset-background file:border-0 file:bg-transparent file:text-sm file:font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50",
        className
      )}
      ref={ref}
      {...props}
    />
  )
);
ShadInput.displayName = "ShadInput";

export { ShadInput };
