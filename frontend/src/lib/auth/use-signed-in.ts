"use client";

import { useSyncExternalStore } from "react";

import { SIGNED_IN_COOKIE } from "./cookies";

const subscribe = () => () => {};
const read = () => document.cookie.split("; ").some((pair) => pair === `${SIGNED_IN_COOKIE}=1`);

/**
 * Whether this browser holds a session, from the script-readable hint cookie (no secret in it). Display
 * only: the account pages check the real session on the server. False during the server render.
 */
export function useSignedIn(): boolean {
  return useSyncExternalStore(subscribe, read, () => false);
}
