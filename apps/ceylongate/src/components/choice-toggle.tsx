import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";

export type Choice<T extends string> = { value: T; label: string; lang?: string };

export function ChoiceToggle<T extends string>({
  label,
  choices,
  value,
  onChange,
}: {
  label: string;
  choices: Choice<T>[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <ToggleGroup
      aria-label={label}
      variant="default"
      size="sm"
      spacing={0}
      value={[value]}
      onValueChange={(next) => next[0] && onChange(next[0] as T)}
      className="max-w-full flex-wrap border-0 bg-muted p-1"
    >
      {choices.map((choice) => (
        <ToggleGroupItem
          key={choice.value}
          value={choice.value}
          lang={choice.lang}
          className="h-7 border-0 px-2.5! text-xs font-medium text-muted-foreground transition-all aria-pressed:bg-background aria-pressed:text-foreground aria-pressed:shadow-xs sm:px-3.5!"
        >
          {choice.label}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  );
}
