import { useQuery } from "@tanstack/react-query";
import { useAuth } from "../auth/AuthProvider";
import { fetchMemberSuspension, fetchMySummary, memberSuspensionKey, MY_SUMMARY_KEY } from "./violationsApi";

/** 會員本人的點數與停權；個人頁用。非會員身分不發請求。 */
export function useMyViolationSummary() {
  const { me } = useAuth();
  return useQuery({
    queryKey: MY_SUMMARY_KEY,
    queryFn: fetchMySummary,
    enabled: me?.kind === "member",
    retry: false,
    refetchOnMount: "always",
  });
}

/** 員工查某會員的點數與停權；會員卡片與 /s/violations 共用同一個快取鍵。`memberId` 為 null 時不發請求。 */
export function useMemberSuspension(memberId: number | null) {
  return useQuery({
    queryKey: memberSuspensionKey(memberId ?? 0),
    queryFn: () => fetchMemberSuspension(memberId as number),
    enabled: memberId !== null,
    retry: false,
    refetchOnMount: "always",
  });
}
