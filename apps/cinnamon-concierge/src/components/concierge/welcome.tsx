import type { ReactNode } from "react";
import { ArrowRightIcon, type LucideIcon } from "lucide-react";

export type StarterPrompt = {
  tag: string;
  title: string;
  description: string;
  prompt: string;
  icon: LucideIcon;
};

export function Welcome({
  name,
  composer,
  starters,
  onPickStarter,
}: {
  name: string | null;
  composer: ReactNode;
  starters: StarterPrompt[];
  onPickStarter: (prompt: string) => void;
}) {
  function pick(prompt: string) {
    onPickStarter(prompt);
  }

  // Sized to the window height, like Gemini's and Claude's first screen: it never scrolls.
  return (
    <div className="flex h-full min-h-0 flex-col items-center justify-center px-4 py-[clamp(1rem,4dvh,3rem)] sm:px-8">
      <div className="flex w-full max-w-3xl animate-rise flex-col gap-[clamp(1.25rem,4dvh,2.5rem)]">
        <div className="flex flex-col items-center gap-[clamp(0.5rem,1.6dvh,1rem)] text-center">
          {name && (
            <p className="rounded-full bg-brand-soft px-4 py-1.5 text-sm font-medium text-brand-ink">
              Ayubowan, {name}
            </p>
          )}
          <h1 className="max-w-[18ch] text-[clamp(1.9rem,min(5.2dvh,1.2rem+2.6vw),3.4rem)] leading-[1.04] font-bold tracking-[-0.035em]">
            Where in Sri Lanka shall we take you?
          </h1>
          <p className="max-w-[54ch] text-[15px] leading-relaxed text-muted-foreground sm:text-base [@media(max-height:640px)]:hidden">
            Tell me roughly what you'd like. I'll ask a few questions, then plan Cinnamon hotels,
            our drivers, the hill-country train, Yala safaris and your ETAs.
          </p>
        </div>

        {composer}

        <section
          aria-label="Start with one of these"
          className="grid grid-cols-1 gap-3 md:grid-cols-3"
        >
          {starters.map((starter, index) => {
            const Icon = starter.icon;
            return (
              <button
                key={starter.title}
                type="button"
                onClick={() => pick(starter.prompt)}
                style={{ animationDelay: `${150 + index * 80}ms` }}
                className="hotel-card group flex animate-rise flex-col gap-2 rounded-2xl p-4 text-left transition-transform duration-200 hover:-translate-y-0.5 max-md:[&:nth-child(n+2)]:hidden [@media(max-height:560px)]:hidden"
              >
                <span className="flex items-start gap-2.5">
                  <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-brand-soft text-brand-ink">
                    <Icon className="size-4" aria-hidden="true" />
                  </span>
                  <span className="min-w-0 flex-1 text-[15px] leading-snug font-semibold text-foreground">
                    {starter.title}
                  </span>
                  <ArrowRightIcon
                    className="size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:text-foreground"
                    aria-hidden="true"
                  />
                </span>
                <span className="line-clamp-2 text-sm leading-relaxed text-muted-foreground">
                  {starter.description}
                </span>
              </button>
            );
          })}
        </section>
      </div>
    </div>
  );
}
