/**
 * Full document load. Used only where a client transition is wrong on purpose: after sign-in,
 * sign-out and company switch the session cookies change, so every server component (layouts
 * included) must render again from scratch and the query cache must start empty.
 */
export function hardNavigate(url: string) {
  window.location.assign(url);
}
