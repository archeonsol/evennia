"""
Multimatch parsing, display labels, location scoping, and auto-pick.

Used by object search, command parsing, and at_search_result.
"""

from __future__ import annotations

import re
from typing import Any, Optional, Union

from django.conf import settings
from django.utils.translation import gettext as _

from evennia.utils.ansi import strip_ansi
from evennia.utils.utils import int2str, variable_from_module

# Ordinal words in order; index == 0-based selector
_ORDINAL_WORDS = (
    "first",
    "second",
    "third",
    "fourth",
    "fifth",
    "sixth",
    "seventh",
    "eighth",
    "ninth",
    "tenth",
    "eleventh",
    "twelfth",
)
_SPECIAL_SELECTORS = frozenset(("last", "other"))
_ARTICLES = frozenset(("a", "an", "the"))

Selector = Union[int, str, None]

_DEFAULT_LOCATION_PREFIXES = {
    "my": "inventory",
    "mine": "inventory",
    "here": "location",
    "room": "location",
    "worn": "worn",
}


def _location_prefixes():
    return getattr(settings, "SEARCH_MULTIMATCH_LOCATION_PREFIXES", _DEFAULT_LOCATION_PREFIXES)


def _multimatch_regex():
    return re.compile(settings.SEARCH_MULTIMATCH_REGEX, re.I + re.U)


def _get_multimatch_input_handler():
    path = getattr(settings, "SEARCH_MULTIMATCH_INPUT", None)
    if path:
        return variable_from_module(*path.rsplit(".", 1))
    return parse_multimatch_input


def parse_location_scope(searchdata: str) -> tuple[Optional[str], str]:
    """
    Parse a location scope prefix (my/here/worn etc).

    Returns:
        (scope, remainder) where scope is inventory, location, worn, or None.
    """
    if not searchdata or not isinstance(searchdata, str):
        return None, searchdata
    text = searchdata.strip()
    prefixes = _location_prefixes()
    for prefix in sorted(prefixes.keys(), key=len, reverse=True):
        m = re.match(rf"^{re.escape(prefix)}\s+(.+)$", text, re.IGNORECASE)
        if m:
            scope = prefixes[prefix]
            return scope, m.group(1).strip()
    return None, text


def parse_multimatch_input(searchdata: str) -> tuple[Selector, str]:
    """
    Parse ordinal / last / other / numeric multimatch prefix.

    Returns:
        (selector, remainder). selector is 0-based int, "last", "other", or None.
    """
    if not searchdata or not isinstance(searchdata, str):
        return None, searchdata
    text = searchdata.strip()

    for idx, word in enumerate(_ORDINAL_WORDS):
        m = re.match(rf"^{re.escape(word)}\s+(.+)$", text, re.IGNORECASE)
        if m:
            return idx, m.group(1).strip()

    for word in _SPECIAL_SELECTORS:
        m = re.match(rf"^{re.escape(word)}\s+(.+)$", text, re.IGNORECASE)
        if m:
            return word, m.group(1).strip()

    regex = _multimatch_regex()
    m = regex.match(text)
    if m:
        groups = m.groupdict()
        if groups.get("number") is not None:
            name = groups.get("name", "") or ""
            args = groups.get("args") or ""
            return int(groups["number"]) - 1, (name + args).strip()

    # optional: "2nd sword", "1st sword", etc. (ordinal suffix + space)
    m = re.match(r"^(\d+)(?:st|nd|rd|th)\s+(.+)$", text, re.IGNORECASE)
    if m:
        return int(m.group(1)) - 1, m.group(2).strip()

    # optional: "2 sword" (digit + space)
    m = re.match(r"^(\d+)\s+(.+)$", text)
    if m:
        return int(m.group(1)) - 1, m.group(2).strip()

    return None, text


def parse_search_qualifiers(searchdata: str) -> dict[str, Any]:
    """
    Parse location scope then multimatch selector.

    A name can start with the same words ("Third Eye", "worn boots"). `names` is the text
    read as such a name: the whole of it, and after a scope also what follows the scope
    ("my third eye" is a name, or a "third eye" that is mine).

    Returns:
        dict with keys scope, selector, searchdata, had_qualifier and names. The last is a
        list of `(scope, name)` in the order to try them, empty without a qualifier.
    """
    scope, remainder = parse_location_scope(searchdata)
    selector, name = parse_multimatch_input(remainder)
    had = scope is not None or selector is not None
    names = []
    if had:
        names.append((None, searchdata.strip()))
        if scope is not None and selector is not None:
            names.append((scope, remainder))
    return {
        "scope": scope,
        "selector": selector,
        "searchdata": name,
        "had_qualifier": had,
        "names": names,
    }


def plain_name(name: str) -> str:
    """A name as names are compared: lower case, no colour, no article in front."""
    words = strip_ansi(str(name)).lower().split()
    if len(words) > 1 and words[0] in _ARTICLES:
        words = words[1:]
    return " ".join(words)


def is_full_name(typed: str, names) -> bool:
    """True when `typed` is the whole of one of `names`."""
    typed = plain_name(typed)
    return any(plain_name(name) == typed for name in names)


def has_first_word(typed: str, names) -> bool:
    """
    True when the first word of `typed` is a whole word of one of `names`.

    A partial match takes the start of a word, so the typed words "3 magazine" match a
    "30-round magazine" and "my knife" a "mythic knife". Neither name has the number or
    the place in it.
    """
    first = re.match(r"\w+", plain_name(typed))
    return first is not None and any(
        re.search(rf"\b{first[0]}\b", plain_name(name)) for name in names
    )


def resolve_multimatch_index(selector: Selector, num_matches: int) -> Optional[int]:
    """
    Map selector to 0-based index, or None if invalid.
    """
    if selector is None or num_matches < 1:
        return None
    if selector == "last":
        return num_matches - 1 if num_matches >= 1 else None
    if selector == "other":
        return 1 if num_matches == 2 else None
    if isinstance(selector, int):
        if 0 <= selector < num_matches:
            return selector
        return None
    return None


def pick_phrases(query: str, num_matches: int) -> list[str]:
    """
    What to type to pick each of `num_matches` matches for `query`, in list order.

    A scope prefix the player typed stays in front and an ordinal they typed is
    replaced, so "my knife" with two matches gives "my first knife" and "my other
    knife". Typing one runs the same search again and picks that row.
    """
    text = (query or "").strip()
    _scope, remainder = parse_location_scope(text)
    prefix = text[: len(text) - len(remainder)]
    _selector, name = parse_multimatch_input(remainder)
    return [
        f"{prefix}{multimatch_label(index, num_matches)} {name}" for index in range(num_matches)
    ]


def match_phrases(query: str, matches, caller) -> list[str]:
    """
    What to type to pick each of `matches`, which `caller` found by `query`, in list order.

    Like `pick_phrases`, for names that can start with a number or a place word themselves:

    - The word stays in the name when the search read it as part of the name. Two Third Eyes
      are the "first third eye" and the "other third eye".
    - A row whose phrase is the full name of another match gets a digit. When one of four
      matches for "eye" is a Third Eye, the third row is "3rd eye", or "third eye" if that
      row is the Third Eye.
    """
    known = [_plain_names(match, caller) for match in matches]
    prefix, name = _split_query(query, matches, known, caller)
    phrases = []
    for index in range(len(matches)):
        label = multimatch_label(index, len(matches))
        phrase = plain_name(f"{label} {name}")
        if any(phrase in names for other, names in enumerate(known) if other != index):
            label = int2str(index + 1, adjective=True)
        phrases.append(f"{prefix}{label} {name}")
    return phrases


def _plain_names(match, caller) -> set[str]:
    """The names `caller` can find `match` by, a stored object or a command, as `plain_name`."""
    if not hasattr(match.aliases, "all"):
        names = [match.key, *(match.aliases or ())]
    elif hasattr(caller, "get_search_names"):
        names = caller.get_search_names(match)
    else:
        names = [match.key, *match.aliases.all()]
    return {plain_name(name) for name in names}


def _split_query(query, matches, known, caller) -> tuple[str, str]:
    """
    Split `query` into the place word in front, if any, and the name the search looked for.

    The matches tell how the search read the words, for it tries the readings in order: a
    full name, then an ordinal or a place, then part of a name. An ordinal leaves one match
    and a place only what is there, so any other list came from part of a name.
    """
    text = (query or "").strip()
    quals = parse_search_qualifiers(text)
    for _scope, name in quals["names"]:
        if all(plain_name(name) in names for names in known):
            return text[: -len(name)], name
    if quals["selector"] not in (None, "other") or not _all_in(quals["scope"], matches, caller):
        for _scope, name in quals["names"]:
            if all(has_first_word(name, names) for names in known):
                return text[: -len(name)], name
    _scope, remainder = parse_location_scope(text)
    return text[: len(text) - len(remainder)], quals["searchdata"]


def _all_in(scope, matches, caller) -> bool:
    """True when every match is where the place word `scope` says, or there was no such word."""
    if scope is None or not hasattr(caller, "contents"):
        return True
    there = narrow_candidates(caller, scope)
    return there is None or all(match in there for match in matches)


def multimatch_label(index: int, num_matches: int) -> str:
    """Display label for a multimatch row (0-based index)."""
    if num_matches == 2 and index == 1:
        return "other"
    if num_matches >= 2 and index == num_matches - 1:
        return "last"
    if index < len(_ORDINAL_WORDS):
        return _ORDINAL_WORDS[index]
    return f"{index + 1}th"


def partition_matches(matches, caller) -> tuple[list, list, list]:
    """
    Split matches into inventory, room, and other buckets.
    """
    inv, room, other = [], [], []
    loc = getattr(caller, "location", None)
    for obj in matches:
        if getattr(obj, "location", None) == caller:
            inv.append(obj)
        elif loc and getattr(obj, "location", None) == loc:
            room.append(obj)
        else:
            other.append(obj)
    return inv, room, other


def try_autopick(matches, caller):
    """
    Return a single match if auto-pick rules apply, else None.
    """
    if not getattr(settings, "SEARCH_MULTIMATCH_AUTOPICK", True):
        return None
    if not matches or len(matches) <= 1:
        return matches[0] if len(matches) == 1 else None
    inv, room, other = partition_matches(list(matches), caller)
    if other:
        return None
    if len(inv) == 1 and len(room) == 0:
        return inv[0]
    if len(room) == 1 and len(inv) == 0:
        return room[0]
    return None


def _default_worn_filter(obj, caller) -> bool:
    if obj.tags.get("worn"):
        return True
    worn = getattr(obj, "db", None) and obj.db.worn
    return bool(worn)


def _get_worn_filter():
    path = getattr(settings, "SEARCH_MULTIMATCH_WORN_FILTER", None)
    if path:
        return variable_from_module(*path.rsplit(".", 1))
    return _default_worn_filter


def narrow_candidates(caller, scope: str) -> Optional[list]:
    """
    Build a candidate list for a location scope.
    """
    if scope == "inventory":
        return list(caller.contents)
    if scope == "location":
        loc = getattr(caller, "location", None)
        if not loc:
            return []
        return list(loc.contents)
    if scope == "worn":
        worn_filter = _get_worn_filter()
        return [obj for obj in caller.contents if worn_filter(obj, caller)]
    return None


def location_hint(obj, caller, *, _include_extra=True) -> str:
    """
    Extra info for multimatch listings (leading space).

    Args:
        obj: The candidate being described.
        caller: The searching object.
        _include_extra: Internal recursion guard. The base
            ``TypedObject.get_extra_info`` uses ``False`` to request only the
            stock location context; ordinary callers should leave this alone.
    """
    if not caller:
        return ""
    if getattr(obj, "location", None) == caller:
        return _(" (carried)")
    loc = getattr(caller, "location", None)
    if loc and getattr(obj, "location", None) == loc:
        return _(" (here)")
    if _include_extra and hasattr(obj, "get_extra_info"):
        return obj.get_extra_info(caller) or ""
    return ""


def format_multimatch_footer(phrases: list[str]) -> str:
    """
    Build a 'Type ...' hint line from the phrases that pick each match.
    """
    if not phrases:
        return ""
    if len(phrases) == 1:
        return _("Type '{example}' to pick.").format(example=phrases[0])
    if len(phrases) == 2:
        return _("Type '{first}' or '{last}' to pick.").format(first=phrases[0], last=phrases[1])
    return _("Type {examples}, or '{last}' to pick.").format(
        examples=", ".join(f"'{phrase}'" for phrase in phrases[:-1]),
        last=phrases[-1],
    )


def apply_multimatch_template(
    template: str,
    *,
    label: str,
    name: str,
    aliases: str = "",
    info: str = "",
    number: Optional[int] = None,
) -> str:
    """
    Format SEARCH_MULTIMATCH_TEMPLATE with label; fall back to number for old templates.
    """
    try:
        return template.format(label=label, name=name, aliases=aliases, info=info)
    except KeyError:
        if number is not None:
            return template.format(number=number, name=name, aliases=aliases, info=info)
        raise


def invalid_other_message(query: str) -> str:
    return _("You can only use 'other {query}' when there are exactly two matches.").format(
        query=query.split(None, 1)[-1] if " " in query else query
    )
