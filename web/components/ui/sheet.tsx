"use client";

import { useEffect, useRef, type ReactNode } from "react";

import { Icon } from "./icon";

/**
 * Sheet that slides up from the bottom on phones and appears centered on larger screens.
 * Built on <dialog>: focus stays inside, Esc closes it and screen readers announce it as modal.
 */
export function Sheet({ open, onClose, title, children, dismissible = true }: { open: boolean; onClose: () => void; title: string; children: ReactNode; dismissible?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        if (dismissible) onClose();
      }}
      onClick={(e) => {
        if (dismissible && e.target === ref.current) onClose();
      }}
      className="m-0 mt-auto sm:m-auto w-full max-w-full sm:max-w-lg max-h-[92dvh] bg-surface text-text rounded-t-sheet sm:rounded-sheet p-0 shadow-[var(--shadow-sheet)] backdrop:bg-[var(--sheet-backdrop)] open:animate-[sheet-up_var(--duration)_var(--ease-out)] sm:open:animate-[fade-in_var(--duration)_var(--ease-out)] backdrop:animate-[fade-in_var(--duration)_var(--ease)]"
    >
      <div className="sticky top-0 z-10 bg-surface/95 backdrop-blur px-5 pt-2.5 pb-3">
        <div className="mx-auto mb-2.5 h-[5px] w-9 rounded-full bg-separator sm:hidden" aria-hidden="true" />
        <div className="flex items-center justify-between gap-3">
          <h2 className="title-2">{title}</h2>
          {dismissible && (
            <button type="button" onClick={onClose} className="grid place-items-center h-11 w-11 -mr-2 rounded-full text-text-secondary hover:bg-fill" aria-label="Fechar">
              <Icon name="close" size={20} />
            </button>
          )}
        </div>
      </div>
      <div className="px-5 pb-[max(1.5rem,env(safe-area-inset-bottom))]">{children}</div>
    </dialog>
  );
}
