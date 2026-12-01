import type { Metadata } from "next";

import { MessagesList } from "@/components/site/messages-list";

export const metadata: Metadata = { title: "Mensagens", description: "Assista ou ouça as mensagens do Ministério Estabelecendo o Reino." };

export default function MensagensPage() {
  return (
    <>
      <h1 className="title-1">Mensagens</h1>
      <p className="mt-2 text-text-secondary">Assista de novo ou ouça só o áudio.</p>
      <div className="mt-8">
        <MessagesList />
      </div>
    </>
  );
}
