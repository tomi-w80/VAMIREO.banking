import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { Loading } from "./components/ui";
import { AccountPage } from "./pages/AccountPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage, MfaSetupPage, MfaVerifyPage, PasswordChangePage } from "./pages/LoginPage";
import { BankPage } from "./pages/bank/BankPage";
import { AuditPage } from "./pages/admin/AuditPage";
import { BankingPage } from "./pages/admin/BankingPage";
import { LdapPage } from "./pages/admin/LdapPage";
import { MailLogPage } from "./pages/admin/MailLogPage";
import { OrganizationPage } from "./pages/admin/OrganizationPage";
import { AccountDetailPage, NewAccountPage } from "./pages/accounts/AccountDetailPage";
import { AccountsPage } from "./pages/accounts/AccountsPage";
import { HouseholdPage } from "./pages/accounts/HouseholdPage";
import { CategoriesPage } from "./pages/assignment/CategoriesPage";
import { RulesPage } from "./pages/assignment/RulesPage";
import { TransfersPage } from "./pages/assignment/TransfersPage";
import { ImportDetailPage } from "./pages/imports/ImportDetailPage";
import { ImportPage } from "./pages/imports/ImportPage";
import { BudgetsPage } from "./pages/reports/BudgetsPage";
import { CashflowPage } from "./pages/reports/CashflowPage";
import { CategoryReportPage } from "./pages/reports/CategoryReportPage";
import { ForecastPage } from "./pages/reports/ForecastPage";
import { WealthPage } from "./pages/reports/WealthPage";
import { TemplatesPage as BookingTemplatesPage } from "./pages/transactions/TemplatesPage";
import { TransactionsPage } from "./pages/transactions/TransactionsPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { RolesPage } from "./pages/admin/RolesPage";
import { SettingsPage } from "./pages/admin/SettingsPage";
import { SystemPage } from "./pages/admin/SystemPage";
import { UserDetailPage } from "./pages/admin/UserDetailPage";
import { UsersPage } from "./pages/admin/UsersPage";
import { SmtpPage } from "./pages/admin/SmtpPage";
import { TemplatesPage } from "./pages/admin/TemplatesPage";

// Software-Info und Handbuch enthalten umfangreiche Texte und werden erst bei Bedarf geladen.
const SoftwareInfoPage = lazy(() => import("./pages/info/SoftwareInfoPage"));
const HandbookPage = lazy(() => import("./pages/info/HandbookPage"));

function Guard({ perm, children }: { perm: string; children: React.ReactElement }) {
  const { can } = useAuth();
  return can(perm) ? children : <Navigate to="/" replace />;
}

export function App() {
  const { me, loading } = useAuth();
  if (loading)
    return (
      <div className="auth-page">
        <Loading />
      </div>
    );
  if (!me) return <LoginPage />;
  if (me.session_stage === "password_change_required") return <PasswordChangePage />;
  if (me.session_stage === "mfa_setup_required") return <MfaSetupPage />;
  if (me.session_stage === "mfa_required") return <MfaVerifyPage />;
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="konto" element={<AccountPage />} />
        <Route path="benachrichtigungen" element={<NotificationsPage />} />
        <Route
          path="konten"
          element={
            <Guard perm="accounts.read">
              <AccountsPage />
            </Guard>
          }
        />
        <Route
          path="konten/neu"
          element={
            <Guard perm="accounts.create">
              <NewAccountPage />
            </Guard>
          }
        />
        <Route
          path="konten/:id"
          element={
            <Guard perm="accounts.read">
              <AccountDetailPage />
            </Guard>
          }
        />
        <Route
          path="umsaetze"
          element={
            <Guard perm="accounts.read">
              <TransactionsPage key="alle" />
            </Guard>
          }
        />
        <Route
          path="import"
          element={
            <Guard perm="accounts.write">
              <ImportPage />
            </Guard>
          }
        />
        <Route
          path="import/:id"
          element={
            <Guard perm="accounts.read">
              <ImportDetailPage />
            </Guard>
          }
        />
        <Route
          path="bankzugaenge"
          element={
            <Guard perm="connections.manage">
              <BankPage />
            </Guard>
          }
        />
        <Route
          path="nicht-zugeordnet"
          element={
            <Guard perm="accounts.write">
              <TransactionsPage key="offen" unassigned />
            </Guard>
          }
        />
        <Route
          path="buchungen/vorlagen"
          element={
            <Guard perm="accounts.write">
              <BookingTemplatesPage />
            </Guard>
          }
        />
        <Route
          path="umbuchungen"
          element={
            <Guard perm="accounts.write">
              <TransfersPage />
            </Guard>
          }
        />
        <Route
          path="regeln"
          element={
            <Guard perm="rules.manage">
              <RulesPage />
            </Guard>
          }
        />
        <Route
          path="kategorien"
          element={
            <Guard perm="accounts.read">
              <CategoriesPage />
            </Guard>
          }
        />
        <Route
          path="auswertungen/einnahmen-ausgaben"
          element={
            <Guard perm="accounts.read">
              <CashflowPage />
            </Guard>
          }
        />
        <Route
          path="auswertungen/kategorien"
          element={
            <Guard perm="accounts.read">
              <CategoryReportPage />
            </Guard>
          }
        />
        <Route
          path="auswertungen/vermoegen"
          element={
            <Guard perm="accounts.read">
              <WealthPage />
            </Guard>
          }
        />
        <Route
          path="auswertungen/budgets"
          element={
            <Guard perm="budgets.manage|accounts.all">
              <BudgetsPage />
            </Guard>
          }
        />
        <Route
          path="auswertungen/vorschau"
          element={
            <Guard perm="accounts.read">
              <ForecastPage />
            </Guard>
          }
        />
        <Route
          path="haushalt/freigaben"
          element={
            <Guard perm="accounts.share">
              <HouseholdPage />
            </Guard>
          }
        />
        <Route
          path="admin/software-info"
          element={
            <Suspense fallback={<Loading />}>
              <SoftwareInfoPage />
            </Suspense>
          }
        />
        <Route
          path="admin/handbuch/:book?"
          element={
            <Suspense fallback={<Loading />}>
              <HandbookPage />
            </Suspense>
          }
        />
        <Route
          path="admin/benutzer"
          element={
            <Guard perm="system.users.read|system.users.manage">
              <UsersPage />
            </Guard>
          }
        />
        <Route
          path="admin/benutzer/:id"
          element={
            <Guard perm="system.users.read|system.users.manage">
              <UserDetailPage />
            </Guard>
          }
        />
        <Route
          path="admin/rollen"
          element={
            <Guard perm="system.roles.read|system.roles.manage">
              <RolesPage />
            </Guard>
          }
        />
        <Route
          path="admin/organisation"
          element={
            <Guard perm="system.org.read|system.org.manage">
              <OrganizationPage />
            </Guard>
          }
        />
        <Route
          path="admin/banking"
          element={
            <Guard perm="system.banking.read|system.banking.manage">
              <BankingPage />
            </Guard>
          }
        />
        <Route
          path="admin/ldap"
          element={
            <Guard perm="system.ldap.read|system.ldap.manage">
              <LdapPage />
            </Guard>
          }
        />
        <Route
          path="admin/einstellungen"
          element={
            <Guard perm="system.settings.read|system.settings.manage">
              <SettingsPage />
            </Guard>
          }
        />
        <Route
          path="admin/protokoll"
          element={
            <Guard perm="audit.read">
              <AuditPage />
            </Guard>
          }
        />
        <Route
          path="admin/system"
          element={
            <Guard perm="system.info.read">
              <SystemPage />
            </Guard>
          }
        />
        <Route
          path="admin/e-mail"
          element={
            <Guard perm="system.smtp.read|system.smtp.manage">
              <SmtpPage />
            </Guard>
          }
        />
        <Route
          path="admin/e-mail/protokoll"
          element={
            <Guard perm="system.smtp.read|system.smtp.manage">
              <MailLogPage />
            </Guard>
          }
        />
        <Route
          path="admin/vorlagen"
          element={
            <Guard perm="config.templates.read|config.templates.manage">
              <TemplatesPage />
            </Guard>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
