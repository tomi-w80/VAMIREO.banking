import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import type { AccountList, HouseholdAccess, Option, Permission, Role, StatementImport } from "./types";

export const useRoles = (enabled = true) =>
  useQuery({ queryKey: ["roles"], queryFn: () => api.get<Role[]>("/admin/roles"), enabled });
export const usePermissions = () =>
  useQuery({ queryKey: ["permissions"], queryFn: () => api.get<Permission[]>("/admin/permissions") });
export const useUserOptions = () =>
  useQuery({ queryKey: ["user-options"], queryFn: () => api.get<Option[]>("/admin/user-options") });

export const useAccounts = () =>
  useQuery({ queryKey: ["accounts"], queryFn: () => api.get<AccountList>("/accounts") });
export const useHousehold = () =>
  useQuery({ queryKey: ["household"], queryFn: () => api.get<HouseholdAccess>("/household/access") });

/** Alles, was sich durch Buchungen und Importe ändert. */
export const BOOKING_DATA = [["accounts"], ["transactions"], ["imports"]];
export const useImports = (accountId?: string) =>
  useQuery({
    queryKey: ["imports", "list", accountId ?? "all"],
    queryFn: () => api.get<StatementImport[]>(`/imports${accountId ? `?account_id=${accountId}` : ""}`),
  });

/** Mutation mit anschließender Aktualisierung der angegebenen Abfragen. */
export function useAction<TArgs, TResult = unknown>(
  fn: (a: TArgs) => Promise<TResult>,
  invalidate: string[][],
) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => invalidate.forEach((k) => qc.invalidateQueries({ queryKey: k })),
  });
}
