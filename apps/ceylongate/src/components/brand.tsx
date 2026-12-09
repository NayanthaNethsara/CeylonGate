import { Link } from "react-router";

export function IdentityStrip() {
  return (
    <div
      aria-hidden="true"
      className="h-[3px] w-full bg-gradient-to-r from-identity via-identity-accent to-primary"
    />
  );
}

export function Brand({ name = "CeylonGate", to = "/" }: { name?: string; to?: string }) {
  return (
    <Link to={to} className="inline-flex items-baseline text-foreground hover:text-foreground">
      <span className="font-display text-[22px] leading-none font-semibold tracking-[-0.02em]">
        {name}
      </span>
    </Link>
  );
}

/**
 * Renders text with every "CeylonGate" in the logo font, so the product name
 * always reads as our own mark, even in the middle of a sentence.
 */
export function BrandText({ children }: { children: string }) {
  return (
    <>
      {children.split(/(CeylonGate)/).map((part, index) =>
        part === "CeylonGate" ? (
          <span
            key={index}
            className="font-display text-[1.06em] font-semibold tracking-[-0.01em] normal-case"
          >
            {part}
          </span>
        ) : (
          part
        ),
      )}
    </>
  );
}

export function GovernmentLine({ prefix }: { prefix?: string }) {
  return (
    <span className="text-xs text-muted-foreground">
      {prefix && `${prefix} · `}Government of Sri Lanka · <span lang="si">ශ්‍රී ලංකා රජය</span> ·{" "}
      <span lang="ta">இலங்கை அரசு</span>
    </span>
  );
}
