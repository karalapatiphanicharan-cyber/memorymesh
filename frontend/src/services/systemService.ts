import type { SystemStatus } from "../types/system";
import { http } from "./api";

/** Safe operational status: no credentials or private configuration. */
export function getSystemStatus(): Promise<SystemStatus> {
  return http<SystemStatus>("/api/system/status");
}
