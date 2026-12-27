import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { BOOKING_DATA, useAction, useCategories } from "../../api/hooks";
import { api } from "../../api/client";
import type { Account, Category, Transaction } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { CategoryIcon, InlineCategorySelect } from "../../components/CategorySelect";
import { categoryName } from "../../components/categories";
import { formatDate } from "../../components/format";
import { formatMoney } from "../../components/money";
import { ErrorAlert } from "../../components/ui";
import { Money } from "../accounts/common";

/** Angezeigter Name: eigener Name, Gegenseite oder Text der Buchung. */
export const titleOf = (t: Transaction) =>
  t.display_name ?? t.counterparty_name ?? t.purpose ?? t.booking_text ?? "Buchung";

export const canEdit = (a: Account | undefined) => Boolean(a && a.level !== "view" && !a.archived_at);

const transferText = (p: Transaction["parts"][number]) =>
  p.transfer &&
  `Umbuchung mit ${p.transfer.account_name}${p.transfer.status === "expected" ? " (Gegenbuchung erwartet)" : ""}`;

/** Zuordnung als Text: aufgeteilt, Umbuchung oder ohne Recht zum Ändern. */
function AssignmentText({ t, categories }: { t: Transaction; categories: Category[] }) {
  const single = t.parts.length === 1;
  return (
    <ul className="plain small">
      {t.parts.map((p) => (
        <li key={p.id}>
          <CategoryIcon category={categories.find((c) => c.id === p.category_id)} size={16} />{" "}
          {!single && `${formatMoney(p.amount)} `}
          {[transferText(p), categoryName(categories, p.category_id)].filter(Boolean).join(" · ") ||
            (single ? "" : "nicht zugeordnet")}
        </li>
      ))}
    </ul>
  );
}

export function TransactionList({
  items,
  accounts,
  showAccount = false,
  selected,
  onSelect,
  onOpen,
  onAssigned,
}: {
  items: Transaction[];
  accounts: Account[];
  /** Bei Umsätzen mehrerer Konten steht der Kontoname an jeder Buchung. */
  showAccount?: boolean;
  /** Nur bei Mehrfachauswahl */
  selected?: Set<string>;
  onSelect?: (id: string, on: boolean) => void;
  onOpen: (t: Transaction) => void;
  onAssigned?: (message: ReactNode) => void;
}) {
  const { can } = useAuth();
  const categories = useCategories().data?.categories ?? [];
  const assign = useAction(
    (v: { id: string; category: string }) =>
      api.post("/transactions/categorize", { ids: [v.id], category_id: v.category || null }),
    BOOKING_DATA,
  );
  return (
    <>
      <ErrorAlert error={assign.error} />
      <ul className="plain tx-list">
        {items.map((t) => {
          const title = titleOf(t);
          const account = accounts.find((a) => a.id === t.account_id);
          const only = t.parts.length === 1 ? t.parts[0]! : null;
          const about = `${title}, ${formatDate(t.booking_date)}`;
          return (
            <li key={t.id} className={showAccount && account ? `acc-${account.color}` : undefined}>
              {selected && canEdit(account) && (
                <label className="tx-check">
                  <input
                    type="checkbox"
                    aria-label={`${about} auswählen`}
                    checked={selected.has(t.id)}
                    onChange={(e) => onSelect?.(t.id, e.target.checked)}
                  />
                </label>
              )}
              <button type="button" className="tx-row" onClick={() => onOpen(t)}>
                <span className="tx-date">{formatDate(t.booking_date)}</span>
                <span className="tx-main">
                  <strong>{title}</strong>
                  {t.purpose && t.purpose !== title && <span className="tx-purpose">{t.purpose}</span>}
                  {t.note && <span className="tx-purpose">Notiz: {t.note}</span>}
                  {(t.tags.length > 0 || t.receipts.length > 0) && (
                    <span className="tag-list">
                      {t.tags.map((tag) => (
                        <span key={tag} className="tag">
                          <span className="sr-only">Schlagwort </span>
                          {tag}
                        </span>
                      ))}
                      {t.receipts.length > 0 && (
                        <span className="badge">
                          {t.receipts.length === 1 ? "1 Beleg" : `${t.receipts.length} Belege`}
                        </span>
                      )}
                    </span>
                  )}
                  {showAccount && account && <span className="small muted">{account.name}</span>}
                </span>
                <span className="tx-amount">
                  <Money value={t.amount} />
                  {t.source === "manual" && (
                    <span className="badge">{t.adjustment ? "Kassensturz" : "manuell"}</span>
                  )}
                  {t.corrected && <span className="badge">berichtigt</span>}
                  {t.pending && <span className="badge warn">vorgemerkt</span>}
                </span>
              </button>
              <div className="tx-assign">
                {only && !only.transfer && canEdit(account) ? (
                  <>
                    <CategoryIcon category={categories.find((c) => c.id === only.category_id)} />
                    <InlineCategorySelect
                      label={`Kategorie zu ${about}`}
                      value={only.category_id ?? ""}
                      disabled={assign.isPending}
                      onCommit={(category) =>
                        assign.mutate(
                          { id: t.id, category },
                          {
                            onSuccess: () =>
                              onAssigned?.(
                                category ? (
                                  <>
                                    „{title}“ gehört jetzt zu {categoryName(categories, category)}.{" "}
                                    {can("rules.manage") && (
                                      <Link to={`/regeln?aus=${t.id}`}>Regel daraus erstellen</Link>
                                    )}
                                  </>
                                ) : (
                                  `„${title}“ hat jetzt keine Kategorie.`
                                ),
                              ),
                          },
                        )
                      }
                    />
                  </>
                ) : (
                  <AssignmentText t={t} categories={categories} />
                )}
              </div>
            </li>
          );
        })}
      </ul>
    </>
  );
}
