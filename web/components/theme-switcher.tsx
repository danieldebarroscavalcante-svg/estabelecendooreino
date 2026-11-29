"use client";

import { useSyncExternalStore } from "react";

import { applyTheme, readTheme, type ThemePreference } from "@/lib/theme";

import { Segmented } from "./ui/segmented";

const listeners = new Set<() => void>();
const subscribe = (fn: () => void) => {
  listeners.add(fn);
  return () => listeners.delete(fn);
};

export function ThemeSwitcher() {
  const theme = useSyncExternalStore(subscribe, readTheme, (): ThemePreference => "system");
  return (
    <Segmented
      label="Aparência"
      value={theme}
      onChange={(value) => {
        applyTheme(value);
        listeners.forEach((fn) => fn());
      }}
      options={[
        { value: "system", label: "Automático" },
        { value: "light", label: "Claro" },
        { value: "dark", label: "Escuro" },
      ]}
    />
  );
}
