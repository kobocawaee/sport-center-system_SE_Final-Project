import PendingPaymentPanel from "../booking/PendingPaymentPanel";
import { can, type Me } from "../auth/permissions";
import { BusinessSection, CoursesSection, VenuesSection } from "./HomeSections";
import { HomeOccupancy } from "./HomeOccupancy";

/** 會員首頁：標題、待繳費區、在場人數、場館、課程、營業資訊。不放主視覺、三步驟、註冊橫幅（已註冊）。 */
export function MemberHome({ me }: { me: Me }) {
  return (
    <div className="mx-auto w-full">
      <h1 className="mb-4 mt-0 text-[clamp(1.25rem,5vw,2rem)] font-bold">運動中心整合管理系統</h1>
      {can(me, "reserve") && <PendingPaymentPanel />}
      <HomeOccupancy className="py-4" />
      <VenuesSection />
      <CoursesSection />
      <BusinessSection />
    </div>
  );
}
