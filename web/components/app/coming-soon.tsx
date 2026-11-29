import { LargeTitle } from "@/components/ui/nav-bar";
import { Card } from "@/components/ui/card";
import { Icon, type IconName } from "@/components/ui/icon";

/** Honest placeholder for tabs that arrive in later milestones of Phase 1. */
export function ComingSoon({ title, icon, items, milestone }: { title: string; icon: IconName; items: string[]; milestone: string }) {
  return (
    <main className="mx-auto max-w-xl px-4">
      <LargeTitle>{title}</LargeTitle>
      <Card className="mt-4 reveal">
        <Icon name={icon} size={36} className="text-accent-text" />
        <h2 className="title-2 mt-3">Em construção</h2>
        <p className="text-text-secondary mt-1">Esta parte do app chega no {milestone} da Fase 1:</p>
        <ul className="mt-4 space-y-2">
          {items.map((item) => (
            <li key={item} className="flex gap-2">
              <Icon name="check" size={20} className="mt-0.5 shrink-0 text-accent-text" />
              {item}
            </li>
          ))}
        </ul>
      </Card>
    </main>
  );
}
