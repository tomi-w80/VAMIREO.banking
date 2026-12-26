import { useState } from "react";
import { api } from "../../api/client";
import { useAction, useConnections } from "../../api/hooks";
import type { Account, SyncRun } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { formatDate, formatDateTime } from "../../components/format";
import { Alert, ErrorAlert } from "../../components/ui";
import { Money } from "../accounts/common";
import { SyncDialog } from "./SyncDialog";

/** Letzter Abruf, Saldo der Bank und Abweichung (B-K-06, B-UI-05); Abruf nur über einen eigenen Zugang. */
export function AccountBankInfo({ account }: { account: Account }) {
  const { can } = useAuth();
  const { bank } = account;
  const connections = useConnections(bank.online && can("connections.manage")).data;
  const own = connections?.find(
    (c) => c.is_own && c.accounts.some((a) => a.state === "linked" && a.account?.id === account.id),
  );
  const [run, setRun] = useState<string | null>(null);
  const start = useAction(
    async () =>
      own!.open_run ??
      (await api.post<SyncRun>(`/bank/connections/${own!.id}/sync`, { account_id: account.id })).id,
    [["bank"]],
  );
  const differs = bank.difference !== null && Number(bank.difference) !== 0;
  if (!bank.online && bank.balance === null) return null;
  return (
    <div>
      {bank.balance !== null && account.balance_source !== "bank" && (
        <p className="small muted">
          Saldo der Bank: <Money value={bank.balance} /> (Stand {formatDate(bank.balance_date)})
        </p>
      )}
      {bank.online && (
        <p className="small muted">Letzter erfolgreicher Abruf: {formatDateTime(bank.last_success_at)}</p>
      )}
      {differs && (
        <Alert kind="warn">
          Der berechnete Kontostand weicht um <Money value={bank.difference!} /> vom Saldo der Bank ab.
          Häufige Ursachen sind ein falscher Anfangssaldo oder eine fehlende oder doppelte Buchung.
        </Alert>
      )}
      <ErrorAlert error={start.error} />
      {own && !account.archived_at && (
        <button
          className="btn"
          disabled={start.isPending}
          onClick={() => start.mutate(undefined, { onSuccess: setRun })}
        >
          {own.open_run ? "Abruf öffnen" : "Abrufen"}
        </button>
      )}
      {run && <SyncDialog runIds={[run]} onClose={() => setRun(null)} />}
    </div>
  );
}
