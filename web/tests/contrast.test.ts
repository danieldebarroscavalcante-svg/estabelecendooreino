/**
 * WCAG 2.2 AA for every text and control color pair the design system uses, in both themes.
 * Reads the tokens straight from app/globals.css, so a token change that breaks contrast fails CI.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(__dirname, "..", "app", "globals.css"), "utf8");

function block(selector: string): Record<string, string> {
  const start = css.indexOf(`${selector} {`);
  if (start < 0) throw new Error(`bloco ${selector} não encontrado`);
  const body = css.slice(start, css.indexOf("}", start));
  return Object.fromEntries([...body.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})/g)].map((m) => [m[1], m[2]]));
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const lin = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
}

export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

const themes = { claro: block(":root"), escuro: block(':root[data-theme="dark"]') };

// [foreground, background, minimum]: 4.5 for text, 3 for controls and focus rings.
const PAIRS: [string, string, number][] = [
  ["text", "bg", 4.5],
  ["text", "bg-subtle", 4.5],
  ["text", "surface", 4.5],
  ["text", "surface-raised", 4.5],
  ["text-secondary", "bg", 4.5],
  ["text-secondary", "bg-subtle", 4.5],
  ["text-secondary", "surface", 4.5],
  ["text-secondary", "surface-raised", 4.5],
  ["accent-text", "bg", 4.5],
  ["accent-text", "bg-subtle", 4.5],
  ["accent-text", "surface", 4.5],
  ["on-accent", "accent", 4.5],
  ["on-accent", "accent-hover", 4.5],
  ["danger", "bg", 4.5],
  ["danger", "surface", 4.5],
  ["success", "bg", 4.5],
  ["success", "surface", 4.5],
  ["warning", "bg", 4.5],
  ["warning", "surface", 4.5],
  ["accent", "bg", 3],
  ["accent", "surface", 3],
];

describe.each(Object.entries(themes))("tema %s", (_name, tokens) => {
  it.each(PAIRS)("%s sobre %s ≥ %s:1", (fg, bg, min) => {
    expect(tokens[fg], `token --${fg}`).toBeDefined();
    expect(tokens[bg], `token --${bg}`).toBeDefined();
    expect(contrast(tokens[fg], tokens[bg])).toBeGreaterThanOrEqual(min);
  });
});

it("o modo escuro automático e o forçado usam os mesmos valores", () => {
  const auto = block(':root:not([data-theme="light"])');
  expect(auto).toEqual(themes.escuro);
});

it("branco sobre o laranja reprovaria, por isso o texto sobre ele é escuro", () => {
  expect(contrast("#ffffff", themes.claro.accent)).toBeLessThan(4.5);
});
