import type { Metadata } from "next";

import { PublicCells } from "./public-cells";

export const metadata: Metadata = { title: "MER HOME · encontre um grupo perto de você" };

export default function MerHomePage() {
  return <PublicCells />;
}
