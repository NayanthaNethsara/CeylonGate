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
      variant="outline"
      size="sm"
      spacing={0}
      value={[value]}
      onValueChange={(next) => next[0] && onChange(next[0] as T)}
    >
      {choices.map((choice) => (
        <ToggleGroupItem
          key={choice.value}
          value={choice.value}
          lang={choice.lang}
          className="aria-pressed:bg-foreground aria-pressed:text-background"
        >
          {choice.label}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  );
}
