# Redis Bus Recovery

Portal and Server distinguish transport readiness from process liveness. The
transport states are `disconnected`, `synchronizing`, `ready`, and `stopping`.
Launcher PID status continues to describe process liveness.

Portal initiates discovery with a fresh challenge. Server answers with its own
challenge and the process and transport identities of both peers. A snapshot,
application acknowledgment, reciprocal confirmation, and final Server state
complete the exchange. Portal admits input only after that final state is applied.
Discovery alone cannot replace a ready generation. Peer leases and the bound on
a handshake attempt use `BUS_HANDSHAKE_TIMEOUT` (default twelve seconds; the
original lease was four seconds, which misread long-but-healthy synchronous
turns as a dead peer). Offer acceptance, snapshot confirmation, and pending
discovery frames use the separate replay bound `BUS_HANDSHAKE_STALENESS`
(default four seconds, capped at the lease): widening the lease for long turns
does not widen the window in which stale challenges and delayed acks are
honored. Healthy peers exchange heartbeats once per second.

A Portal membership revision covers socket and negotiation changes. Portal checks
it again before applying final Server state. If it changed during synchronization,
a fresh exchange captures the current sockets. Confirmations from an expired
exchange cannot authorize the replacement generation.

## Session authority

Socket identity consists of Portal process identity, numeric session ID, and a
random socket incarnation. A replacement WebSocket may reuse its numeric ID, so
that number alone cannot identify a surviving socket.

Portal owns socket membership and negotiated protocol metadata. Server owns
account authentication, control bindings, command counters, and runtime objects.
Same-process reconciliation retains each matching Server session object. It does
not call login, puppet attachment, menu initialization, or startup restoration.
Changed Portal protocol flags are merged against the previous Portal snapshot;
an unchanged stale flag cannot reverse a Server-side change.

Absent sockets follow normal Server disconnect cleanup. New sockets follow normal
connection handling. Protocol authentication captured before the first Server
mirror preserves HTTP session sharing and SSH authentication. A stale mirrored
`uid` cannot authenticate a new socket. Server disconnect records remain until
Portal confirms socket absence, preventing an uncertain disconnect from reviving
the socket's initial authentication.

Server sends current authentication back only for matching socket incarnations.
This update does not invoke Portal login hooks or disconnect unrelated sockets.
It calls the idempotent `Session.at_auth_sync` hook to mirror authoritative auth
into protocol-owned client state. WebSocket sessions use it to repair the browser
login stamp after a missed login notification, without repeating login hooks.
Ordinary PCONN handling also confirms Server application so those sockets can be
restored during a later process reload.

## One session's failure

An exception while the Server admits, restores, or disconnects one session ends
that session only. This covers game hooks such as `at_post_login`. The exception
is logged with its traceback under `session <sessid>:`, and the handshake goes
on for every other session. Nothing replays the failed socket: the Server keeps
its disconnect record, so Portal closes the socket.

A failed login or restore runs the ordinary disconnect, which releases the puppet
and fires the logout hooks. If the disconnect raises too, the Server removes the
session without the remaining hooks and logs both tracebacks. A browser client
may connect again, and a login that fails again drops that new socket the same way.

An exception outside one session, such as a startup hook, still fails the
synchronization.

## Process startup

Initial setup and session restoration run once per Server process. Failed partial
startup requires a process restart; later discovery cannot rerun completed hooks.
Sockets confirmed by the previous Server are reconstructed using the supported
reload state. Never-admitted sockets use normal connection handling instead.
Startup hooks receive the actual restart mode. Portal consumes that mode once
per newly ready Server process, not on a surviving-process transport reconnect.

## Client state

Portal retains validated Azaban, editor, and narrative capability declarations
before the input readiness gate. Telnet negotiation continues to update local
protocol metadata. Player actions, including editor saves, are not retained for
later input delivery. Browser output resume remains independent of bus recovery.

`ServerSession.at_transport_reconnect()` runs after successful publication of the final
confirmation. The default hook reopens an active web editor. Games can override
it to send current scene or UI state to that session without commands, movement,
login, or puppet hooks. Call the base hook to preserve editor refresh.

The recovery protocol and subsequent delivery changes form one coordinated
engine/game release. Mixed transport versions are unsupported.
