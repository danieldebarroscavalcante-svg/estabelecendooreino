"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import type { SiteData } from "@/lib/site";

// One request per page load, shared by every section that needs the data.
let pending: Promise<SiteData | null> | null = null;

function load(): Promise<SiteData | null> {
  pending ??= api<SiteData>("/public/site").catch(() => null);
  return pending;
}

/** The public site data, or null while it loads (or if the server is unreachable: pages keep their fixed text). */
export function useSite(): SiteData | null {
  const [data, setData] = useState<SiteData | null>(null);
  useEffect(() => {
    let alive = true;
    load().then((d) => alive && setData(d));
    return () => {
      alive = false;
    };
  }, []);
  return data;
}
