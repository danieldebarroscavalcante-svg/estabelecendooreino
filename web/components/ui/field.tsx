import { useId, type InputHTMLAttributes, type TextareaHTMLAttributes } from "react";

import { cn } from "@/lib/cn";

const control =
  "w-full min-h-[48px] rounded-control bg-surface-raised px-4 text-[1.0625rem] text-text placeholder:text-text-secondary outline-none border border-transparent transition-[border-color,box-shadow] duration-200 focus:border-accent focus:shadow-[0_0_0_4px_color-mix(in_srgb,var(--accent)_22%,transparent)] aria-[invalid=true]:border-danger disabled:opacity-50";

type Common = { label: string; hint?: string; error?: string | null };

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

export function TextField({ label, hint, error, className, id, ...props }: Common & InputHTMLAttributes<HTMLInputElement>) {
  const auto = useId();
  const inputId = id ?? auto;
  const helpId = `${inputId}-ajuda`;
  return (
    <div className={className}>
      <label htmlFor={inputId} className="footnote font-medium text-text-secondary block mb-1.5 px-1">
        {label}
      </label>
      <input id={inputId} className={control} aria-invalid={error ? true : undefined} aria-describedby={hint || error ? helpId : undefined} {...props} />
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
      <textarea id={inputId} className={cn(control, "py-3 min-h-[110px] resize-y")} aria-invalid={error ? true : undefined} aria-describedby={hint || error ? helpId : undefined} {...props} />
      <Help id={helpId} hint={hint} error={error} />
    </div>
  );
}
