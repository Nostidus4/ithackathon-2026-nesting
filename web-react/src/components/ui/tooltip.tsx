import * as T from "@radix-ui/react-tooltip";
import type { ReactNode } from "react";

export const TipProvider = T.Provider;
export function Tip({ content, children, side = "top" }: { content: ReactNode; children: ReactNode; side?: "top" | "bottom" | "left" | "right" }) {
  return (
    <T.Root delayDuration={150}>
      <T.Trigger asChild>{children}</T.Trigger>
      <T.Portal>
        <T.Content side={side} sideOffset={6} collisionPadding={10}
          className="pop z-[80] max-w-[280px] rounded-lg border border-line bg-surface px-3 py-2 text-[13px] leading-snug text-fg shadow-lg">
          {content}<T.Arrow className="fill-[var(--line)]" />
        </T.Content>
      </T.Portal>
    </T.Root>
  );
}
