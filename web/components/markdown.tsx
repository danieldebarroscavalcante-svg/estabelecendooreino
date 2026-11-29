import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

/** Renders the legal documents and other long texts written in Markdown. */
export function Markdown({ children }: { children: string }) {
  return (
    <div className="space-y-4 [&_a]:text-accent-text [&_a]:underline [&_a]:underline-offset-2">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: ({ children }) => <h1 className="title-1 pt-2">{children}</h1>,
          h2: ({ children }) => <h2 className="title-2 pt-4">{children}</h2>,
          p: ({ children }) => <p className="text-text">{children}</p>,
          ul: ({ children }) => <ul className="list-disc space-y-1.5 pl-5">{children}</ul>,
          blockquote: ({ children }) => <blockquote className="rounded-control bg-fill px-4 py-3 footnote text-text-secondary [&_p]:text-text-secondary">{children}</blockquote>,
          table: ({ children }) => (
            <div className="overflow-x-auto rounded-control border border-separator">
              <table className="w-full text-left footnote">{children}</table>
            </div>
          ),
          th: ({ children }) => <th className="bg-fill px-3 py-2 font-semibold">{children}</th>,
          td: ({ children }) => <td className="border-t border-separator px-3 py-2 align-top">{children}</td>,
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}
