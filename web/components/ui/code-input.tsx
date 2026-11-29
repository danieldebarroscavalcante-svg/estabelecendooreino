"use client";

import { useRef } from "react";

import { cn } from "@/lib/cn";

/** Six boxes for a numeric code. Paste fills all of them; the phone suggests the code from the e-mail or SMS. */
export function CodeInput({ value, onChange, onComplete, length = 6, invalid, disabled, label = "Código de 6 dígitos" }: {
  value: string;
  onChange: (value: string) => void;
  onComplete?: (value: string) => void;
  length?: number;
  invalid?: boolean;
  disabled?: boolean;
  label?: string;
}) {
  const refs = useRef<(HTMLInputElement | null)[]>([]);

  function set(next: string) {
    const clean = next.replace(/\D/g, "").slice(0, length);
    onChange(clean);
    refs.current[Math.min(clean.length, length - 1)]?.focus();
    if (clean.length === length) onComplete?.(clean);
  }

  return (
    <fieldset className="flex justify-center gap-2" aria-label={label} disabled={disabled}>
      {Array.from({ length }, (_, i) => (
        <input
          key={i}
          ref={(el) => {
            refs.current[i] = el;
          }}
          inputMode="numeric"
          autoComplete={i === 0 ? "one-time-code" : "off"}
          aria-label={`Dígito ${i + 1}`}
          aria-invalid={invalid || undefined}
          maxLength={length}
          value={value[i] ?? ""}
          onChange={(e) => {
            const typed = e.target.value.replace(/\D/g, "");
            if (typed.length > 1) return set(typed); // paste or autofill
            set((value.slice(0, i) + typed + value.slice(i + 1)).slice(0, length));
          }}
          onKeyDown={(e) => {
            if (e.key === "Backspace" && !value[i] && i > 0) {
              e.preventDefault();
              set(value.slice(0, i - 1));
            }
          }}
          onFocus={(e) => e.target.select()}
          className={cn(
            "w-12 h-14 sm:w-14 sm:h-16 rounded-control bg-surface-raised text-center text-[1.75rem] font-semibold tabular-nums text-text outline-none border-2 border-transparent transition-colors duration-200 focus:border-accent",
            invalid && "border-danger",
          )}
        />
      ))}
    </fieldset>
  );
}
