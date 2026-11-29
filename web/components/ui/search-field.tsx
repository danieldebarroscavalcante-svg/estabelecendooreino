"use client";

import { useState } from "react";

import { cn } from "@/lib/cn";

import { Icon } from "./icon";

/** Search with a "Cancelar" button that appears while it is in use, as in iOS. */
export function SearchField({ value, onChange, placeholder = "Buscar", label = "Buscar" }: { value: string; onChange: (value: string) => void; placeholder?: string; label?: string }) {
  const [focused, setFocused] = useState(false);
  const active = focused || value.length > 0;
  return (
    <div className="flex items-center gap-2">
      <div className="relative flex-1">
        <Icon name="search" size={18} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-text-secondary" />
        <input
          type="search"
          aria-label={label}
          value={value}
          placeholder={placeholder}
          onChange={(e) => onChange(e.target.value)}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          className="w-full min-h-[40px] rounded-[10px] bg-fill pl-9 pr-9 text-[1.0625rem] text-text placeholder:text-text-secondary outline-none [&::-webkit-search-cancel-button]:hidden"
        />
        {value && (
          <button type="button" onClick={() => onChange("")} aria-label="Limpar busca" className="absolute right-1 top-1/2 -translate-y-1/2 grid h-9 w-9 place-items-center text-text-secondary">
            <Icon name="close" size={16} />
          </button>
        )}
      </div>
      <button
        type="button"
        onMouseDown={(e) => e.preventDefault()}
        onClick={() => {
          onChange("");
          (document.activeElement as HTMLElement | null)?.blur();
          setFocused(false);
        }}
        className={cn("text-accent-text min-h-[44px] transition-[opacity,max-width] duration-200 ease-apple overflow-hidden whitespace-nowrap", active ? "max-w-24 opacity-100" : "max-w-0 opacity-0")}
        tabIndex={active ? 0 : -1}
        aria-hidden={!active}
      >
        Cancelar
      </button>
    </div>
  );
}
