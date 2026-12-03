# Azaban: hidden, sleeping and returning tabs

What the shell and the Portal do for a tab that is not simply open and in front:
one that connects while hidden, one whose computer slept, and one that lost its
own resume token. Holding, takeover and keepalive are in
[`webclient-session-continuity.md`](webclient-session-continuity.md).

Code: `evennia/server/portal/webclient.py` (`_defer_session`, `_start_deferred`,
`_resume`), `evennia/web/webclient/client/src/lib/evennia.svelte.ts`
(`resumeClaim`, `release`, `startLiveness`, `wake`).

## Hidden tabs

A tab that connects while hidden sends `hello` with `hidden: true`. If it resumes
nothing, the Portal starts no session: it answers `deferred: true` and keeps the
socket open and pinged with no session behind it. A background tab, or a phone
that wakes for a moment, would otherwise log its character in for a socket about
to drop, then out again when that drop's hold ran out, over and over, with a wake
and a sleep line in the room each time.

- The session starts when the tab sends `visible` (it was shown) or anything for
  the game. The hello's capabilities are kept and delivered right after the
  connect, as they would have been at once.
- Until then the shell reads as connecting: it runs no connect handlers, sends
  only Portal frames (`ping`, `visible`), and fails RPCs as offline. A tab shown
  before the answer arrives sends `visible` as soon as it does.
- A waiting socket that drops leaves nothing: it is never held, its token is
  retired, and it clears no auto-login stamp, because it never had a session.
- A hidden tab that can resume its held session still does: resuming costs the
  game nothing.
- `WEBCLIENT_DEFER_HIDDEN = False` switches the wait off.

## The browser's last session

The tab's own token lives in `sessionStorage` and goes with the tab. The shell
also keeps the newest token any tab was issued in `localStorage`, with that tab's
name. A tab with no token of its own (the player closed the tab, or reopened the
game from a home-screen icon) presents it with `resume.fallback: true`.

- The Portal grants a fallback only for a held session, never one a live
  connection carries, so tabs cannot take each other's sessions with it.
- When the saved log on screen was written by that same tab, the claim replays
  from the place that log reaches; otherwise the usual rule of
  [`webclient-saved-log.md`](webclient-saved-log.md) applies.

## Sleep and thaw

On top of the keepalive probes, the shell probes, or cuts a reconnect backoff
short, when the browser thaws a page it froze (the Page Lifecycle `resume`
event). A shown page whose liveness tick comes more than 15 seconds late has
slept, and probes at once; a hidden page's timers are slowed on purpose, so it
does not count. A page whose socket closed with no close event reconnects on any
of these.

## Logging

A hidden tab logs when its session starts to wait and, if it is shown, how long
it waited. A waiting socket that drops logs the outcome "dropped before its
session started". A takeover by fallback says the claim came from another tab.
