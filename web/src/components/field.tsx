import type { ComponentProps } from "react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";

type FieldProps = { id: string; label: string } & ComponentProps<"input">;

export function Field({ id, label, ...props }: FieldProps) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Input id={id} {...props} />
    </div>
  );
}

export function UnderlineField({ id, label, className, ...props }: FieldProps) {
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={id} className="text-xs">
        {label}
      </Label>
      <Input
        id={id}
        className={cn("h-10 border-0 border-b px-0 text-[15px] focus-visible:ring-0", className)}
        {...props}
      />
    </div>
  );
}
