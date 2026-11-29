import Link from "next/link";
import type { ButtonHTMLAttributes, ComponentProps, ReactNode } from "react";

import { cn } from "@/lib/cn";

import { Spinner } from "./spinner";

type Variant = "primary" | "secondary" | "plain" | "destructive";
type Size = "large" | "medium" | "small";

const base =
  "inline-flex items-center justify-center gap-2 whitespace-nowrap font-semibold select-none transition-[background-color,transform,opacity] duration-200 ease-apple active:scale-[0.98] disabled:opacity-40 disabled:pointer-events-none";

const variants: Record<Variant, string> = {
  primary: "bg-accent text-on-accent hover:bg-accent-hover",
  secondary: "bg-fill text-accent-text hover:bg-[color-mix(in_srgb,var(--fill)_100%,var(--text)_6%)]",
  plain: "text-accent-text hover:underline underline-offset-4",
  destructive: "bg-fill text-danger",
};

const sizes: Record<Size, string> = {
  large: "min-h-[50px] px-6 rounded-[14px] text-[1.0625rem]",
  medium: "min-h-[44px] px-5 rounded-control text-[1.0625rem]",
  small: "min-h-[34px] px-3.5 rounded-full text-[0.9375rem]",
};

export function buttonClass(variant: Variant = "primary", size: Size = "medium", block = false) {
  return cn(base, variants[variant], variant === "plain" ? "min-h-[44px] px-1" : sizes[size], block && "w-full");
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  size?: Size;
  block?: boolean;
  loading?: boolean;
  icon?: ReactNode;
};

export function Button({ variant = "primary", size = "medium", block, loading, icon, children, className, disabled, type = "button", ...props }: ButtonProps) {
  return (
    <button type={type} className={cn(buttonClass(variant, size, block), className)} disabled={disabled || loading} aria-busy={loading || undefined} {...props}>
      {loading ? <Spinner size={18} label="Carregando" /> : icon}
      {children}
    </button>
  );
}

type LinkButtonProps = ComponentProps<typeof Link> & { variant?: Variant; size?: Size; block?: boolean };

export function LinkButton({ variant = "primary", size = "medium", block, className, ...props }: LinkButtonProps) {
  return <Link className={cn(buttonClass(variant, size, block), className)} {...props} />;
}
