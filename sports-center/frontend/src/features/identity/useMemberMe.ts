import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { parseApiError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";

export const MEMBER_ME_KEY = ["members", "me"] as const;

export type LatestApplication = {
  id: number;
  category: string;
  status: string;
  reject_reason: string | null;
  created_at: string;
};

export type MemberMe = {
  id: number;
  member_no: string;
  name: string;
  birth_date: string;
  phone: string;
  email: string;
  category: string;
  latest_application: LatestApplication | null;
};

export async function fetchMemberMe(): Promise<MemberMe> {
  const { data, error, response } = await api.GET("/api/v1/members/me");
  if (error || !data) throw parseApiError(response.status, error);
  return data as MemberMe;
}

/** 會員自己的資料；頁首與個人頁共用同一份快取（G-12）。非會員身分不發請求。 */
export function useMemberMe() {
  const { me } = useAuth();
  return useQuery({
    queryKey: MEMBER_ME_KEY,
    queryFn: fetchMemberMe,
    enabled: me?.kind === "member",
    retry: false,
  });
}
