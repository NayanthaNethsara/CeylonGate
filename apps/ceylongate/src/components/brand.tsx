import { Link } from "react-router";

export function IdentityStrip() {
  return (
    <div
      aria-hidden="true"
      className="h-[3px] w-full bg-gradient-to-r from-identity via-identity-accent to-primary"
    />
  );
}

export function Brand({ name = "Ceylone Gate", to = "/" }: { name?: string; to?: string }) {
  return (
    <Link to={to} className="inline-flex items-baseline text-foreground hover:text-foreground">
      <span className="font-display text-[22px] leading-none font-semibold tracking-[-0.02em]">
        {name}
      </span>
    </Link>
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
