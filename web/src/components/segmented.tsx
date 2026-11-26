import { cn } from "@/lib/utils";

export type SegmentedOption<T extends string> = {
  value: T;
  label: string;
  lang?: string;
};

export function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
  size = "default",
}: {
  label: string;
  options: SegmentedOption<T>[];
  value: T;
  onChange: (value: T) => void;
  size?: "sm" | "default";
}) {
  return (
    <div role="group" aria-label={label} className="flex">
      {options.map((option) => {
        const pressed = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            lang={option.lang}
            aria-pressed={pressed}
            onClick={() => onChange(option.value)}
            className={cn(
              "border px-3 text-sm transition-colors not-first:-ml-px",
              size === "sm" ? "min-h-9 text-[13px]" : "min-h-10",
              pressed
                ? "relative z-10 border-foreground bg-foreground text-background"
                : "border-border-strong text-body hover:bg-muted",
            )}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
