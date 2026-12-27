import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import type {
  AccountAlert,
  AccountList,
  BookingTemplate,
  CategoryList,
  Connection,
  HouseholdAccess,
  Inbox,
  Option,
  Permission,
  Role,
  Rule,
  StatementImport,
  Tag,
  Tasks,
  TransferOverview,
} from "./types";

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
export const BOOKING_DATA = [
  ["accounts"],
  ["transactions"],
  ["imports"],
  ["categories"],
  ["transfers"],
  ["tasks"],
  ["reports"],
  ["tags"],
  ["templates"],
];
export const useTags = () => useQuery({ queryKey: ["tags"], queryFn: () => api.get<Tag[]>("/tags") });
export const useTemplates = () =>
  useQuery({ queryKey: ["templates"], queryFn: () => api.get<BookingTemplate[]>("/booking-templates") });
export const useInbox = (id: string) =>
  useQuery({ queryKey: ["inbox", id], queryFn: () => api.get<Inbox>(`/accounts/${id}/inbox`) });
export const useCategories = () =>
  useQuery({ queryKey: ["categories"], queryFn: () => api.get<CategoryList>("/categories") });
export const useRules = () => useQuery({ queryKey: ["rules"], queryFn: () => api.get<Rule[]>("/rules") });
export const useTransfers = () =>
  useQuery({ queryKey: ["transfers"], queryFn: () => api.get<TransferOverview>("/transfers") });
export const useTasks = (enabled: boolean) =>
  useQuery({ queryKey: ["tasks"], queryFn: () => api.get<Tasks>("/tasks"), enabled });
/** Alles, was ein Bankabruf ändert. */
export const BANK_DATA = [...BOOKING_DATA, ["bank"], ["notifications"]];
export const useConnections = (enabled = true) =>
  useQuery({
    queryKey: ["bank", "connections"],
    queryFn: () => api.get<Connection[]>("/bank/connections"),
    enabled,
  });
export const useImports = (accountId?: string) =>
  useQuery({
    queryKey: ["imports", "list", accountId ?? "all"],
    queryFn: () => api.get<StatementImport[]>(`/imports${accountId ? `?account_id=${accountId}` : ""}`),
  });

/** Auswertung; beim Wechsel des Filters bleibt die alte Ansicht stehen, bis die neue da ist. */
export const useReport = <T>(path: string, enabled = true) =>
  useQuery({
    queryKey: ["reports", path],
    queryFn: () => api.get<T>(path),
    placeholderData: keepPreviousData,
    enabled,
  });
export const useAccountAlert = (id: string) =>
  useQuery({
    queryKey: ["account-alert", id],
    queryFn: () => api.get<AccountAlert>(`/accounts/${id}/alert`),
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
