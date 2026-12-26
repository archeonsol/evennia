"""
Tests for evennia.utils.multimatch
"""

from django.test import SimpleTestCase, override_settings

from evennia.utils import multimatch


class TestParseMultimatchInput(SimpleTestCase):
    def test_first_prefix(self):
        sel, rem = multimatch.parse_multimatch_input("first sword")
        self.assertEqual(sel, 0)
        self.assertEqual(rem, "sword")

    def test_last_prefix(self):
        sel, rem = multimatch.parse_multimatch_input("last sword")
        self.assertEqual(sel, "last")
        self.assertEqual(rem, "sword")

    def test_other_prefix(self):
        sel, rem = multimatch.parse_multimatch_input("other sword")
        self.assertEqual(sel, "other")
        self.assertEqual(rem, "sword")

    @override_settings(
        SEARCH_MULTIMATCH_REGEX=r"^(?P<number>[0-9]+)-(?P<name>.*)(?P<args>(?:\s.*)?)$"
    )
    def test_numeric_prefix(self):
        sel, rem = multimatch.parse_multimatch_input("2-sword")
        self.assertEqual(sel, 1)
        self.assertEqual(rem, "sword")


class TestResolveMultimatchIndex(SimpleTestCase):
    def test_other_only_two(self):
        self.assertEqual(multimatch.resolve_multimatch_index("other", 2), 1)
        self.assertIsNone(multimatch.resolve_multimatch_index("other", 3))

    def test_last(self):
        self.assertEqual(multimatch.resolve_multimatch_index("last", 5), 4)


class TestMultimatchLabel(SimpleTestCase):
    def test_two_match_other(self):
        self.assertEqual(multimatch.multimatch_label(1, 2), "other")

    def test_three_match_last(self):
        self.assertEqual(multimatch.multimatch_label(2, 3), "last")


class TestParseLocationScope(SimpleTestCase):
    def test_my_scope(self):
        scope, rem = multimatch.parse_location_scope("my sword")
        self.assertEqual(scope, "inventory")
        self.assertEqual(rem, "sword")

    def test_no_false_positive(self):
        scope, rem = multimatch.parse_location_scope("mystery box")
        self.assertIsNone(scope)
        self.assertEqual(rem, "mystery box")


class TestParseSearchQualifiers(SimpleTestCase):
    def test_scope_then_ordinal(self):
        q = multimatch.parse_search_qualifiers("my first sword")
        self.assertEqual(q["scope"], "inventory")
        self.assertEqual(q["selector"], 0)
        self.assertEqual(q["searchdata"], "sword")
        self.assertTrue(q["had_qualifier"])

    def test_the_text_is_also_read_as_a_name(self):
        for text, names in (
            ("sword", []),
            (" Third Eye ", [(None, "Third Eye")]),
            ("worn boots", [(None, "worn boots")]),
            ("my third eye", [(None, "my third eye"), ("inventory", "third eye")]),
        ):
            with self.subTest(text=text):
                self.assertEqual(multimatch.parse_search_qualifiers(text)["names"], names)

    def test_what_is_not_text_passes_through(self):
        thing = object()
        q = multimatch.parse_search_qualifiers(thing)
        self.assertIs(q["searchdata"], thing)
        self.assertEqual(q["names"], [])


class TestNames(SimpleTestCase):
    def test_colour_case_spaces_and_an_article_do_not_count(self):
        self.assertEqual(multimatch.plain_name("The |rThird|n  Eye"), "third eye")
        self.assertEqual(multimatch.plain_name("the"), "the")

    def test_a_full_name_has_every_word(self):
        names = ["Third Eye", "sublingual"]
        self.assertTrue(multimatch.is_full_name("third eye", names))
        self.assertFalse(multimatch.is_full_name("third", names))
        self.assertFalse(multimatch.is_full_name("third eye drops", names))

    def test_the_first_word_has_to_be_a_whole_word_of_the_name(self):
        self.assertTrue(multimatch.has_first_word("worn boots", ["old worn leather boots"]))
        self.assertTrue(multimatch.has_first_word("2-ring binder", ["2-ring binder, red"]))
        self.assertFalse(multimatch.has_first_word("3 magazine", ["30-round magazine"]))
        self.assertFalse(multimatch.has_first_word("my knife", ["mythic knife"]))


class TestTryAutopick(SimpleTestCase):
    class Caller:
        def __init__(self, loc):
            self.location = loc
            self.contents = []

    class Obj:
        def __init__(self, location):
            self.location = location

    def test_single_inventory(self):
        caller = self.Caller(loc=None)
        sword = self.Obj(caller)
        caller.contents = [sword]
        picked = multimatch.try_autopick([sword], caller)
        self.assertEqual(picked, sword)

    def test_one_each_no_pick(self):
        room = self.Caller(loc=None)
        caller = self.Caller(loc=room)
        inv_sword = self.Obj(caller)
        room_sword = self.Obj(room)
        picked = multimatch.try_autopick([inv_sword, room_sword], caller)
        self.assertIsNone(picked)


class TestPickPhrases(SimpleTestCase):
    def test_ordinal_and_typed_name(self):
        self.assertEqual(
            multimatch.pick_phrases("knife", 3), ["first knife", "second knife", "last knife"]
        )

    def test_two_matches_use_other(self):
        self.assertEqual(multimatch.pick_phrases("knife", 2), ["first knife", "other knife"])

    def test_scope_stays_and_a_typed_ordinal_is_replaced(self):
        self.assertEqual(
            multimatch.pick_phrases("my other knife", 2), ["my first knife", "my other knife"]
        )

    def test_each_phrase_parses_back_to_its_row(self):
        for index, phrase in enumerate(multimatch.pick_phrases("worn red knife", 4)):
            quals = multimatch.parse_search_qualifiers(phrase)
            self.assertEqual(quals["scope"], "worn")
            self.assertEqual(quals["searchdata"], "red knife")
            self.assertEqual(multimatch.resolve_multimatch_index(quals["selector"], 4), index)


class TestMatchPhrases(SimpleTestCase):
    class Match:
        """What a command and a stand-in for an object have in common."""

        def __init__(self, key, *aliases):
            self.key = key
            self.aliases = list(aliases)

    def phrases(self, query, *keys):
        return multimatch.match_phrases(query, [self.Match(key) for key in keys], object())

    def test_ordinary_names_read_as_pick_phrases_does(self):
        for query in ("knife", "my knife", "my other knife", "other knife"):
            with self.subTest(query=query):
                self.assertEqual(
                    self.phrases(query, "red knife", "blue knife", "green knife"),
                    multimatch.pick_phrases(query, 3),
                )

    def test_the_full_name_stays_whole(self):
        self.assertEqual(
            self.phrases("third eye", "Third Eye", "Third Eye"),
            ["first third eye", "other third eye"],
        )
        self.assertEqual(
            self.phrases("my third eye", "Third Eye", "Third Eye"),
            ["my first third eye", "my other third eye"],
        )

    def test_a_number_that_picked_nothing_stays_in_the_name(self):
        self.assertEqual(
            self.phrases("third hand", "third hand coat", "third hand boots"),
            ["first third hand", "other third hand"],
        )

    def test_a_row_that_says_the_name_of_another_match_takes_a_digit(self):
        keys = ("glass eye", "Third Eye", "cat's eye", "needle's eye")
        self.assertEqual(
            self.phrases("eye", *keys), ["first eye", "second eye", "3rd eye", "last eye"]
        )
        self.assertEqual(
            self.phrases("mother", "Other Mother", "my mother"), ["first mother", "2nd mother"]
        )

    def test_an_alias_is_a_name_of_another_match(self):
        first = self.Match("cane", "other stick")
        self.assertEqual(
            multimatch.match_phrases("stick", [first, self.Match("stick")], object()),
            ["first stick", "2nd stick"],
        )
