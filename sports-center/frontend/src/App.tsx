import { Outlet, Route, Routes } from "react-router-dom";
import ClockPanel from "./features/devtools/ClockPanel";
import ChangePasswordPage from "./features/auth/ChangePasswordPage";
import LoginPage from "./features/auth/LoginPage";
import { RequireAuth } from "./features/auth/RequireAuth";
import { ROUTE_PERMISSION } from "./features/auth/routeAccess";
import ProfilePage from "./features/identity/ProfilePage";
import RegisterPage from "./features/identity/RegisterPage";
import { useAuth } from "./features/auth/AuthProvider";
import CategoryReviewPage from "./features/identity/CategoryReviewPage";
import { GuestShell, MemberShell, PendingShell } from "./features/member/MemberShell";
import CheckinPage from "./features/checkin/CheckinPage";
import EntryPage from "./features/entry/EntryPage";
import MemberLookupPage from "./features/members/MemberLookupPage";
import NotificationsPage from "./features/notifications/NotificationsPage";
import PaymentPage from "./features/payments/PaymentPage";
import StaffPaymentsPage from "./features/payments/StaffPaymentsPage";
import StaffViolationsPage from "./features/violations/StaffViolationsPage";
import VenueBookingPage from "./features/booking/VenueBookingPage";
import PendingPaymentPanel from "./features/booking/PendingPaymentPanel";
import { can } from "./features/auth/permissions";
import { GuestHome } from "./features/home/GuestHome";
import { HomeOccupancy } from "./features/home/HomeOccupancy";
import PricingPage from "./features/pricing/PricingPage";
import RuleParamsPage from "./features/ruleParams/RuleParamsPage";
import DashboardPage from "./features/dashboard/DashboardPage";
import CoursesPage from "./features/courses/CoursesPage";
import CoachRosterPage from "./features/courses/CoachRosterPage";
import CoachSchedulePage from "./features/courses/CoachSchedulePage";
import MemberCoursesPage from "./features/courses/MemberCoursesPage";
import TicketTypesPage from "./features/ticketTypes/TicketTypesPage";
import CounterSalePage from "./features/tickets/CounterSalePage";
import TicketShopPage from "./features/tickets/TicketShopPage";
import RecordsPage from "./features/records/RecordsPage";
import VenuesPage from "./features/venues/VenuesPage";
import StaffAccountsPage from "./features/staff/StaffAccountsPage";
import { StaffShell } from "./features/staff/StaffShell";

/** 共用版型：員工走 StaffShell、會員走 MemberShell、訪客為 Logo＋登入／註冊頁首（登入、註冊頁自成版面，不經此處）。 */
function AppShell() {
  const { me, loading } = useAuth();
  // 身分確認前只顯示中性頁首（Logo），避免已登入者先看到登入／註冊再跳成會員殼
  if (loading) {
    return (
      <PendingShell>
        <Outlet />
      </PendingShell>
    );
  }
  if (me?.kind === "staff") {
    return (
      <StaffShell>
        <Outlet />
      </StaffShell>
    );
  }
  if (me?.kind === "member") {
    return (
      <MemberShell>
        <Outlet />
      </MemberShell>
    );
  }
  return (
    <GuestShell>
      <Outlet />
    </GuestShell>
  );
}

/** 首頁：訪客看完整宣傳首頁；會員與員工只看標題、（會員）待繳費區與在場人數。 */
function Home() {
  const { me, loading } = useAuth();
  if (loading) return null; // 身分確認前不顯示，避免已登入者先看到訪客首頁
  if (!me) return <GuestHome />;
  return (
    <div className="mx-auto w-full max-w-4xl">
      <h1 className="mb-4 mt-0 text-[clamp(1.25rem,5vw,2rem)] font-bold">運動中心整合管理系統</h1>
      {can(me, "reserve") && <PendingPaymentPanel />}
      <HomeOccupancy />
    </div>
  );
}

export default function App() {
  return (
    <>
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route element={<AppShell />}>
        <Route path="/" element={<Home />} />
        <Route
          path="/m/profile"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/m/profile"]}>
              <ProfilePage />
            </RequireAuth>
          }
        />
        <Route
          path="/m/venues"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/m/venues"]}>
              <VenueBookingPage />
            </RequireAuth>
          }
        />
        <Route
          path="/m/courses"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/m/courses"]}>
              <MemberCoursesPage />
            </RequireAuth>
          }
        />
        <Route
          path="/m/tickets"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/m/tickets"]}>
              <TicketShopPage />
            </RequireAuth>
          }
        />
        <Route
          path="/m/notifications"
          element={
            <RequireAuth>
              <NotificationsPage />
            </RequireAuth>
          }
        />
        <Route
          path="/m/records"
          element={
            <RequireAuth>
              <RecordsPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/dashboard"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/dashboard"]}>
              <DashboardPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/rule-params"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/rule-params"]}>
              <RuleParamsPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/payments"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/payments"]}>
              <StaffPaymentsPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/violations"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/violations"]}>
              <StaffViolationsPage />
            </RequireAuth>
          }
        />
        <Route
          path="/pay"
          element={
            <RequireAuth>
              <PaymentPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/members"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/members"]}>
              <MemberLookupPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/checkin"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/checkin"]}>
              <CheckinPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/entry"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/entry"]}>
              <EntryPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/tickets"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/tickets"]}>
              <CounterSalePage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/category-review"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/category-review"]}>
              <CategoryReviewPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/venues"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/venues"]}>
              <VenuesPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/pricing"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/pricing"]}>
              <PricingPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/ticket-types"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/ticket-types"]}>
              <TicketTypesPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/courses"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/courses"]}>
              <CoursesPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/schedule"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/schedule"]}>
              <CoachSchedulePage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/schedule/:sessionId"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/schedule/:sessionId"]}>
              <CoachRosterPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/staff"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/staff"]}>
              <StaffAccountsPage />
            </RequireAuth>
          }
        />
        <Route
          path="/change-password"
          element={
            <RequireAuth>
              <ChangePasswordPage />
            </RequireAuth>
          }
        />
      </Route>
    </Routes>
    <ClockPanel />
    </>
  );
}
