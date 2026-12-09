import { useEffect } from "react";

/** Sets the browser tab title for a signed-out page. */
export function usePageTitle(title: string) {
  useEffect(() => {
    const previous = document.title;
    document.title = `${title} · CeylonGate`;
    return () => {
      document.title = previous;
    };
  }, [title]);
}
