"use client";

import { useState, type ReactNode } from "react";

import { Logo } from "@/components/brand/logo";
import { ThemeSwitcher } from "@/components/theme-switcher";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CodeInput } from "@/components/ui/code-input";
import { TextArea, TextField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { List, ListButton, ListLink, ListRow } from "@/components/ui/list";
import { LargeTitle, NavBar } from "@/components/ui/nav-bar";
import { Notice } from "@/components/ui/notice";
import { SearchField } from "@/components/ui/search-field";
import { Segmented } from "@/components/ui/segmented";
import { Sheet } from "@/components/ui/sheet";
import { Spinner } from "@/components/ui/spinner";
import { Toggle } from "@/components/ui/toggle";

const COLORS = ["bg", "bg-subtle", "surface", "surface-raised", "fill", "text", "text-secondary", "separator", "accent", "accent-hover", "accent-text", "on-accent", "success", "warning", "danger"];

function Section({ id, title, description, children }: { id: string; title: string; description?: string; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-16 py-10 border-t border-separator/70">
      <h2 className="title-1">{title}</h2>
      {description && <p className="mt-1 text-text-secondary max-w-2xl">{description}</p>}
      <div className="mt-6">{children}</div>
    </section>
  );
}

export default function DesignPage() {
  const [toggle, setToggle] = useState(true);
  const [segment, setSegment] = useState<"dia" | "semana" | "mes">("semana");
  const [query, setQuery] = useState("");
  const [code, setCode] = useState("");
  const [sheet, setSheet] = useState(false);

  return (
    <>
      <NavBar title="Design system" back={{ href: "/", label: "Início" }} />
      <main className="mx-auto max-w-5xl px-4 pb-24">
        <LargeTitle subtitle="Guia vivo dos componentes do MER. Toda tela usa estas peças e estes tokens.">Design system</LargeTitle>
        <div className="mt-4 max-w-sm">
          <ThemeSwitcher />
        </div>

        <Section id="marca" title="Marca" description="Uma cor só: escura no tema claro, clara no escuro, branca sobre o laranja.">
          <div className="flex flex-wrap items-center gap-6">
            <Logo size={72} />
            <span className="grid h-[88px] w-[88px] place-items-center rounded-[22px] bg-black text-white">
              <Logo size={60} />
            </span>
            <span className="grid h-[88px] w-[88px] place-items-center rounded-[22px] bg-accent text-white">
              <Logo size={60} />
            </span>
          </div>
        </Section>

        <Section id="cores" title="Cores" description="Monocromático com o laranja como única cor de destaque. O texto sobre o laranja é escuro, porque o branco não passa no contraste AA.">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-5">
            {COLORS.map((name) => (
              <div key={name} className="overflow-hidden rounded-control border border-separator/70">
                <div className="h-16" style={{ background: `var(--${name})` }} />
                <p className="px-3 py-2 caption font-mono">--{name}</p>
              </div>
            ))}
          </div>
        </Section>

        <Section id="tipografia" title="Tipografia" description="Fonte do sistema (SF nos aparelhos Apple). Títulos grandes e pesados, com tracking negativo; corpo de 17 px.">
          <div className="space-y-3">
            <p className="title-hero">Estabelecendo o Reino</p>
            <p className="title-large">Título grande</p>
            <p className="title-1">Título 1</p>
            <p className="title-2">Título 2</p>
            <p className="headline">Destaque</p>
            <p>Corpo: o texto que as pessoas leem, em 17 px.</p>
            <p className="footnote text-text-secondary">Nota de rodapé, para apoio e legendas.</p>
            <p className="caption text-text-secondary">Legenda</p>
          </div>
        </Section>

        <Section id="botoes" title="Botões" description="Alvo mínimo de 44 px. Primário para a ação principal da tela, um por tela.">
          <div className="flex flex-wrap items-center gap-3">
            <Button size="large">Primário grande</Button>
            <Button>Primário</Button>
            <Button variant="secondary">Secundário</Button>
            <Button variant="plain">Simples</Button>
            <Button variant="destructive">Destrutivo</Button>
            <Button size="small">Pequeno</Button>
            <Button loading>Enviando</Button>
            <Button disabled>Desativado</Button>
            <Button variant="secondary" icon={<Icon name="download" size={18} />}>
              Com ícone
            </Button>
          </div>
        </Section>

        <Section id="campos" title="Campos" description="Rótulo sempre visível, ajuda abaixo e erro anunciado ao leitor de tela.">
          <div className="grid gap-5 md:grid-cols-2">
            <TextField label="E-mail" type="email" placeholder="voce@exemplo.com" hint="Enviamos um código para este endereço." />
            <TextField label="Nome completo" defaultValue="Ana" error="Digite nome e sobrenome." />
            <TextField label="Desativado" disabled defaultValue="Somente leitura" />
            <TextArea label="Observação" placeholder="Escreva aqui" />
          </div>
          <div className="mt-8">
            <p className="footnote text-text-secondary mb-3">Código de 6 dígitos (colar preenche tudo)</p>
            <CodeInput value={code} onChange={setCode} />
          </div>
        </Section>

        <Section id="listas" title="Listas agrupadas e toggles" description="Cantos arredondados, como nos Ajustes do iPhone.">
          <div className="max-w-md">
            <List header="Conta" footer="Rodapé explicando a seção.">
              <ListRow title="Verificação em duas etapas" detail="Ativa" leading={<Icon name="lock" />} />
              <ListLink href="#listas" title="Privacidade e dados" subtitle="Consentimentos e pedidos" leading={<Icon name="shield" />} />
              <li>
                <div className="flex min-h-[52px] items-center gap-3 px-4">
                  <span className="flex-1">Avisos por e-mail</span>
                  <Toggle label="Avisos por e-mail" checked={toggle} onChange={setToggle} />
                </div>
              </li>
              <ListButton title="Sair" destructive onClick={() => undefined} leading={<Icon name="logout" />} />
            </List>
          </div>
        </Section>

        <Section id="segmentado" title="Controle segmentado e busca">
          <div className="max-w-md space-y-6">
            <Segmented
              label="Período"
              value={segment}
              onChange={setSegment}
              options={[
                { value: "dia", label: "Dia" },
                { value: "semana", label: "Semana" },
                { value: "mes", label: "Mês" },
              ]}
            />
            <SearchField value={query} onChange={setQuery} placeholder="Buscar pessoas" />
          </div>
        </Section>

        <Section id="cartoes" title="Cartões" description="Cantos de 22 px e sombra mínima; no escuro, sem sombra.">
          <div className="grid gap-4 md:grid-cols-3">
            {["Domingo", "MER HOME", "Escalas"].map((title, i) => (
              <Card key={title} className="reveal-on-scroll">
                <Icon name={(["calendar", "home", "list"] as const)[i]} size={28} className="text-accent-text" />
                <h3 className="title-2 mt-3">{title}</h3>
                <p className="mt-1 text-text-secondary">Texto de apoio do cartão, curto e direto.</p>
              </Card>
            ))}
          </div>
        </Section>

        <Section id="sheet" title="Sheet" description="Sobe de baixo no celular e aparece centralizada em telas maiores. Esc ou toque fora fecha.">
          <Button onClick={() => setSheet(true)}>Abrir sheet</Button>
          <Sheet open={sheet} onClose={() => setSheet(false)} title="Exemplo de sheet">
            <p className="text-text-secondary">Use para ações curtas sem sair da tela: confirmar, preencher um campo, ler um documento.</p>
            <Button block size="large" className="mt-6" onClick={() => setSheet(false)}>
              Entendi
            </Button>
          </Sheet>
        </Section>

        <Section id="avisos" title="Avisos e estados">
          <div className="grid gap-3 md:grid-cols-2">
            <Notice title="Informação">Algo útil de saber.</Notice>
            <Notice tone="success" title="Tudo certo">Contribuição confirmada.</Notice>
            <Notice tone="warning" title="Atenção">Prazo vence amanhã.</Notice>
            <Notice tone="error" title="Não deu certo">Confira sua conexão.</Notice>
          </div>
          <div className="mt-6 flex items-center gap-3 text-text-secondary">
            <Spinner /> Carregando
          </div>
        </Section>

        <Section id="barras" title="Barras" description="Barra de navegação translúcida com desfoque no topo; barra de abas embaixo no app do membro.">
          <div className="overflow-hidden rounded-card border border-separator/70">
            <div className="glass flex h-12 items-center justify-between px-4 border-b border-separator/60">
              <span className="text-accent-text inline-flex items-center gap-1">
                <Icon name="back" size={20} />
                Eu
              </span>
              <span className="headline">Privacidade</span>
              <span className="w-10" />
            </div>
            <div className="h-24 bg-bg-subtle" />
            <div className="glass grid grid-cols-5 border-t border-separator/60">
              {(
                [
                  ["home", "Início"],
                  ["calendar", "Agenda"],
                  ["play", "Conteúdo"],
                  ["heart", "Contribuir"],
                  ["person", "Eu"],
                ] as const
              ).map(([icon, label], i) => (
                <span key={label} className={`flex min-h-[52px] flex-col items-center justify-center gap-0.5 caption font-medium ${i === 0 ? "text-accent-text" : "text-text-secondary"}`}>
                  <Icon name={icon} size={24} />
                  {label}
                </span>
              ))}
            </div>
          </div>
        </Section>

        <Section id="acessibilidade" title="Acessibilidade" description="WCAG 2.2 AA: contraste conferido por teste automático, foco visível, alvos de 44 px, fonte que acompanha o tamanho escolhido no aparelho e movimento reduzido quando o sistema pede.">
          <ul className="space-y-2">
            {["Contraste AA de todos os pares de cor, nos dois temas", "Foco visível em laranja em todo elemento interativo", "Sheets e diálogos prendem o foco e fecham com Esc", "Animações desligadas com prefers-reduced-motion"].map((item) => (
              <li key={item} className="flex gap-2">
                <Icon name="check" size={20} className="mt-0.5 shrink-0 text-accent-text" />
                {item}
              </li>
            ))}
          </ul>
        </Section>
      </main>
    </>
  );
}
