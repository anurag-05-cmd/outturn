import { useRef, useEffect, type ReactNode } from "react";
import { X } from "lucide-react";
export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <article>
        <header>
          <h2>{title}</h2>
          <button aria-label="Close" className="plain" onClick={close}>
            <X />
          </button>
        </header>
        {children}
      </article>
    </dialog>
  );
}
export function Result({ reason }: { reason: string }) {
  const color =
    reason === "Reconciled"
      ? "green"
      : reason === "Amount mismatch"
        ? "red"
        : "amber";
  return (
    <span className={"result " + color}>
      <i />
      {reason}
    </span>
  );
}
