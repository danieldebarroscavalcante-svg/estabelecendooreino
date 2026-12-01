"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Spinner } from "@/components/ui/spinner";
import { api, ApiError } from "@/lib/api";
import { dayLabel, time, type ServiceItem } from "@/lib/services";

type Item = { id: number; person_id: string; name: string; source: "qr" | "toque" | "manual"; recorded_at: string };
type Data = { service: ServiceItem; headcount: { adults: number; children: number } | null; items: Item[] };

const SOURCE: Record<Item["source"], string> = { qr: "Carteirinha", toque: "Check-in no app", manual: "Recepção pelo nome" };

/** Presences of one service, with the correction of mistakes (F1-17: the leader fixes the presence). */
export default function CultoPage() {
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    () =>
      api<Data>(`/services/${id}/attendance`)
        .then(setData)
        .catch((e) => setError(e instanceof ApiError ? e.message : "Não foi possível carregar.")),
    [id],
  );
  useEffect(() => {
    load();
  }, [load]);

  async function remove(item: Item) {
    if (!window.confirm(`Tirar a presença de ${item.name}?`)) return;
    try {
      await api(`/services/${id}/attendance/${item.id}`, { method: "DELETE" });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Não foi possível tirar a presença.");
    }
  }

  const total = data?.headcount ? data.headcount.adults + data.headcount.children : null;
  return (
    <>
      <Link href="/painel/cultos" className="inline-flex items-center gap-1 text-accent-text footnote">
        <Icon name="back" size={16} />
        Cultos
      </Link>
      {error && <Notice tone="error" title={error} className="mt-6" />}
      {!data ? (
        !error && (
          <div className="grid place-items-center py-16 text-text-secondary">
            <Spinner size={28} />
          </div>
        )
      ) : (
        <>
          <h1 className="title-large mt-2">{data.service.name}</h1>
          <p className="text-text-secondary mt-1">
            {dayLabel(data.service.starts_at)} · {time(data.service.starts_at)}
            {data.service.status === "cancelado" && " · cancelado"}
          </p>
          <div className="mt-6 grid gap-4 sm:grid-cols-3">
            {[
              ["Check-ins", String(data.items.length)],
              ["Público contado", total === null ? "—" : String(total)],
              ["Adultos · crianças", data.headcount ? `${data.headcount.adults} · ${data.headcount.children}` : "—"],
            ].map(([label, value]) => (
              <div key={label} className="rounded-card bg-surface p-4 shadow-card">
                <p className="footnote text-text-secondary">{label}</p>
                <p className="title-1 tabular-nums mt-1">{value}</p>
              </div>
            ))}
          </div>
          <div className="mt-6 overflow-x-auto rounded-card bg-surface shadow-card">
            <table className="w-full text-left">
              <thead className="footnote text-text-secondary">
                <tr>
                  <th className="px-4 py-3 font-medium">Pessoa</th>
                  <th className="px-4 py-3 font-medium">Como</th>
                  <th className="px-4 py-3 font-medium">Hora</th>
                  <th className="px-4 py-3" />
                </tr>
              </thead>
              <tbody>
                {data.items.map((item) => (
                  <tr key={item.id} className="border-t border-separator/70">
                    <td className="px-4 py-3">
                      <Link href={`/painel/pessoas/${item.person_id}`} className="hover:underline underline-offset-4">
                        {item.name}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-text-secondary">{SOURCE[item.source]}</td>
                    <td className="px-4 py-3 text-text-secondary tabular-nums">{time(item.recorded_at)}</td>
                    <td className="px-4 py-3 text-right">
                      <Button size="small" variant="plain" className="text-danger" onClick={() => remove(item)}>
                        Tirar
                      </Button>
                    </td>
                  </tr>
                ))}
                {data.items.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-4 py-8 text-center text-text-secondary">
                      Nenhuma presença registrada.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
