export type SessionStage = "full" | "mfa_required" | "mfa_setup_required" | "password_change_required";
export interface MeUser {
  id: string;
  username: string;
  first_name: string;
  last_name: string;
  display_name: string;
  email: string | null;
  account_type: "local" | "ldap";
  mfa_enabled: boolean;
  must_change_password: boolean;
}
export interface Grant {
  role_key: string;
  role_name: string;
  scope_type: string;
}
export interface AppLink {
  key: string;
  label: string;
  url: string;
}
export interface Workspace {
  organization_name: string;
  app_links: AppLink[];
  avatar_url: string | null;
}
export interface Me {
  user: MeUser;
  csrf_token: string;
  session_stage: SessionStage;
  permissions: string[];
  grants: Grant[];
  has_business_role: boolean;
  workspace: Workspace | null;
}
export interface Branding {
  product_name: string;
  version: string;
  logo_url: string;
  logo_custom: boolean;
  windows_login?: boolean;
  windows_login_auto?: boolean;
  passkey_host?: string | null;
}
export interface Passkey {
  id: string;
  name: string;
  host: string;
  synced: boolean;
  created_at: string;
  last_used_at: string | null;
}
export interface PasskeyList {
  host: string | null;
  allowed: boolean;
  items: Passkey[];
}
export interface Assignment {
  id: string;
  role_id: string;
  role_name: string;
  role_key: string;
  scope_type: string;
  reason: string | null;
  granted_by: string | null;
  granted_at: string;
  valid_until: string | null;
  revoked_at: string | null;
  admin_rights_ineffective?: boolean;
}
export interface UserListItem {
  id: string;
  username: string;
  first_name: string;
  last_name: string;
  email: string | null;
  account_type: "local" | "ldap";
  is_active: boolean;
  mfa_enabled: boolean;
  last_login_at: string | null;
  role_names: string[];
}
export interface UserDetail extends UserListItem {
  directory_dn: string | null;
  ldap_last_sync_at: string | null;
  must_change_password: boolean;
  locked_until: string | null;
  created_at: string;
  version: number;
  assignments: Assignment[];
}
export interface Permission {
  key: string;
  category: string;
  description: string;
  kind: "system" | "object";
}
export interface Role {
  id: string;
  key: string;
  name: string;
  description: string;
  is_system: boolean;
  version: number;
  permissions: string[];
  active_assignments: number;
}
export interface Option {
  id: string;
  label: string;
}
export interface LdapConfig {
  enabled: boolean;
  mode: "active_directory" | "generic";
  server_hosts: string[];
  port: number;
  security: "ldaps" | "starttls";
  base_dn: string;
  bind_dn: string;
  bind_password_set: boolean;
  user_filter: string;
  access_group_dn: string;
  nested_groups: boolean;
  active_filter: string | null;
  attr_username: string;
  attr_directory_id: string;
  attr_first_name: string;
  attr_last_name: string;
  attr_email: string;
  ca_certificates_pem: string;
  ca_certificates: { subject: string; not_after: string }[];
  revalidate_interval_seconds: number;
  timeout_seconds: number;
  version: number;
  updated_at: string | null;
}
export interface LdapTestResult {
  success: boolean;
  message: string;
  details: Record<string, unknown>;
}
export interface AppLinkSetting {
  name: string;
  url: string;
}
export interface SystemSettings {
  version: number;
  session_idle_minutes: number;
  session_absolute_hours: number;
  local_lockout_threshold: number;
  local_lockout_minutes: number;
  login_rate_limit_per_ip: number;
  app_base_url: string;
  release_mail_enabled: boolean;
  /** Freie Liste der Links zu weiteren Anwendungen (TA-Q02). */
  app_links: AppLinkSetting[];
  audit_retention_months: number;
  transfer_days: number;
  notification_retention_days: number;
  /** Zuletzt per E-Mail gemeldete Version (nur lesend). */
  release_notification: { version: string; notified_at: string; recipients: number } | null;
}
export interface AuditEntry {
  id: number;
  occurred_at: string;
  actor_type: string;
  actor_user_id: string | null;
  actor_name: string | null;
  action: string;
  object_type: string | null;
  object_id: string | null;
  details: Record<string, unknown>;
}
export interface SystemInfo {
  product: string;
  version: string;
  environment: string;
  database: { server_version: string; migration: string };
  redis: { reachable: boolean };
}
export interface OutboxMessage {
  id: string;
  audience: string;
  template_key: string | null;
  to_address: string;
  subject: string;
  status: "ausstehend" | "wird_gesendet" | "an_smtp_uebergeben" | "fehlgeschlagen" | "abgebrochen";
  attempts: number;
  max_attempts: number;
  next_attempt_at: string | null;
  handed_over_at: string | null;
  last_error: string | null;
  created_at: string;
  body_text?: string;
  created_by?: string | null;
  has_calendar?: boolean;
  is_copy?: boolean;
}
export interface AppNotification {
  id: string;
  type: string;
  text: string;
  link: string | null;
  read_at: string | null;
  created_at: string;
}
export interface MailLogEntry {
  id: string;
  created_at: string;
  to_address: string;
  template_key: string | null;
  subject: string;
  status: OutboxMessage["status"];
  attempts: number;
  last_error: string | null;
  handed_over_at: string | null;
  related_type: string | null;
}
export interface MailLogPage {
  items: MailLogEntry[];
  total: number;
}
/** Stammdaten des Haushalts (sys → Organisation). */
export interface Organization {
  version: number;
  logo_custom: boolean;
  name: string;
  short_name: string | null;
  street: string | null;
  postal_code: string | null;
  city: string | null;
  country: string;
  phone: string | null;
  email: string | null;
  website: string | null;
}

export type AccountLevel = "view" | "edit" | "manage";
/** Konto aus Sicht der angemeldeten Person; Beträge sind Texte wie „-12.50“ (nie Gleitkommazahlen). */
/** Bankabruf eines Kontos; Beträge als Text. */
export interface AccountBank {
  online: boolean;
  last_success_at: string | null;
  balance: string | null;
  balance_date: string | null;
  reported_at: string | null;
  difference: string | null;
}
export interface Account {
  id: string;
  name: string;
  type: string;
  bank_name: string | null;
  holder: string | null;
  iban: string | null;
  card_last4: string | null;
  currency: string;
  opening_balance: string;
  opening_date: string;
  balance: string;
  balance_date: string;
  balance_source: "opening" | "computed" | "bank";
  transactions: number;
  bank: AccountBank;
  /** Konto der Simulationsbank (B-F-15) */
  simulated: boolean;
  group_name: string | null;
  color: string;
  include_in_total: boolean;
  archived_at: string | null;
  level: AccountLevel;
  version: number;
}
export interface AccountList {
  accounts: Account[];
  total: string;
  counted: number;
}
export interface HouseholdPerson {
  id: string;
  name: string;
  all_accounts: boolean;
  max_level: AccountLevel | null;
  active: boolean;
  is_self: boolean;
}
export interface HouseholdAccess {
  persons: HouseholdPerson[];
  accounts: { id: string; name: string; group_name: string | null; archived: boolean }[];
  grants: { account_id: string; user_id: string; level: AccountLevel }[];
}

export interface Transaction {
  id: string;
  account_id: string;
  source: "manual" | "import" | "bank";
  /** Vorgemerkt: noch nicht gebucht, zählt nicht zum Saldo. */
  pending: boolean;
  import_id: string | null;
  booking_date: string;
  value_date: string | null;
  amount: string;
  counterparty_name: string | null;
  counterparty_iban: string | null;
  counterparty_bic: string | null;
  purpose: string | null;
  booking_text: string | null;
  bank_reference: string | null;
  end_to_end_id: string | null;
  mandate_reference: string | null;
  creditor_id: string | null;
  original_amount: string | null;
  card_last4: string | null;
  /** Eigene Angaben, auch bei importierten Buchungen änderbar. */
  display_name: string | null;
  note: string | null;
  tags: string[];
  receipts: Receipt[];
  /** Differenz aus einem Kassensturz (B-I-34) */
  adjustment: boolean;
  /** In der Importvorschau berichtigt: Feld → in der Datei gelesener Wert (B-I-22) */
  corrected: Corrected | null;
  /** Von Hand erfasste Angaben vor dem Zusammenführen mit einem importierten Umsatz. */
  manual_data: {
    booking_date: string;
    amount: string;
    counterparty_name: string | null;
    purpose: string | null;
  } | null;
  /** Immer mindestens einer; mehrere bedeuten eine aufgeteilte Buchung (B-C-04). */
  parts: TransactionPart[];
  version: number;
}
export interface Receipt {
  id: string;
  file_name: string;
  mime: string;
  file_size: number;
}
/** Nur berichtigte Felder; null: Die Angabe war nicht lesbar oder leer. */
export type Corrected = Partial<
  Record<"booking_date" | "amount" | "currency" | "counterparty_name" | "purpose", string | null>
>;
export interface Tag {
  name: string;
  count: number;
}
/** Mögliche Gegenbuchung einer Sammelbuchung (B-U-09) */
export interface Candidate {
  part_id: string;
  transaction_id: string;
  account_id: string;
  booking_date: string;
  name: string | null;
  purpose: string | null;
  amount: string;
}
export type TemplateInterval = "weekly" | "biweekly" | "monthly" | "quarterly" | "halfyearly" | "yearly";
export interface BookingTemplate {
  id: string;
  account_id: string;
  amount: string;
  counterparty_name: string | null;
  purpose: string | null;
  note: string | null;
  tags: string[];
  category_id: string | null;
  counter_account_id: string | null;
  interval: TemplateInterval;
  /** null: alle Termine sind gebucht */
  next_date: string | null;
  end_date: string | null;
  automatic: boolean;
  is_active: boolean;
  version: number;
  due: boolean;
  editable: boolean;
}
export interface Inbox {
  available: boolean;
  folder: string | null;
  automatic: boolean;
  last_file_at: string | null;
  last_error: string | null;
  set_by: string | null;
}
export interface TransactionPart {
  id: string;
  amount: string;
  category_id: string | null;
  category_source: "manual" | "rule" | null;
  /** Name fehlt bei Regeln, die die Person nicht sehen darf. */
  rule: { id: string | null; name: string | null } | null;
  note: string | null;
  transfer: {
    id: string;
    account_id: string;
    account_name: string;
    status: "linked" | "expected";
    source: "auto" | "manual" | "rule";
    counter_transaction_id: string | null;
    counter_created: boolean;
  } | null;
}
export interface TransactionPage {
  items: Transaction[];
  total: number;
  sum_in: string;
  sum_out: string;
  /** Umbuchungen zwischen den betrachteten Konten, nicht in den Summen enthalten (B-U-05). */
  neutral: number;
}
export type Direction = "in" | "out";
export interface Category {
  id: string;
  parent_id: string | null;
  name: string;
  direction: Direction | "both";
  color: string;
  icon: string;
  is_active: boolean;
  version: number;
  transactions: number;
}
export interface CategoryList {
  categories: Category[];
  complete: boolean;
}
export interface RuleData {
  name: string;
  is_active: boolean;
  counterparty: string | null;
  iban: string | null;
  creditor_id: string | null;
  text: string | null;
  amount_min: string | null;
  amount_max: string | null;
  account_id: string | null;
  direction: Direction | null;
  category_id: string | null;
  display_name: string | null;
  transfer_account_id: string | null;
  transfer_create: boolean;
}
export interface Rule extends RuleData {
  id: string;
  owner: string | null;
  own: boolean;
  editable: boolean;
  version: number;
}
export interface RulePreview {
  matching: number;
  changing: number;
  earlier: number;
  manual: number;
  samples: Transaction[];
}
export interface TransferSide {
  part_id: string;
  part_amount: string;
  transaction: Transaction;
}
export interface TransferOverview {
  proposals: { out: TransferSide; into: TransferSide; reason: string }[];
  waiting: { transfer_id: string; side: TransferSide; account_id: string; can_create: boolean }[];
}
export interface Tasks {
  unassigned: number;
  proposals: number;
  waiting: number;
  templates: number;
  imports: number;
}
export type ImportDecision = "import" | "merge" | "skip";
export interface StatementImport {
  id: string;
  account_id: string;
  account_name: string;
  level: AccountLevel;
  format: string;
  format_label: string;
  status: "preview" | "applied" | "filed";
  file_name: string;
  file_size: number;
  created_at: string;
  applied_at: string | null;
  transactions: number;
  version: number;
}
export interface ImportRow {
  id: string;
  position: number;
  booking_date: string | null;
  value_date: string | null;
  amount: string | null;
  counterparty_name: string | null;
  purpose: string | null;
  booking_text: string | null;
  original_amount: string | null;
  action: "new" | "match" | "duplicate" | "possible_duplicate" | "pending" | "outside" | "error";
  messages: string[];
  decision: ImportDecision;
  match: {
    id: string;
    booking_date: string;
    counterparty_name: string | null;
    purpose: string | null;
    note: string | null;
  } | null;
  /** Berichtigt: Feld → in der Datei gelesener Wert */
  original: Corrected | null;
}
export interface ImportMapping {
  sheet: string | null;
  delimiter: string | null;
  header_row: number;
  columns: Record<string, string>;
  date_format: string;
  decimal: "," | ".";
  invert: boolean;
  pending_values: string[];
  debit_values: string[];
}
export interface ImportDetail extends StatementImport {
  period: [string, string] | null;
  errors: string[];
  warnings: string[];
  problems: string[];
  needs_mapping: boolean;
  headers: string[];
  sheets: string[];
  mapping: ImportMapping | null;
  fields: Record<string, string>;
  counts: Record<string, number>;
  sum_in: string;
  sum_out: string;
  balance: { date: string; file: string; computed: string; ok: boolean; derived: boolean } | null;
  revert: { removed: number; restored: number; with_own_data: number } | null;
  rows: ImportRow[];
}

// ---------------------------------------------------------------- Bankabruf
export interface Bank {
  id: string;
  name: string;
  blz: string;
  login_label: string;
  hint: string | null;
  simulation: boolean;
  ready: boolean;
}
export interface AccountRef {
  id: string;
  name: string;
}
export interface ConnectionAccount {
  id: string;
  iban: string | null;
  product: string | null;
  holder: string | null;
  type: string;
  can_balance: boolean;
  can_transactions: boolean;
  state: "open" | "linked" | "ignored";
  account: AccountRef | null;
  suggestion: AccountRef | null;
  missing: boolean;
  last_success_at: string | null;
}
export interface Connection {
  id: string;
  name: string;
  bank_name: string;
  login_label: string;
  simulation: boolean;
  owner_name: string;
  is_own: boolean;
  status: "new" | "active" | "halted";
  halt_message: string | null;
  approval_needed: boolean;
  last_success_at: string | null;
  schedule: string[];
  accounts: ConnectionAccount[];
  login_masked: string | null;
  pin_saved: boolean;
  tan_method: string | null;
  tan_medium: string | null;
  open_run: string | null;
  version: number;
}
export interface SyncPrompt {
  id: string;
  kind: "pin" | "method" | "medium" | "confirm" | "tan";
  text: string;
  choices: { value: string; label: string }[];
  image: string | null;
  method: string | null;
  expires_at: string;
}
export interface SyncResult {
  label: string;
  status: "ok" | "failed" | "skipped";
  message: string | null;
  messages: string[];
  new: number;
  merged: number;
  known: number;
  pending: number;
  balance: string | null;
  balance_date: string | null;
}
export interface SyncRun {
  id: string;
  connection_id: string;
  connection_name: string;
  simulation: boolean;
  trigger: "setup" | "manual" | "schedule";
  status:
    "queued" | "running" | "waiting" | "done" | "partial" | "failed" | "approval" | "cancelled" | "expired";
  prompt: SyncPrompt | null;
  message: string | null;
  bank_codes: string[];
  created_at: string;
  finished_at: string | null;
  results: SyncResult[];
}
export interface BankEntry {
  id: string;
  kind: "fints" | "simulation";
  name: string;
  blz: string;
  bic: string | null;
  url: string;
  login_label: string;
  hint: string | null;
  is_active: boolean;
  connections: number;
  version: number;
}
export interface BankingSettings {
  product_set: boolean;
  product_masked: string | null;
  simulation: boolean;
  version: number;
}
export interface NotificationPreference {
  type: string;
  label: string;
  email: boolean;
  /** Einstellbarer Hinweis (B-N-02) */
  optional: boolean;
  enabled: boolean;
  amount: string | null;
}

// ------------------------------------------------------------------------------------------ Auswertungen
export interface ReportAccount {
  id: string;
  name: string;
  color: string;
  archived: boolean;
  simulated: boolean;
}
export interface Report {
  accounts: ReportAccount[];
  date_from: string;
  date_to: string;
}
export interface Flow {
  date_from: string;
  date_to: string;
  income: string;
  expense: string;
  balance: string;
}
export interface Cashflow extends Report {
  unit: "month" | "year";
  total: Flow;
  periods: Flow[];
  comparison: { current: Flow; previous: Flow; incomplete: string[] };
  unassigned: number;
}
export interface CategorySum {
  /** Kategorie, „none“ oder „transfer“ */
  key: string;
  name: string;
  amount: string;
  opposite: string;
  previous: string;
  transactions: number;
  children: CategorySum[];
  exact: boolean;
}
export interface CategoryReport extends Report {
  direction: "in" | "out";
  total: string;
  previous_total: string;
  compare_from: string;
  compare_to: string;
  rows: CategorySum[];
}
export interface Wealth extends Report {
  unit: "day" | "month";
  points: { day: string; total: string | null; uncertain: string[] }[];
  series: { account_id: string; values: (string | null)[] }[];
}
export interface Budget {
  category_id: string;
  amount: string;
  spent: string;
  remaining: string;
  exceeded: boolean;
  since: string;
}
export interface BudgetList {
  month: string;
  household: boolean;
  can_edit: boolean;
  accounts: ReportAccount[];
  items: Budget[];
  total: string;
  total_spent: string;
}
export interface Recurring {
  key: string;
  account_id: string;
  name: string;
  category_id: string | null;
  interval: "weekly" | "monthly" | "quarterly" | "halfyearly" | "yearly";
  amount: string;
  last_date: string;
  next_date: string;
  count: number;
  neutral: boolean;
  hidden: boolean;
}
export interface Forecast extends Report {
  weeks: number;
  start: string;
  end: string;
  lowest: { day: string; total: string };
  points: { day: string; total: string }[];
  events: { day: string; key: string; name: string; account_id: string; amount: string; neutral: boolean }[];
  by_account: { account_id: string; balance: string; end: string; lowest: string; lowest_day: string }[];
  recurring: Recurring[];
}
export interface AccountAlert {
  balance_below: string | null;
  statement_days: number | null;
}
