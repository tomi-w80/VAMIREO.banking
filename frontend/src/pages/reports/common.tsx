import type { ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { API } from "../../api/client";
import { useAccounts } from "../../api/hooks";
import type { Report, ReportAccount } from "../../api/types";
import { AccountPicker } from "../../components/AccountPicker";
import { formatDate, today } from "../../components/format";
import { Alert, ErrorAlert, Field, Loading, SelectField } from "../../components/ui";
import { Money } from "../accounts/common";
import { PERIODS, resolvePeriod } from "./period";

/** Filter in der Adresszeile: So lassen sich Auswertungen als Lesezeichen ablegen. */
export function useReportFilter(fallback: string) {
  const [params, setParams] = useSearchParams();
  const set = (changes: Record<string, string>) =>
    setParams(
      (old) => {
        const next = new URLSearchParams(old);
        for (const [k, v] of Object.entries(changes)) {
          if (v) next.set(k, v);
          else next.delete(k);
        }
        return next;
      },
      { replace: true },
    );
  const period = resolvePeriod(params, fallback, today());
  const accounts = (params.get("konto") ?? "").split(",").filter(Boolean);
  const query = new URLSearchParams({ date_from: period.from, date_to: period.to });
  for (const id of accounts) query.append("account_id", id);
  return { params, set, period, accounts, query };
}
export type ReportFilterState = ReturnType<typeof useReportFilter>;

export function AccountFilter({ f }: { f: Pick<ReportFilterState, "accounts" | "set"> }) {
  const all = useAccounts().data?.accounts ?? [];
  return (
    <AccountPicker
      accounts={all}
      value={f.accounts}
      onChange={(ids) => f.set({ konto: ids.join(",") })}
      empty="Wie Gesamtsaldo"
    />
  );
}

export function ReportFilter({ f, children }: { f: ReportFilterState; children?: ReactNode }) {
  const { period, set } = f;
  return (
    <section className="card" aria-label="Filter">
      <div className="report-filter">
        <SelectField
          label="Zeitraum"
          value={period.key}
          options={PERIODS}
          onChange={(v) =>
            set(
              v === "frei"
                ? { zeitraum: v, von: period.from, bis: period.to }
                : { zeitraum: v, von: "", bis: "" },
            )
          }
        />
        {period.key === "frei" && (
          <>
            <Field
              label="Von"
              type="date"
              value={period.from}
              onChange={(e) => e.target.value && set({ von: e.target.value })}
            />
            <Field
              label="Bis"
              type="date"
              value={period.to}
              onChange={(e) => e.target.value && set({ bis: e.target.value })}
            />
          </>
        )}
        <AccountFilter f={f} />
        {children}
      </div>
    </section>
  );
}

/** Jede Auswertung nennt ihre Konten (B-A-04). */
export function Included({ accounts }: { accounts: ReportAccount[] }) {
  if (accounts.length === 0) return <Alert>Für diese Auswertung gibt es kein Konto.</Alert>;
  return (
    <p className="small muted report-accounts">
      Einbezogen:{" "}
      {accounts
        .map((a) => a.name + (a.simulated ? " (Simulation)" : "") + (a.archived ? " (archiviert)" : ""))
        .join(", ")}
    </p>
  );
}

export function ExportLinks({ path, query }: { path: string; query: URLSearchParams | string }) {
  const separator = String(query) ? "&" : "";
  return (
    <div className="row">
      {(["pdf", "csv"] as const).map((format) => (
        <a key={format} className="btn" href={`${API}${path}?${query}${separator}format=${format}`}>
          {format === "pdf" ? "Als PDF" : "Als CSV"}
        </a>
      ))}
    </div>
  );
}

/** Lade- und Fehlerzustand; beim Nachladen bleibt der alte Stand gedimmt stehen. */
export function ReportBody<T extends Pick<Report, "accounts">>({
  q,
  children,
}: {
  q: { data: T | undefined; error: unknown; isLoading: boolean; isPlaceholderData: boolean };
  children: (data: T) => ReactNode;
}) {
  if (q.error) return <ErrorAlert error={q.error} />;
  if (!q.data) return <Loading />;
  return (
    <div className={q.isPlaceholderData ? "stale" : undefined} aria-busy={q.isPlaceholderData}>
      {children(q.data)}
    </div>
  );
}

/** Betrag, der zur passenden Umsatzliste führt (B-UI-03). */
export function MoneyLink({ value, to, label }: { value: string; to: string; label: string }) {
  return (
    <Link className="money-link" to={to} aria-label={label}>
      <Money value={value} />
    </Link>
  );
}

export const periodText = (r: { date_from: string; date_to: string }) =>
  `${formatDate(r.date_from)} bis ${formatDate(r.date_to)}`;
