import type { Metadata } from "next";
import { Suspense } from "react";

import { EventPage } from "./event-page";

export const metadata: Metadata = { title: "Evento · MER" };

/** Public page of an event, with the registration (ported from EVENTMER). */
export default function Page() {
  return (
    <Suspense>
      <EventPage />
    </Suspense>
  );
}
