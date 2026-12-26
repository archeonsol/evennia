# Default actions

Player input is parsed into typed actions and handled by rules. The engine ships
generic defaults in `evennia.actions.default`; games compose the relevant rule
providers into their Character typeclass and add higher-priority game rules as
needed. Native defaults do not instantiate or adapt legacy `Command` classes.

The roleplay family exports `Say`, `Whisper`, `Pose`, `Emote`, and
`DefaultRoleplayRules`. `Whisper.targets` contains every resolved, deduplicated
local receiver, so target providers participate normally in dispatch. Speech
continues to use `at_pre_say`, `resolve_transform`, and `at_say`; pose and emote
use narrative delivery.

The building package exports `SetAttribute` (`Set`), `SetObjAlias` (`Alias`),
`Copy`, `CpAttr`, `Link`, `Unlink`, `SetHome`, `Wipe`, `Examine`, and
`CharacterBuildingRules`. These actions preserve typed searches and per-object
`control`/`edit`/`examine` policy checks. `@examine` reports object, account,
script, and channel state but deliberately has no stored, merged, or available
CmdSet section. `@cmdsets` has no native replacement because CmdSets are being
retired.

`CharacterSystemRules` also handles `Objects` (`@objects`) and `Scripts`
(`@scripts`, `@script`). Scripts are storage-only: listing, lookup, creation,
attachment, and deletion are supported; timer controls are not.

## Item searches

`drop`, `give` and `put` search for their item with `prefer=`, which the body
supplies through `CharacterObjectRules.get_search_preference(action_type)`. The
default returns `None`, so the search is unchanged. A game returns a predicate,
such as "not worn". The search runs as usual, and the predicate only settles a
result that would otherwise ask which one, when the typed words end a name of
every match (`get_search_names`). A name that matches one object better than the
rest still finds that object, so the game's own refusal still reads. See
`prefer` on `DefaultObject.search`.

A search reads a number or a place word in front as which one or where: `second
knife`, `my knife`. A name can start with such a word itself, so the words are
tried in this order:

1. The full name of an object (its key, an alias, or another of
   `get_search_names`). A `Third Eye` beside three things called `eye` is what
   `third eye` finds, and `3rd eye` is the third of the others. The full name wins
   over `prefer` too.
2. After a place word, the rest as a full name in that place: `my third eye`.
3. The number and the place: `third eye` is the third `eye` when nothing is called
   Third Eye.
4. Part of a name, when 3 finds nothing and the search is not exact or global.
   `second hand` finds a `second hand coat`, because "second" is a word of its
   name. `3 magazine` does not find a `30-round magazine`.

Objects that the searcher cannot see, or that fail the search's lock, typeclass or
tags, do not take a name. A search by `attribute_name` skips 1, 2 and 4.

## Login

`await evennia.actions.default.unloggedin.login_session(session, name, password)`
is the shared operation for the `connect` action, legacy connect command, and
login inputfunc. It admits one pending attempt per live session and checks the
session identity again before attaching an account. Synchronous inputfuncs start
it through `evennia.utils.clock.run_coroutine`.

The operation calls `Account.aauthenticate`. The default implementation retains
ban checks, login throttling, logging, and failed-login hooks on the game loop.
Games overriding `Account.authenticate` must also implement `aauthenticate` for
custom authentication policy used by live connections. A sync-only override
raises `ImproperlyConfigured` rather than bypassing that policy. The synchronous
method remains available to synchronous callers.

The shipped Django backend implements `aauthenticate` with password verification
and hash upgrades in the bounded engine worker pool. Workers receive password
strings only. Account loading and hooks remain on the owner, and the stored
password and active status are rechecked after verification. Custom Django
backends must provide an owner-safe async implementation; Django's default
sync-to-async adapter can move typeclass work into a worker. Subclasses of the
shipped backend that override only synchronous authentication are refused until
they also implement the async policy.

## Activities

`evennia.actions.Activity` drives sustained work through generator yields. Each
instance is single-use and reaches exactly one terminal state:

- normal return unregisters it and calls `on_complete()`;
- cancellation unregisters it and calls `on_cancel(reason)`;
- an unexpected exception is logged, sends one player-safe generic error to the
  actor or holder, unregisters it, and calls `on_error(error)`.

Development error text respects `IN_GAME_ERRORS`; production text does not
expose exception details. Error hooks are for cleanup, not expected domain
failures. Activities should catch ordinary refusals themselves and report those
in game-appropriate language. Restarting work requires a new Activity instance.

## Authorization

The new staff actions use account-scoped capabilities and still apply
object-level policies:

| Action family | Account capability |
| --- | --- |
| Building mutations | `engine.world.build` |
| `@examine` | `engine.object.examine` |
| `@objects` | `engine.system.inspect` |
| `@scripts` | `engine.script.control` |

Granting a capability only to a focused body does not authorize these actions,
and a quelled account grant remains suppressed.

## Imports

Roleplay and building names are lazy exports because common game action names
can collide during registration:

```python
from evennia.actions import CharacterBuildingRules, DefaultRoleplayRules
from evennia.actions.default import Examine, Say, Scripts
```

Importing action-core modules alone does not register the roleplay or building
verbs. A game should import the action families it installs and compose
`DefaultRoleplayRules`, `CharacterBuildingRules`, and `CharacterSystemRules`
into its Character provider.

## Rule-provider context

For each action, the context builder considers rule providers in this order:

1. actor states;
2. the actor/account;
3. equipped objects;
4. the room and its nested providers;
5. explicit action targets;
6. room contents.

The context removes identity duplicates at their first occurrence, so an
equipped object that is also a target keeps its equipment precedence. When an
action type is known, providers whose classes have no matching rule are removed
before rule evaluation.

Games define the equipped slot by overriding the public query hook
`DefaultObject.get_equipped_rule_providers()`. The hook returns an iterable in
game-defined precedence order; `None` and an empty iterable both mean that the
body has no equipped providers. The engine does not interpret inventory, worn,
or wielded state and does not scan a body's contents. The default implementation
preserves the legacy `ndb.equipped_for_rules` list.

An override should compute a small equipment view from the game's existing
state. It owns eligibility, ordering, and any game-level deduplication. Hook
invocation and iteration errors propagate as programming errors rather than
silently falling back to a different provider set.
