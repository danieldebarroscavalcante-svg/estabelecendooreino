import { useId, type InputHTMLAttributes, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";

import { cn } from "@/lib/cn";

const control =
  "w-full min-h-[48px] rounded-control px-4 text-[1.0625rem] text-text placeholder:text-text-secondary outline-none border border-transparent transition-[border-color,box-shadow] duration-200 focus:border-accent focus:shadow-[0_0_0_4px_color-mix(in_srgb,var(--accent)_22%,transparent)] aria-[invalid=true]:border-danger disabled:opacity-50";

type Common = {
  label: string;
  hint?: string;
  error?: string | null;
  /** "canvas" for a field placed straight on the page background instead of inside a card. */
  surface?: "card" | "canvas";
};

const background = (surface: "card" | "canvas") => (surface === "canvas" ? "bg-surface shadow-card" : "bg-surface-raised");

function Help({ id, hint, error }: { id: string; hint?: string; error?: string | null }) {
  if (error) {
    return (
      <p id={id} className="footnote text-danger mt-1.5" role="alert">
        {error}
      </p>
    );
  }
  return hint ? (
    <p id={id} className="footnote text-text-secondary mt-1.5">
      {hint}
    </p>
  ) : null;
}

export function TextField({ label, hint, error, surface = "card", className, id, ...props }: Common & InputHTMLAttributes<HTMLInputElement>) {
  const auto = useId();
  const inputId = id ?? auto;
  const helpId = `${inputId}-ajuda`;
  return (
    <div className={className}>
      <label htmlFor={inputId} className="footnote font-medium text-text-secondary block mb-1.5 px-1">
        {label}
      </label>
      <input id={inputId} className={cn(control, background(surface))} aria-invalid={error ? true : undefined} aria-describedby={hint || error ? helpId : undefined} {...props} />
      <Help id={helpId} hint={hint} error={error} />
    </div>
  );
}

export function TextArea({ label, hint, error, className, id, ...props }: Common & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const auto = useId();
  const inputId = id ?? auto;
  const helpId = `${inputId}-ajuda`;
  return (
    <div className={className}>
      <label htmlFor={inputId} className="footnote font-medium text-text-secondary block mb-1.5 px-1">
        {label}
      </label>
      <textarea id={inputId} className={cn(control, "bg-surface-raised py-3 min-h-[110px] resize-y")} aria-invalid={error ? true : undefined} aria-describedby={hint || error ? helpId : undefined} {...props} />
      <Help id={helpId} hint={hint} error={error} />
    </div>
  );
}

export function SelectField({ label, hint, error, surface = "card", className, id, children, ...props }: Common & SelectHTMLAttributes<HTMLSelectElement>) {
  const auto = useId();
  const inputId = id ?? auto;
  const helpId = `${inputId}-ajuda`;
  return (
    <div className={className}>
      <label htmlFor={inputId} className="footnote font-medium text-text-secondary block mb-1.5 px-1">
        {label}
      </label>
      <div className="relative">
        <select id={inputId} className={cn(control, "appearance-none pr-10", background(surface))} aria-invalid={error ? true : undefined} aria-describedby={hint || error ? helpId : undefined} {...props}>
          {children}
        </select>
        <svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-text-secondary" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="m6 9.5 6 6 6-6" />
        </svg>
      </div>
      <Help id={helpId} hint={hint} error={error} />
    </div>
  );
}

/** Checkbox with the label beside it, for consents and yes/no questions inside forms. */
export function CheckField({ label, hint, className, id, ...props }: { label: string; hint?: string } & Omit<InputHTMLAttributes<HTMLInputElement>, "type">) {
  const auto = useId();
  const inputId = id ?? auto;
  return (
    <div className={cn("flex items-start gap-3", className)}>
      <input id={inputId} type="checkbox" className="mt-1 h-5 w-5 shrink-0 accent-[var(--accent)]" {...props} />
      <label htmlFor={inputId} className="min-w-0">
        <span className="block">{label}</span>
        {hint && <span className="block footnote text-text-secondary">{hint}</span>}
      </label>
    </div>
  );
}
