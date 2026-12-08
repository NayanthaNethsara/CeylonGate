import type { CSSProperties } from "react";
import sigiriyaBackdrop from "@/assets/sigiriya-login-backdrop.jpg";
import { cn } from "@/lib/utils";

export interface LoginBackdropProps {
  /** Horizontal pivot for the background image (`object-position` X). */
  pivotX?: string;
  /** Vertical pivot for the background image (`object-position` Y). */
  pivotY?: string;
  className?: string;
}

/**
 * Full-bleed decorative background for the sign-in screen.
 * Always fills the viewport (`object-cover`) and pivots toward the
 * Sigiriya rock and frescoes on the left so it behaves like a true
 * background across all screen sizes without hard edges.
 */
export function LoginBackdrop({ pivotX = "left", pivotY = "62%", className }: LoginBackdropProps) {
  const backdropVars = {
    "--backdrop-pivot-x": pivotX,
    "--backdrop-pivot-y": pivotY,
  } as CSSProperties;

  return (
    <div
      aria-hidden="true"
      style={backdropVars}
      className={cn(
        "pointer-events-none fixed inset-0 z-0 overflow-hidden bg-background select-none",
        className,
      )}
    >
      <img
        src={sigiriyaBackdrop}
        alt=""
        width={1024}
        height={576}
        decoding="async"
        fetchPriority="high"
        className={cn(
          "h-full w-full object-cover [image-rendering:high-quality]",
          "object-[20%_bottom] sm:object-[var(--backdrop-pivot-x)_var(--backdrop-pivot-y)]",
        )}
      />
    </div>
  );
}
