import { Link } from "react-router";

export function IdentityStrip() {
  return (
    <div aria-hidden="true">
      <div className="h-1 bg-identity" />
      <div className="h-0.5 bg-identity-accent" />
    </div>
  );
}

export function BrandMark() {
  return (
    <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true" className="shrink-0">
      <rect
        x="1"
        y="1"
        width="26"
        height="26"
        fill="none"
        className="stroke-identity"
        strokeWidth="2"
      />
      <path d="M7 19 L14 8 L21 19 Z" fill="none" className="stroke-primary" strokeWidth="2" />
    </svg>
  );
}

export function Brand({ name = "CeylonGate", to = "/" }: { name?: string; to?: string }) {
  return (
    <Link to={to} className="flex items-center gap-2.5 text-foreground hover:text-foreground">
      <BrandMark />
      <span className="font-heading text-[17px] font-semibold tracking-tight">{name}</span>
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
