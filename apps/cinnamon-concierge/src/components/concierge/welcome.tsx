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

  return (
    <div className="flex min-h-full flex-col items-center justify-center px-4 py-12 sm:px-8 sm:py-16">
      <div className="flex w-full max-w-3xl animate-rise flex-col gap-10">
        <div className="flex flex-col items-center gap-4 text-center">
          {name && (
            <p className="rounded-full bg-brand-soft px-4 py-1.5 text-sm font-medium text-brand-ink">
              Ayubowan, {name}
            </p>
          )}
          <h1 className="max-w-[16ch] text-[clamp(2.4rem,1.6rem+3vw,4rem)] leading-[1.02] font-bold tracking-[-0.035em]">
            Where in Sri Lanka shall we take you?
          </h1>
          <p className="max-w-[54ch] text-base leading-relaxed text-muted-foreground sm:text-lg">
            Tell me roughly what you'd like. I'll ask a few questions, then plan Cinnamon hotels,
            our drivers, the hill-country train, Yala safaris and your ETAs, and keep watching them
            after you book.
          </p>
        </div>

        {composer}

        <section aria-labelledby="starter-heading" className="flex flex-col gap-4">
          <h2 id="starter-heading" className="text-2xl font-bold tracking-tight">
            Start with one of these
          </h2>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            {starters.map((starter, index) => {
              const Icon = starter.icon;
              return (
                <button
                  key={starter.title}
                  type="button"
                  onClick={() => pick(starter.prompt)}
                  style={{ animationDelay: `${150 + index * 80}ms` }}
                  className="hotel-card group flex animate-rise flex-col gap-3 rounded-2xl p-5 text-left transition-transform duration-200 hover:-translate-y-0.5"
                >
                  <span className="flex items-center justify-between gap-2">
                    <span className="flex size-10 items-center justify-center rounded-full bg-brand-soft text-brand-ink">
                      <Icon className="size-5" aria-hidden="true" />
                    </span>
                    <span className="flex size-8 items-center justify-center rounded-full bg-secondary text-foreground transition-colors group-hover:bg-primary group-hover:text-primary-foreground">
                      <ArrowRightIcon className="size-4" aria-hidden="true" />
                    </span>
                  </span>
                  <span className="text-lg leading-snug font-bold tracking-tight text-foreground">
                    {starter.title}
                  </span>
                  <span className="text-sm leading-relaxed text-muted-foreground">
                    {starter.description}
                  </span>
                  <span className="mt-auto w-fit rounded-full bg-secondary px-3 py-1 text-xs font-medium text-secondary-foreground">
                    {starter.tag}
                  </span>
                </button>
              );
            })}
          </div>
        </section>
      </div>
    </div>
  );
}
