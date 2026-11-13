// 型別全由 OpenAPI 產生（schema.d.ts，勿手改）；此檔只負責建立 client
import createClient from "openapi-fetch";
import type { paths } from "./schema";

export const api = createClient<paths>({ baseUrl: "", credentials: "include" });
export type { components, paths } from "./schema";
