"use client";

import { useId } from "react";

import { cn } from "@/lib/cn";

export function Segmented<T extends string>({ options, value, onChange, label }: { options: { value: T; label: string }[]; value: T; onChange: (value: T) => void; label: string }) {
  const name = useId();
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex w-full rounded-[10px] bg-fill p-[2px]">
      {options.map((option) => {
        const active = option.value === value;
        return (
          <label
            key={option.value}
            className={cn(
              "relative flex-1 min-h-[36px] flex items-center justify-center rounded-[8px] px-3 text-[0.9375rem] cursor-pointer select-none transition-[background-color,box-shadow] duration-200 ease-apple has-[:focus-visible]:outline has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-accent",
              active ? "bg-surface font-semibold shadow-[0_3px_8px_rgba(0,0,0,0.12),0_3px_1px_rgba(0,0,0,0.04)]" : "text-text",
            )}
          >
            <input type="radio" name={name} value={option.value} checked={active} onChange={() => onChange(option.value)} className="sr-only" />
            {option.label}
          </label>
        );
      })}
    </div>
  );
}
