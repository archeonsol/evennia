from django.db import connection
from django.test.utils import CaptureQueriesContext
from mock import MagicMock, patch

from evennia.actions import perception
from evennia.authorization.policy import Always, Never, PredicateRequirement, RequiresCapability
from evennia.objects.models import UNTRACKED, ObjectDB
from evennia.objects.objects import DefaultCharacter, DefaultExit, DefaultObject, DefaultRoom
from evennia.objects.search_result import Ambiguous, Found, NotFound
from evennia.typeclasses.attributes import AttributeProperty
from evennia.typeclasses.tags import (
    AliasProperty,
    PermissionProperty,
    TagCategoryProperty,
    TagProperty,
)
from evennia.utils import create, search
from evennia.utils.ansi import strip_ansi
from evennia.utils.multimatch import pick_phrases
from evennia.utils.test_resources import BaseEvenniaTest, EvenniaTestCase
from evennia.utils.utils import at_search_result


class DefaultObjectTest(BaseEvenniaTest):
    ip = "212.216.139.14"

    def test_object_create(self):
        description = "A home for a grouch."
        home = self.room1.dbref

        obj, errors = DefaultObject.create(
            "trashcan", self.account, description=description, ip=self.ip, home=home
        )
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        self.assertEqual(description, obj.db.desc)
        self.assertEqual(obj.db.creator_ip, self.ip)
        self.assertEqual(obj.db_home, self.room1)

    def test_object_default_description(self):
        obj, errors = DefaultObject.create("void")
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        self.assertIsNone(obj.db.desc)
        self.assertEqual(obj.default_description, "")
        self.assertEqual(obj.get_display_desc(obj), "")

    def test_object_is_portable_by_default(self):
        obj, errors = DefaultObject.create("console", location=self.room1)
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        self.assertEqual(obj.placement, "portable")
        self.assertFalse(obj.is_fixture)

    def test_equipped_rule_providers_default_to_legacy_ndb(self):
        first = DefaultObject.create("first", location=self.char1)[0]
        second = DefaultObject.create("second", location=self.char1)[0]
        self.char1.ndb.equipped_for_rules = [first, second]

        self.assertEqual(self.char1.get_equipped_rule_providers(), [first, second])

    def test_equipped_rule_providers_default_to_empty(self):
        self.assertEqual(self.char1.get_equipped_rule_providers(), [])

    def test_fixture_placement_blocks_pickup_and_ordinary_movement(self):
        obj, errors = DefaultObject.create("console", location=self.room1)
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        obj.db.placement = "fixture"

        with patch.object(self.char1, "msg") as message:
            self.assertFalse(obj.at_pre_get(self.char1))
        self.assertIn("fixture", message.call_args.args[0].lower())
        self.assertFalse(obj.move_to(self.char1, quiet=True, move_type="get"))
        self.assertIs(obj.location, self.room1)

    def test_fixture_placement_allows_explicit_teleport(self):
        obj, errors = DefaultObject.create("console", location=self.room1)
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        obj.db.placement = "fixture"

        self.assertTrue(obj.move_to(self.room2, quiet=True, move_type="teleport"))
        self.assertIs(obj.location, self.room2)

    def test_anchored_placement_is_fixed_without_being_a_fixture(self):
        obj, errors = DefaultObject.create("bulkhead", location=self.room1)
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        obj.db.placement = "anchored"

        self.assertEqual(obj.placement, "anchored")
        self.assertTrue(obj.is_fixed)
        self.assertFalse(obj.is_fixture)
        self.assertFalse(obj.at_pre_get(self.char1))
        self.assertFalse(obj.move_to(self.room2, quiet=True, move_type="move"))
        self.assertIs(obj.location, self.room1)

    def test_character_create(self):
        description = "A furry green monster, reeking of garbage."
        home = self.room1.dbref

        obj, errors = DefaultCharacter.create(
            "oscar", self.account, description=description, ip=self.ip, home=home
        )
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        self.assertEqual(description, obj.db.desc)
        self.assertEqual(obj.db.creator_ip, self.ip)
        self.assertEqual(obj.db_home, self.room1)

    def test_character_create_noaccount(self):
        obj, errors = DefaultCharacter.create("oscar", None, home=self.room1.dbref)
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        self.assertEqual(obj.db_home, self.room1)

    def test_character_create_weirdname(self):
        obj, errors = DefaultCharacter.create(
            "SigurðurÞórarinsson", self.account, home=self.room1.dbref
        )
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        self.assertEqual(obj.name, "SigurXurXorarinsson")

    def test_character_default_description(self):
        obj, errors = DefaultCharacter.create("dementor")
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        self.assertIsNone(obj.db.desc)
        self.assertEqual(obj.default_description, obj.get_display_desc(obj))

    def test_room_create(self):
        description = "A dimly-lit alley behind the local Chinese restaurant."
        obj, errors = DefaultRoom.create("alley", self.account, description=description, ip=self.ip)
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        self.assertEqual(description, obj.db.desc)
        self.assertEqual(obj.db.creator_ip, self.ip)

    def test_room_default_description(self):
        obj, errors = DefaultRoom.create("black hole")
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        self.assertIsNone(obj.db.desc)
        self.assertEqual(obj.default_description, obj.get_display_desc(obj))

    def test_exit_create(self):
        description = (
            "The steaming depths of the dumpster, ripe with refuse in various states of"
            " decomposition."
        )
        obj, errors = DefaultExit.create(
            "in", self.room1, self.room2, account=self.account, description=description, ip=self.ip
        )
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        self.assertEqual(description, obj.db.desc)
        self.assertEqual(obj.db.creator_ip, self.ip)

    def test_exit_default_description(self):
        obj, errors = DefaultExit.create("the nothing")
        self.assertTrue(obj, errors)
        self.assertFalse(errors, errors)
        self.assertIsNone(obj.db.desc)
        self.assertEqual(obj.default_description, "")
        self.assertEqual(obj.get_display_desc(obj), "")

    def test_exit_get_return_exit(self):
        ex1, _ = DefaultExit.create("north", self.room1, self.room2, account=self.account)
        single_return_exit = ex1.get_return_exit()
        all_return_exit = ex1.get_return_exit(return_all=True)
        self.assertEqual(single_return_exit, None)
        self.assertEqual(len(all_return_exit), 0)

        ex2, _ = DefaultExit.create("south", self.room2, self.room1, account=self.account)
        single_return_exit = ex1.get_return_exit()
        all_return_exit = ex1.get_return_exit(return_all=True)
        self.assertEqual(single_return_exit, ex2)
        self.assertEqual(len(all_return_exit), 1)

        ex3, _ = DefaultExit.create("also_south", self.room2, self.room1, account=self.account)
        all_return_exit = ex1.get_return_exit(return_all=True)
        self.assertEqual(len(all_return_exit), 2)

    def test_exit_order(self):
        DefaultExit.create("south", self.room1, self.room2, account=self.account)
        DefaultExit.create("portal", self.room1, self.room2, account=self.account)
        DefaultExit.create("north", self.room1, self.room2, account=self.account)
        DefaultExit.create("aperture", self.room1, self.room2, account=self.account)

        # in creation order; stock get_content_group_label("exits") returns ""
        # so no "Exits:" prefix ships engine-side
        exits = strip_ansi(self.room1.get_display_exits(self.char1))
        self.assertEqual(exits, "out, south, portal, north, and aperture")

        # in specified order with unspecified exits alpbabetically on the end
        exit_order = ("north", "south", "out")
        exits = strip_ansi(self.room1.get_display_exits(self.char1, exit_order=exit_order))
        self.assertEqual(exits, "north, south, out, aperture, and portal")

    def test_urls(self):
        "Make sure objects are returning URLs"
        self.assertTrue(self.char1.get_absolute_url())
        self.assertTrue("admin" in self.char1.web_get_admin_url())

        self.assertTrue(self.room1.get_absolute_url())
        self.assertTrue("admin" in self.room1.web_get_admin_url())

    def test_search_stacked(self):
        "Test searching stacks"
        coin1 = DefaultObject.create("coin", location=self.room1)[0]
        coin2 = DefaultObject.create("coin", location=self.room1)[0]
        colon = DefaultObject.create("colon", location=self.room1)[0]

        # stack
        self.assertEqual(self.char1.search("coin", stacked=2), [coin1, coin2])
        self.assertEqual(self.char1.search("coin", stacked=5), [coin1, coin2])
        # partial match to 'colon' - multimatch error since stack is not homogenous
        self.assertEqual(self.char1.search("co", stacked=2), None)

    def test_search_ordinal_last(self):
        """first/last/other multimatch input resolves to one object via search_for."""
        a = DefaultObject.create("gem", location=self.room1)[0]
        b = DefaultObject.create("gem", location=self.room1)[0]
        c = DefaultObject.create("gem", location=self.room1)[0]
        self.assertEqual(self.char1.search_for("first gem"), Found(obj=a))
        self.assertEqual(self.char1.search_for("last gem"), Found(obj=c))
        d = DefaultObject.create("orb", location=self.room1)[0]
        e = DefaultObject.create("orb", location=self.room1)[0]
        self.assertEqual(self.char1.search_for("other orb"), Found(obj=e))
        # "other gem" is invalid against 3 gems → Ambiguous with invalid_other
        result = self.char1.search_for("other gem")
        self.assertIsInstance(result, Ambiguous)
        self.assertTrue(result.invalid_other)
        # sugar .search() emits prompt and returns None
        self.assertIsNone(self.char1.search("other gem"))

    def test_search_location_scope(self):
        """my/here narrow candidates before matching."""
        room_gem = DefaultObject.create("gem", location=self.room1)[0]
        inv_gem = DefaultObject.create("gem", location=self.char1)[0]
        self.assertEqual(self.char1.search_for("here gem"), Found(obj=room_gem))
        self.assertEqual(self.char1.search_for("my gem"), Found(obj=inv_gem))

    def test_search_autopick(self):
        """Auto-pick collapses single-bucket results."""
        only_room = DefaultObject.create("pebble", location=self.room1)[0]
        # single match: Found
        self.assertEqual(self.char1.search_for("pebble"), Found(obj=only_room))
        # sugar returns the object directly
        self.assertEqual(self.char1.search("pebble"), only_room)

        DefaultObject.create("pebble", location=self.room1)
        # multi-match without qualifier → Ambiguous (autopick can't help across same bucket)
        result = self.char1.search_for("pebble")
        self.assertIsInstance(result, Ambiguous)
        self.assertEqual(len(result.candidates), 2)

        inv_pebble = DefaultObject.create("pebble", location=self.char1)[0]
        DefaultObject.create("pebble", location=self.char1)
        # "my pebble" narrows to inventory (2 pebbles) → Ambiguous
        result = self.char1.search_for("my pebble")
        self.assertIsInstance(result, Ambiguous)
        self.assertEqual(len(result.candidates), 2)

    def test_search_plural_form(self):
        """Plural-form searches return all matches as Ambiguous candidates."""
        coin1 = DefaultObject.create("coin", location=self.room1)[0]
        coin2 = DefaultObject.create("coin", location=self.room1)[0]
        coin3 = DefaultObject.create("coin", location=self.room1)[0]
        # build the numbered aliases
        coin1.get_numbered_name(2, self.char1)
        coin2.get_numbered_name(3, self.char1)
        coin3.get_numbered_name(4, self.char1)

        result = self.char1.search_for("coin")
        self.assertIsInstance(result, Ambiguous)
        self.assertEqual(result.candidates, [coin1, coin2, coin3])
        result = self.char1.search_for("coins")
        self.assertIsInstance(result, Ambiguous)
        self.assertEqual(result.candidates, [coin1, coin2, coin3])

    def test_default_object_authorization_policies(self):
        policies = DefaultObject.authorization_policies
        self.assertEqual(policies["control"], RequiresCapability("engine.object.control"))
        self.assertEqual(policies["delete"], RequiresCapability("engine.object.delete"))
        self.assertEqual(policies["edit"], RequiresCapability("engine.object.edit"))

    def test_search_by_tag_kwarg(self):
        "Test the by_tag method"

        self.obj1.tags.add("plugh", category="adventure")

        self.assertEqual(self.char1.search_for("Obj"), Found(obj=self.obj1))
        # should not find a match
        self.assertIsInstance(self.char1.search_for("Dummy"), NotFound)
        # should still not find a match
        self.assertIsInstance(
            self.char1.search_for("Dummy", tags=[("plugh", "adventure")]), NotFound
        )

        self.assertEqual(list(search.search_object("Dummy", tags=[("plugh", "adventure")])), [])
        self.assertEqual(
            list(search.search_object("Obj", tags=[("plugh", "adventure")])), [self.obj1]
        )
        self.assertEqual(list(search.search_object("Obj", tags=[("dummy", "adventure")])), [])

    def test_default_room_authorization_policies(self):
        policies = DefaultRoom.authorization_policies
        self.assertEqual(policies["get"], Never())
        self.assertEqual(policies["teleport"], Never())
        self.assertEqual(policies["teleport_here"], Always())

    def test_default_exit_authorization_policies(self):
        policies = DefaultExit.authorization_policies
        self.assertEqual(policies["traverse"], Always())
        self.assertEqual(policies["get"], Never())
        self.assertEqual(policies["teleport_here"], Never())

    def test_default_character_authorization_policies(self):
        policies = DefaultCharacter.authorization_policies
        self.assertEqual(policies["puppet"], PredicateRequirement("principal.controls_resource"))
        self.assertEqual(policies["delete"], RequiresCapability("engine.object.delete"))
        self.assertEqual(policies["edit"], RequiresCapability("engine.object.edit"))
        self.assertEqual(policies["get"], Never())

    def test_get_name_without_article(self):
        self.assertEqual(self.obj1.get_numbered_name(1, self.char1, return_string=True), "an Obj")
        self.assertEqual(
            self.obj1.get_numbered_name(1, self.char1, return_string=True, no_article=True), "Obj"
        )


class TestDbrefSearchKey(BaseEvenniaTest):
    """A searcher matches a ``#dbref`` outside its reach only with ``engine.world.search``."""

    def _search_holding(self, capability):
        far = create.create_object(DefaultObject, key="far thing", location=self.room2)
        with patch(
            "evennia.authorization.service.has_capability",
            side_effect=lambda principal, key, **kwargs: key == capability,
        ):
            return self.char1.search_for(f"#{far.id}"), far

    def test_the_search_key_matches_a_far_dbref(self):
        found, far = self._search_holding("engine.world.search")
        self.assertEqual(found, Found(obj=far))

    def test_the_build_key_alone_does_not(self):
        found, _ = self._search_holding("engine.world.build")
        self.assertIsInstance(found, NotFound)


class TestDbrefSearchUsesTheCache(BaseEvenniaTest):
    """``search_object("#id")`` answers from the idmapper before it asks the database."""

    def test_a_cached_object_is_found_without_a_query(self):
        with self.assertNumQueries(0):
            matches = ObjectDB.objects.search_object(f"#{self.obj1.id}")
            self.assertTrue(matches)
            self.assertIs(matches[0], self.obj1)
            self.assertEqual(list(matches), [self.obj1])
            self.assertEqual(matches.count(), 1)

    def test_an_object_that_left_the_cache_is_still_found_in_the_database(self):
        pk = self.obj1.id
        ObjectDB.flush_cached_instance(self.obj1, force=True)

        with CaptureQueriesContext(connection) as queries:
            matches = ObjectDB.objects.search_object(f"#{pk}")
            found = [obj.id for obj in matches]

        self.assertEqual(found, [pk])
        self.assertGreaterEqual(len(queries), 1)

    def test_a_missing_dbref_finds_nothing(self):
        self.assertEqual(list(ObjectDB.objects.search_object("#99999999")), [])

    def test_a_missing_dbref_costs_one_query_and_runs_no_name_search(self):
        with patch.object(ObjectDB.objects, "get_objs_with_key_or_alias") as by_name:
            with self.assertNumQueries(1):
                self.assertEqual(list(ObjectDB.objects.search_object("#99999999")), [])

        by_name.assert_not_called()

    def test_a_dbref_outside_the_candidates_runs_no_name_search(self):
        with patch.object(ObjectDB.objects, "get_objs_with_key_or_alias") as by_name:
            found = ObjectDB.objects.search_object(f"#{self.obj1.id}", candidates=[self.obj2])

        self.assertEqual(list(found), [])
        by_name.assert_not_called()

    def test_an_object_keyed_like_a_dbref_is_only_found_with_dbref_lookup_off(self):
        odd = create.create_object(DefaultObject, key="#99999998")

        self.assertEqual(list(ObjectDB.objects.search_object("#99999998")), [])
        self.assertEqual(
            [obj.id for obj in ObjectDB.objects.search_object("#99999998", use_dbref=False)],
            [odd.id],
        )

    def test_candidates_still_restrict_a_cached_match(self):
        dbref = f"#{self.obj1.id}"

        self.assertEqual(list(ObjectDB.objects.search_object(dbref, candidates=[self.obj2])), [])
        self.assertEqual(
            list(ObjectDB.objects.search_object(dbref, candidates=[self.obj1])), [self.obj1]
        )

    def test_the_result_is_still_a_queryset_that_chains(self):
        matches = ObjectDB.objects.search_object(f"#{self.obj1.id}")

        self.assertEqual(list(matches.filter(db_key=self.obj1.key)), [self.obj1])
        self.assertEqual(list(matches.filter(db_key="no such key")), [])

    def test_a_non_dbref_search_is_unchanged(self):
        self.assertEqual(list(ObjectDB.objects.search_object(self.obj1.key)), [self.obj1])

    def test_a_search_that_turns_off_dbref_lookup_treats_the_text_as_a_name(self):
        with patch.object(ObjectDB, "get_cached_instance") as cached:
            ObjectDB.objects.search_object(f"#{self.obj1.id}", use_dbref=False)

        cached.assert_not_called()


class TestObjectManager(BaseEvenniaTest):
    "Test object manager methods"

    def test_create_object_with_none_key(self):
        """Test that create_object() handles key=None and key="" correctly."""
        # Test with key=None - should convert to "" and then to #dbref
        obj_none = ObjectDB.objects.create_object(key=None, location=self.room1)
        self.assertIsNotNone(obj_none)
        self.assertEqual(obj_none.key, f"#{obj_none.id}")
        obj_none.delete()

        # Test with key="" - should convert to #dbref
        obj_empty = ObjectDB.objects.create_object(key="", location=self.room1)
        self.assertIsNotNone(obj_empty)
        self.assertEqual(obj_empty.key, f"#{obj_empty.id}")
        obj_empty.delete()

    def test_get_object_with_account(self):
        query = ObjectDB.objects.get_object_with_account("TestAccount").first()
        self.assertEqual(query, self.char1)
        query = ObjectDB.objects.get_object_with_account(self.account.dbref)
        self.assertEqual(query, self.char1)
        query = ObjectDB.objects.get_object_with_account("#123456")
        self.assertFalse(query)
        query = ObjectDB.objects.get_object_with_account("TestAccou").first()
        self.assertFalse(query)

        query = ObjectDB.objects.get_object_with_account("TestAccou", exact=False)
        self.assertEqual(tuple(query), (self.char1, self.char2))

        query = ObjectDB.objects.get_object_with_account(
            "TestAccou", candidates=[self.char1, self.obj1], exact=False
        )
        self.assertEqual(list(query), [self.char1])

    def test_search_object_can_leave_an_ordinal_in_the_name(self):
        coat, boots = [
            ObjectDB.objects.create_object(key=key, location=self.room1)
            for key in ("second hand coat", "second hand boots")
        ]
        search_hand = ObjectDB.objects.search_object
        self.assertEqual(list(search_hand("second hand", exact=False)), [boots])
        self.assertEqual(
            list(search_hand("second hand", exact=False, read_ordinals=False)), [coat, boots]
        )

    def test_get_objs_with_key_and_typeclass(self):
        query = ObjectDB.objects.get_objs_with_key_and_typeclass(
            "Char", "evennia.objects.character.DefaultCharacter"
        )
        self.assertEqual(list(query), [self.char1])
        query = ObjectDB.objects.get_objs_with_key_and_typeclass(
            "Char", "evennia.objects.object.DefaultObject"
        )
        self.assertFalse(query)
        query = ObjectDB.objects.get_objs_with_key_and_typeclass(
            "NotFound", "evennia.objects.character.DefaultCharacter"
        )
        self.assertFalse(query)
        query = ObjectDB.objects.get_objs_with_key_and_typeclass(
            "Char",
            "evennia.objects.character.DefaultCharacter",
            candidates=[self.char1, self.char2],
        )
        self.assertEqual(list(query), [self.char1])

    def test_get_objs_with_key_or_alias(self):
        query = ObjectDB.objects.get_objs_with_key_or_alias("Char")
        self.assertEqual(list(query), [self.char1])
        query = ObjectDB.objects.get_objs_with_key_or_alias(
            "Char", typeclasses="evennia.objects.object.DefaultObject"
        )
        self.assertEqual(list(query), [])
        query = ObjectDB.objects.get_objs_with_key_or_alias(
            "Char", candidates=[self.char1, self.char2]
        )
        self.assertEqual(list(query), [self.char1])

        self.char1.aliases.add("test alias")
        query = ObjectDB.objects.get_objs_with_key_or_alias("test alias")
        self.assertEqual(list(query), [self.char1])

        query = ObjectDB.objects.get_objs_with_key_or_alias("")
        self.assertFalse(query)
        query = ObjectDB.objects.get_objs_with_key_or_alias("", exact=False)
        self.assertEqual(list(query), list(ObjectDB.objects.all().order_by("id")))

        query = ObjectDB.objects.get_objs_with_key_or_alias(
            "", exact=False, typeclasses="evennia.objects.character.DefaultCharacter"
        )
        self.assertEqual(list(query), [self.char1, self.char2])

    def test_key_alias_search_partial_match(self):
        """
        verify that get_objs_with_key_or_alias will partial match the first part of
        any words in the name, when given in the correct order
        """
        self.obj1.key = "big sword"
        self.obj2.key = "shiny sword"

        # beginning of "sword", should match both
        query = ObjectDB.objects.get_objs_with_key_or_alias("sw", exact=False)
        self.assertEqual(list(query), [self.obj1, self.obj2])

        # middle of "sword", should NOT match
        query = ObjectDB.objects.get_objs_with_key_or_alias("wor", exact=False)
        self.assertEqual(list(query), [])

        # beginning of "big" then "sword", should match obj1
        query = ObjectDB.objects.get_objs_with_key_or_alias("b sw", exact=False)
        self.assertEqual(list(query), [self.obj1])

        # beginning of "sword" then "big", should NOT match
        query = ObjectDB.objects.get_objs_with_key_or_alias("sw b", exact=False)
        self.assertEqual(list(query), [])

    def test_search_object(self):
        self.char1.tags.add("test tag")
        self.obj1.tags.add("test tag")

        query = ObjectDB.objects.search_object("", exact=False, tags=[("test tag", None)])
        self.assertEqual(list(query), [self.obj1, self.char1])

        query = ObjectDB.objects.search_object("Char", tags=[("invalid tag", None)])
        self.assertFalse(query)

        query = ObjectDB.objects.search_object(
            "",
            exact=False,
            tags=[("test tag", None)],
            typeclass="evennia.objects.character.DefaultCharacter",
        )
        self.assertEqual(list(query), [self.char1])

    def test_get_objs_with_attr_value_force_gated(self):
        self.obj1.db.testattr = "testval1"
        # Game-logic call (no force) raises; maintenance call (force=True) runs.
        with self.assertRaises(RuntimeError):
            ObjectDB.objects.get_objs_with_attr_value("testattr", "testval1")
        query = ObjectDB.objects.get_objs_with_attr_value("testattr", "testval1", force=True)
        self.assertEqual(list(query), [self.obj1])

    def test_search_object_attribute_name_penalized(self):
        # search_object(attribute_name=...) falls through to the gated attribute
        # scan once no db_<field> matches, so the public search path raises.
        self.obj1.db.testattr = "testval1"
        with self.assertRaises(RuntimeError):
            ObjectDB.objects.search_object("testval1", attribute_name="testattr")

    def test_copy_object(self):
        "Test that all attributes and tags properly copy across objects"

        # Add some tags
        self.obj1.tags.add("plugh", category="adventure")
        self.obj1.tags.add("xyzzy")

        # Add some attributes
        self.obj1.attributes.add("phrase", "plugh", category="adventure")
        self.obj1.attributes.add("phrase", "xyzzy")

        # Create object copy
        obj2 = self.obj1.copy()

        # Make sure each of the tags were replicated
        self.assertTrue("plugh" in obj2.tags.all())
        self.assertTrue("plugh" in obj2.tags.get(category="adventure"))
        self.assertTrue("xyzzy" in obj2.tags.all())

        # Make sure each of the attributes were replicated
        self.assertEqual(obj2.attributes.get(key="phrase"), "xyzzy")
        self.assertEqual(self.obj1.attributes.get(key="phrase", category="adventure"), "plugh")
        self.assertEqual(obj2.attributes.get(key="phrase", category="adventure"), "plugh")

    def test_copy_object_clone_key(self):
        # reset key to avoid overlap with other tests
        self.obj1.key = "CopyMe"
        copied = self.obj1.copy()
        self.assertEqual(copied.key, "CopyMe001")
        copied2 = self.obj1.copy()
        self.assertEqual(copied2.key, "CopyMe002")
        # verify that it increments based on max existing identifier
        # both for skipped numbers...
        copied.key = "CopyMe003"
        copied3 = self.obj1.copy()
        self.assertEqual(copied3.key, "CopyMe004")
        copied3.delete()
        # ...and for duplicate numbers
        copied.key = "CopyMe001"
        copied2.key = "CopyMe001"
        copied3 = self.obj1.copy()
        self.assertEqual(copied3.key, "CopyMe002")
        # and that sharing a partial prefix doesn't count
        copied3.delete()
        copied.key = "CopyMeMe002"
        copied2.key = "CopyMe001"
        copied3 = self.obj1.copy()
        self.assertEqual(copied3.key, "CopyMe002")
        # and that nothing breaks if something in the room doesn't share the prefix
        copied3.key = "NotACopy"
        copied4 = self.obj1.copy()
        self.assertEqual(copied4.key, "CopyMe002")

    def test_copy_object_no_location(self):
        self.obj1.location = None
        # we just want to make sure this doesn't error
        self.assertIsNotNone(self.obj1.copy())


class TestContentHandler(BaseEvenniaTest):
    "Test the ContentHandler (obj.contents)"

    def test_object_create_remove(self):
        """Create/destroy object"""
        self.assertTrue(self.obj1 in self.room1.contents)
        self.assertTrue(self.obj2 in self.room1.contents)

        obj3 = create.create_object(key="obj3", location=self.room1)
        self.assertTrue(obj3 in self.room1.contents)

        obj3.delete()
        self.assertFalse(obj3 in self.room1.contents)

    def test_object_move(self):
        """Move object from room to room in various ways"""
        self.assertTrue(self.obj1 in self.room1.contents)
        # use move_to hook
        self.obj1.move_to(self.room2)
        self.assertFalse(self.obj1 in self.room1.contents)
        self.assertTrue(self.obj1 in self.room2.contents)

        # move back via direct setting of .location
        self.obj1.location = self.room1
        self.assertTrue(self.obj1 in self.room1.contents)
        self.assertFalse(self.obj1 in self.room2.contents)

    def test_content_type(self):
        self.assertEqual(
            set(self.room1.contents_get()),
            set([self.char1, self.char2, self.obj1, self.obj2, self.exit]),
        )
        self.assertEqual(
            set(self.room1.contents_get(content_type="object")), set([self.obj1, self.obj2])
        )
        self.assertEqual(
            set(self.room1.contents_get(content_type="character")), set([self.char1, self.char2])
        )
        self.assertEqual(set(self.room1.contents_get(content_type="exit")), set([self.exit]))

    def test_contents_order(self):
        """Move object from room to room in various ways"""
        self.assertEqual(
            self.room1.contents, [self.exit, self.obj1, self.obj2, self.char1, self.char2]
        )
        self.assertEqual(self.room2.contents, [])

        # use move_to hook to move obj1
        self.obj1.move_to(self.room2)
        self.assertEqual(self.room1.contents, [self.exit, self.obj2, self.char1, self.char2])
        self.assertEqual(self.room2.contents, [self.obj1])

        # move obj2
        self.obj2.move_to(self.room2)
        self.assertEqual(self.room1.contents, [self.exit, self.char1, self.char2])
        self.assertEqual(self.room2.contents, [self.obj1, self.obj2])

        # move back and forth - it should
        self.obj1.move_to(self.room1)
        self.assertEqual(self.room1.contents, [self.exit, self.char1, self.char2, self.obj1])
        self.obj1.move_to(self.room2)
        self.assertEqual(self.room2.contents, [self.obj2, self.obj1])

        # use move_to hook
        self.obj2.move_to(self.room1)
        self.obj2.move_to(self.room2)
        self.assertEqual(self.room2.contents, [self.obj1, self.obj2])

    def _reload(self, room):
        """Evict ``room`` from the idmapper and load a fresh instance of its row."""
        room.flush_from_cache(force=True)
        fresh = ObjectDB.objects.get(pk=room.pk)
        self.assertIsNot(fresh, room)
        return fresh

    def test_move_out_through_an_evicted_location_leaves_no_ghost(self):
        fresh = self._reload(self.room1)
        self.assertIn(self.obj1, fresh.contents)

        self.obj1.location = self.room2  # obj1 still holds the evicted room1

        self.assertNotIn(self.obj1, fresh.contents)

    def test_move_in_through_an_evicted_location_reaches_the_current_one(self):
        self.obj1.location = self.room2
        stale = self.room1
        fresh = self._reload(stale)
        self.assertNotIn(self.obj1, fresh.contents)

        self.obj1.location = stale

        self.assertIn(self.obj1, fresh.contents)

    def test_rebuild_after_eviction_drops_and_names_a_stale_entry(self):
        self.assertIn(self.obj1, self.room1.contents)
        ObjectDB.objects.filter(pk=self.obj1.pk).update(db_location=self.room2)
        ghost = self.obj1.pk
        self.obj1.flush_from_cache(force=True)

        with patch("evennia.objects.models.logger") as logger:
            contents = self.room1.contents

        self.assertNotIn(ghost, [obj.pk for obj in contents])
        logger.log_warn.assert_called_once()
        self.assertIn(str(ghost), logger.log_warn.call_args.args[0])
        logger.log_err.assert_not_called()

    def test_arrival_reaches_a_view_through_an_orphaned_instance(self):
        """A stale held instance must not hide people who move in later.

        The idmapper can evict a room and a later save re-cache the stale
        instance over the reloaded one. A viewer holding the reloaded instance
        reads through the live row, so an arrival reconciled against the
        re-cached instance is still seen.
        """
        fresh = self._reload(self.room1)
        newcomer = create.create_object(key="newcomer", location=self.room2)
        self.assertNotIn(newcomer, fresh.contents)

        self.room1.save()  # re-cache the stale, evicted instance
        self.assertIs(ObjectDB.__instance_cache__.get(self.room1.pk), self.room1)

        newcomer.location = self.room1

        self.assertIn(newcomer, self.room1.contents)
        self.assertIn(newcomer, fresh.contents)


class TestMoveResult(BaseEvenniaTest):
    """The truthful, bool-compatible result of ``move_to`` (MoveResult)."""

    def test_success_is_truthy_and_committed(self):
        from evennia.objects.mixins.movement import MoveResult

        result = self.obj1.move_to(self.room2)
        self.assertIsInstance(result, MoveResult)
        self.assertTrue(result)
        self.assertTrue(result.committed)
        self.assertEqual(result.hook_errors, [])
        self.assertTrue(self.obj1 in self.room2.contents)

    def test_move_invalidates_only_location_sensitive_authorization_labels(self):
        from evennia.authorization import storage
        from evennia.authorization.resources import ResourceAdapter

        stable = ResourceAdapter("stable", lambda resource: True, lambda resource: resource.pk)
        sensitive = ResourceAdapter(
            "sensitive",
            lambda resource: True,
            lambda resource: resource.pk,
            location_sensitive=True,
        )
        with patch.object(storage.resource_adapters, "for_resource", return_value=stable):
            with patch.object(
                storage, "bump_resource_generation", wraps=storage.bump_resource_generation
            ) as bump:
                self.assertTrue(self.obj1.move_to(self.room2, quiet=True))
            bump.assert_not_called()
        with patch.object(storage.resource_adapters, "for_resource", return_value=sensitive):
            with patch.object(
                storage, "bump_resource_generation", wraps=storage.bump_resource_generation
            ) as bump:
                self.assertTrue(self.obj1.move_to(self.room1, quiet=True))
            bump.assert_called_once_with(self.obj1)

    def test_pre_move_veto_is_falsy_and_uncommitted(self):
        with patch.object(type(self.obj1), "at_pre_move", return_value=False):
            result = self.obj1.move_to(self.room2)
        self.assertFalse(result)
        self.assertFalse(result.committed)
        self.assertTrue(result.vetoed)
        self.assertEqual(result.failed_stage, "at_pre_move")
        # never left the source room
        self.assertTrue(self.obj1 in self.room1.contents)
        self.assertFalse(self.obj1 in self.room2.contents)

    def test_post_commit_hook_error_keeps_move_truthful(self):
        # A post-commit hook that raises must NOT report failure: the object
        # already moved, so callers must not retry.
        boom = MagicMock(side_effect=RuntimeError("boom"))
        with patch.object(type(self.obj1), "at_post_move", boom):
            result = self.obj1.move_to(self.room2)
        self.assertTrue(result)  # truthy: the move stands
        self.assertTrue(result.committed)
        self.assertEqual(result.failed_stage, "at_post_move")
        self.assertEqual(len(result.hook_errors), 1)
        self.assertEqual(result.hook_errors[0][0], "at_post_move")
        # the object really is in the destination despite the hook error
        self.assertTrue(self.obj1 in self.room2.contents)
        self.assertFalse(self.obj1 in self.room1.contents)

    def test_bool_equality_backwards_compatible(self):
        # legacy code comparing against True/False keeps working
        self.assertEqual(self.obj1.move_to(self.room2), True)
        with patch.object(type(self.obj1), "at_pre_move", return_value=False):
            self.assertEqual(self.obj1.move_to(self.room1), False)

    def test_async_move_commits_row_and_contents_caches(self):
        from evennia.utils import clock, defer

        async def immediate(worker, *args, **kwargs):
            return worker(*args, **kwargs)

        with (
            patch.object(clock, "loop_running", return_value=True),
            patch.object(defer, "in_thread", side_effect=immediate) as offload,
        ):
            result = clock.run_coroutine(self.obj1.move_to_async(self.room2, quiet=True)).result()

        self.assertTrue(result)
        self.assertEqual(
            ObjectDB.objects.filter(pk=self.obj1.pk)
            .values_list("db_location_id", flat=True)
            .first(),
            self.room2.pk,
        )
        self.assertNotIn(self.obj1, self.room1.contents)
        self.assertIn(self.obj1, self.room2.contents)
        self.assertEqual(self.obj1._loaded_location_id, self.room2.pk)
        worker_args = offload.call_args.args[1:]
        self.assertTrue(all(not isinstance(value, ObjectDB) for value in worker_args))

    def test_async_move_uses_location_sensitive_authorization_invalidation(self):
        from evennia.authorization import storage
        from evennia.authorization.resources import ResourceAdapter
        from evennia.utils import clock, defer

        async def immediate(worker, *args, **kwargs):
            return worker(*args, **kwargs)

        stable = ResourceAdapter("stable", lambda resource: True, lambda resource: resource.pk)
        with (
            patch.object(storage.resource_adapters, "for_resource", return_value=stable),
            patch.object(
                storage, "bump_resource_generation", wraps=storage.bump_resource_generation
            ) as bump,
            patch.object(clock, "loop_running", return_value=True),
            patch.object(defer, "in_thread", side_effect=immediate),
        ):
            result = clock.run_coroutine(self.obj1.move_to_async(self.room2, quiet=True)).result()

        self.assertTrue(result)
        bump.assert_not_called()

    def test_async_move_lost_update_does_not_change_local_state(self):
        from evennia.utils import clock, defer

        async def conflict(*args, **kwargs):
            return 0

        with (
            patch.object(clock, "loop_running", return_value=True),
            patch.object(defer, "in_thread", side_effect=conflict),
        ):
            result = clock.run_coroutine(self.obj1.move_to_async(self.room2, quiet=True)).result()

        self.assertFalse(result)
        self.assertEqual(result.failed_stage, "location_conflict")
        self.assertIs(self.obj1.location, self.room1)
        self.assertIn(self.obj1, self.room1.contents)
        self.assertNotIn(self.obj1, self.room2.contents)

    def test_async_move_rejects_adoption_when_the_row_was_replaced(self):
        from evennia.utils import clock, defer

        race_room = create.create_object(DefaultObject, key="race-room")

        def raced(worker, *args, **kwargs):
            changed = worker(*args, **kwargs)
            # A concurrent owner-thread write lands after our conditional
            # update: the row no longer holds the destination we set.
            self.obj1.location = race_room
            return changed

        with (
            patch.object(clock, "loop_running", return_value=True),
            patch.object(defer, "in_thread", side_effect=raced),
        ):
            result = clock.run_coroutine(self.obj1.move_to_async(self.room2, quiet=True)).result()

        self.assertFalse(result)
        self.assertEqual(result.failed_stage, "location_conflict")
        self.assertIs(self.obj1.location, race_room)
        self.assertNotIn(self.obj1, self.room2.contents)
        self.assertEqual(
            ObjectDB.objects.filter(pk=self.obj1.pk)
            .values_list("db_location_id", flat=True)
            .first(),
            race_room.pk,
        )

    def test_conditional_update_noop_verifies_without_writing(self):
        """A move to the current location may not depend on changed-row counts."""

        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        meta = ObjectDB._meta
        args = (
            "default",
            meta.db_table,
            "id",
            "db_location_id",
            self.obj1.pk,
            self.room1.pk,
            self.room1.pk,
        )
        with CaptureQueriesContext(connection) as ctx:
            changed = ObjectDB.compare_and_set_location(*args)
        self.assertEqual(changed, 1)
        self.assertFalse(
            [q for q in ctx.captured_queries if q["sql"].strip().upper().startswith("UPDATE")]
        )
        # Once the row no longer holds the expected location it is a real conflict.
        self.obj1.location = self.room2
        self.assertEqual(ObjectDB.compare_and_set_location(*args), 0)

    def test_async_move_conflict_sends_no_leave_announce(self):
        """A lost optimistic update must not tell the source room the mover left."""
        from evennia.utils import clock, defer

        async def conflict(*args, **kwargs):
            return 0

        with (
            patch.object(clock, "loop_running", return_value=True),
            patch.object(defer, "in_thread", side_effect=conflict),
            patch.object(self.room1, "msg_contents") as room_said,
        ):
            result = clock.run_coroutine(self.obj1.move_to_async(self.room2, quiet=False)).result()

        self.assertFalse(result)
        room_said.assert_not_called()

    def test_async_move_announce_maps_source_after_commit(self):
        """The leave announce maps {origin} from the source room, not the live location."""
        from evennia.utils import clock, defer

        async def immediate(worker, *args, **kwargs):
            return worker(*args, **kwargs)

        original = self.room1.msg_contents

        with (
            patch.object(clock, "loop_running", return_value=True),
            patch.object(defer, "in_thread", side_effect=immediate),
            patch.object(self.room1, "msg_contents", side_effect=original) as room_said,
            patch.object(self.room2, "msg_contents"),
        ):
            result = clock.run_coroutine(self.obj1.move_to_async(self.room2, quiet=False)).result()

        self.assertTrue(result)
        room_said.assert_called_once()
        mapping = room_said.call_args.kwargs["mapping"]
        self.assertIs(mapping["origin"], self.room1)

    def test_async_move_into_own_contents_reports_location_failure(self):
        """Placing the mover inside its own contents fails identically on both paths."""
        from evennia.utils import clock, defer

        child = create.create_object(DefaultObject, key="own-child", location=self.obj1)

        sync_result = self.obj1.move_to(child, quiet=True)
        self.assertFalse(sync_result)
        self.assertEqual(sync_result.failed_stage, "location")

        async def immediate(worker, *args, **kwargs):
            return worker(*args, **kwargs)

        with (
            patch.object(clock, "loop_running", return_value=True),
            patch.object(defer, "in_thread", side_effect=immediate),
        ):
            async_result = clock.run_coroutine(self.obj1.move_to_async(child, quiet=True)).result()

        self.assertFalse(async_result)
        self.assertEqual(async_result.failed_stage, "location")
        self.assertIs(self.obj1.location, self.room1)

    def test_loop_guard_boundary_agrees_between_paths(self):
        """Both paths detect a cycle that closes within the eleven inspected nodes."""

        from evennia.utils import clock, defer

        chain = []
        parent = self.obj1
        for index in range(10):
            parent = create.create_object(
                DefaultObject, key=f"guard-chain-{index}", location=parent
            )
            chain.append(parent)
        # From chain[-1] the walk reaches obj1 as the eleventh inspected node.
        edge = chain[-1]

        sync_result = self.obj1.move_to(edge, quiet=True)
        self.assertFalse(sync_result)
        self.assertEqual(sync_result.failed_stage, "location")

        async def immediate(worker, *args, **kwargs):
            return worker(*args, **kwargs)

        with (
            patch.object(clock, "loop_running", return_value=True),
            patch.object(defer, "in_thread", side_effect=immediate),
        ):
            async_result = clock.run_coroutine(self.obj1.move_to_async(edge, quiet=True)).result()

        self.assertFalse(async_result)
        self.assertEqual(async_result.failed_stage, "location")
        self.assertIs(self.obj1.location, self.room1)

    def test_async_move_allows_chains_deeper_than_the_guarded_depth(self):
        """The sync loop guard gives up past depth 10; the async one must too."""
        from evennia.utils import clock, defer

        parent = self.room1
        for index in range(12):
            parent = create.create_object(DefaultObject, key=f"nest{index}", location=parent)
        destination = parent

        sync_result = self.obj2.move_to(destination, quiet=True)

        async def immediate(worker, *args, **kwargs):
            return worker(*args, **kwargs)

        with (
            patch.object(clock, "loop_running", return_value=True),
            patch.object(defer, "in_thread", side_effect=immediate),
        ):
            async_result = clock.run_coroutine(
                self.obj1.move_to_async(destination, quiet=True)
            ).result()

        self.assertTrue(sync_result)
        self.assertTrue(async_result)
        self.assertEqual(self.obj1.location, destination)
        self.assertEqual(self.obj2.location, destination)

    def test_async_move_result_matches_sync_for_veto_and_missing_destination(self):
        from evennia.utils import clock, defer

        async def immediate(worker, *args, **kwargs):
            return worker(*args, **kwargs)

        def run_async(coro):
            with (
                patch.object(clock, "loop_running", return_value=True),
                patch.object(defer, "in_thread", side_effect=immediate),
            ):
                return clock.run_coroutine(coro).result()

        with patch.object(type(self.obj1), "at_pre_move", return_value=False):
            sync_veto = self.obj1.move_to(self.room2, quiet=True)
        with patch.object(type(self.obj1), "at_pre_move", return_value=False):
            async_veto = run_async(self.obj1.move_to_async(self.room2, quiet=True))

        self.assertEqual(sync_veto.committed, async_veto.committed)
        self.assertEqual(sync_veto.vetoed, async_veto.vetoed)
        self.assertEqual(sync_veto.failed_stage, async_veto.failed_stage)
        self.assertFalse(async_veto)

        sync_missing = self.obj1.move_to(None, quiet=True)
        async_missing = run_async(self.obj1.move_to_async(None, quiet=True))
        self.assertEqual(sync_missing.committed, async_missing.committed)
        self.assertEqual(sync_missing.failed_stage, async_missing.failed_stage)
        self.assertEqual(async_missing.failed_stage, "no_destination")


class TestExitCommand(BaseEvenniaTest):
    """Test the ExitCommand class."""

    def _get_exit_cmd(self):
        """Create an ExitCommand from the test exit object."""
        cmdset = self.exit.create_exit_cmdset(self.exit)
        return [cmd for cmd in cmdset.commands if cmd.key == "out"][0]

    def test_get_display_name(self):
        """ExitCommand.get_display_name should delegate to the exit object."""
        cmd = self._get_exit_cmd()
        self.assertEqual(cmd.get_display_name(self.char1), "out")

    def test_get_extra_info_with_destination(self):
        """ExitCommand.get_extra_info should show destination."""
        cmd = self._get_exit_cmd()
        info = cmd.get_extra_info(self.char1)
        self.assertIn("Room2", info)

    def test_get_extra_info_no_destination(self):
        """ExitCommand.get_extra_info should return '(exit)' with no destination."""
        self.exit.destination = None
        cmd = self._get_exit_cmd()
        info = cmd.get_extra_info(self.char1)
        self.assertIn("exit", info)


class SubAttributeProperty(AttributeProperty):
    pass


class SubTagProperty(TagProperty):
    pass


class CustomizedProperty(AttributeProperty):
    def at_set(self, value, obj):
        obj.settest = value
        return value

    def at_get(self, value, obj):
        return value + obj.awaretest


class TestObjectPropertiesClass(DefaultObject):
    attr1 = AttributeProperty(default="attr1")
    attr2 = AttributeProperty(default="attr2", category="attrcategory")
    attr3 = AttributeProperty(default="attr3", autocreate=False)
    attr4 = SubAttributeProperty(default="attr4")
    attr5 = AttributeProperty(default=list, autocreate=False)
    attr6 = AttributeProperty(default=[None], autocreate=False)
    attr7 = AttributeProperty(default=list)
    attr8 = AttributeProperty(default=[None])
    cusattr = CustomizedProperty(default=5)
    tag1 = TagProperty()
    tag2 = TagProperty(category="tagcategory")
    tag3 = SubTagProperty()
    testalias = AliasProperty()
    testperm = PermissionProperty()
    awaretest = 5
    settest = 0
    tagcategory1 = TagCategoryProperty("category_tag1")
    tagcategory2 = TagCategoryProperty("category_tag1", "category_tag2", "category_tag3")

    @property
    def base_property(self):
        self.property_initialized = True


class MixinAttributeProperty:
    strength = AttributeProperty(default=0, category="stat")
    agility = AttributeProperty(default=0, category="stat", autocreate=False)


class MixinTagProperty:
    mytag = TagProperty(category="mixin_tags")


class TestObjectPropertiesMixinClass(MixinAttributeProperty, MixinTagProperty, DefaultObject):
    pass


class TestProperties(EvenniaTestCase):
    """
    Test Properties.

    """

    def setUp(self):
        self.obj: TestObjectPropertiesClass = create.create_object(
            TestObjectPropertiesClass, key="testobj"
        )

    def tearDown(self):
        self.obj.delete()

    def test_attribute_properties(self):
        obj = self.obj

        self.assertEqual(obj.db.attr1, "attr1")
        self.assertEqual(obj.attributes.get("attr1"), "attr1")
        self.assertEqual(obj.attr1, "attr1")

        self.assertEqual(obj.attributes.get("attr2", category="attrcategory"), "attr2")
        self.assertEqual(obj.db.attr2, None)  # category mismatch
        self.assertEqual(obj.attr2, "attr2")

        self.assertEqual(obj.db.attr3, None)  # non-autocreate, so not in db yet
        self.assertFalse(obj.attributes.has("attr3"))
        self.assertEqual(obj.attr3, "attr3")

        self.assertEqual(obj.db.attr4, "attr4")
        self.assertEqual(obj.attributes.get("attr4"), "attr4")
        self.assertEqual(obj.attr4, "attr4")

        obj.attr3 = "attr3b"  # stores it in db!

        self.assertEqual(obj.db.attr3, "attr3b")
        self.assertTrue(obj.attributes.has("attr3"))

    def test_tag_properties(self):
        obj = self.obj

        self.assertTrue(obj.tags.has("tag1"))
        self.assertTrue(obj.tags.has("tag2", category="tagcategory"))
        self.assertTrue(obj.tags.has("tag3"))

        self.assertTrue(obj.aliases.has("testalias"))
        self.assertTrue(obj.permissions.has("testperm"))

        # Verify that regular properties do not get fetched in init_evennia_properties,
        # only Attribute or TagProperties.
        self.assertFalse(hasattr(obj, "property_initialized"))

    def test_tag_category_properties(self):
        obj = self.obj

        self.assertFalse(obj.tags.has("category_tag1"))  # no category
        self.assertTrue(obj.tags.has("category_tag1", category="tagcategory1"))
        self.assertTrue(obj.tags.has("category_tag1", category="tagcategory2"))
        self.assertTrue(obj.tags.has("category_tag2", category="tagcategory2"))
        self.assertTrue(obj.tags.has("category_tag3", category="tagcategory2"))

        self.assertEqual(obj.tagcategory1, ["category_tag1"])
        self.assertEqual(
            set(obj.tagcategory2), set(["category_tag1", "category_tag2", "category_tag3"])
        )

    def test_tag_category_properties_external_modification(self):
        obj = self.obj

        self.assertEqual(obj.tagcategory1, ["category_tag1"])
        self.assertEqual(
            set(obj.tagcategory2), set(["category_tag1", "category_tag2", "category_tag3"])
        )

        # add extra tag to category
        obj.tags.add("category_tag2", category="tagcategory1")
        self.assertEqual(
            set(obj.tags.get(category="tagcategory1")),
            set(["category_tag1", "category_tag2"]),
        )
        self.assertEqual(set(obj.tagcategory1), set(["category_tag1", "category_tag2"]))

        # add/remove extra tags to category
        obj.tags.add("category_tag4", category="tagcategory2")
        obj.tags.remove("category_tag3", category="tagcategory2")
        self.assertEqual(
            set(obj.tags.get(category="tagcategory2", return_list=True)),
            set(["category_tag1", "category_tag2", "category_tag4"]),
        )
        # note that when we access the property again, it will be updated to contain the same tags
        self.assertEqual(
            set(obj.tagcategory2),
            set(["category_tag1", "category_tag2", "category_tag3", "category_tag4"]),
        )

        del obj.tagcategory1
        # should be deleted from database
        self.assertEqual(obj.tags.get(category="tagcategory1", return_list=True), [])
        # accessing the property should return the default value
        self.assertEqual(obj.tagcategory1, ["category_tag1"])

        del obj.tagcategory2
        # should be deleted from database
        self.assertEqual(obj.tags.get(category="tagcategory2", return_list=True), [])
        # accessing the property should return the default value
        self.assertEqual(
            set(obj.tagcategory2), set(["category_tag1", "category_tag2", "category_tag3"])
        )

    def test_object_awareness(self):
        """Test the "object-awareness" of customized AttributeProperty getter/setters"""
        obj = self.obj

        # attribute properties receive on obj ref in the getter/setter that can customize return
        self.assertEqual(obj.cusattr, 10)
        self.assertEqual(obj.settest, 5)
        obj.awaretest = 10
        self.assertEqual(obj.cusattr, 15)
        obj.cusattr = 10
        self.assertEqual(obj.cusattr, 20)
        self.assertEqual(obj.settest, 10)

        # attribute value mutates if you do += or similar (combined get-set)
        obj.cusattr += 10
        self.assertEqual(obj.attributes.get("cusattr"), 30)
        self.assertEqual(obj.settest, 30)
        self.assertEqual(obj.cusattr, 40)
        obj.awaretest = 0
        obj.cusattr += 20
        self.assertEqual(obj.attributes.get("cusattr"), 50)
        self.assertEqual(obj.settest, 50)
        self.assertEqual(obj.cusattr, 50)
        del obj.cusattr
        self.assertEqual(obj.cusattr, 5)
        self.assertEqual(obj.settest, 5)

    def test_stored_object_queries(self):
        """
        Test https://github.com/evennia/evennia/issues/3155, where AttributeProperties
        holding another object references would lead to db queries not finding
        that nested object.
        """
        obj1 = create.create_object(TestObjectPropertiesClass, key="obj1")
        obj2 = create.create_object(TestObjectPropertiesClass, key="obj2")
        obj1.attr1 = obj2

        # check property works
        self.assertEqual(obj1.attr1, obj2)

        self.assertEqual(obj1.attributes.get("attr1"), obj2)
        obj1.attributes.reset_cache()
        self.assertEqual(obj1.attributes.get("attr1"), obj2)

        obj1.delete()
        obj2.delete()

    def test_not_create_attribute_with_autocreate_false(self):
        """
        Test that AttributeProperty with autocreate=False does not create an attribute in the database.

        """
        obj = create.create_object(TestObjectPropertiesClass, key="obj1")

        self.assertEqual(obj.attr3, "attr3")
        self.assertEqual(obj.attributes.get("attr3"), None)

        self.assertEqual(obj.attr5, [])
        self.assertEqual(obj.attributes.get("attr5"), None)

        obj.delete()

    def test_callable_defaults__autocreate_false(self):
        """
        Test https://github.com/evennia/evennia/issues/3488, where a callable default value like `list`
        would produce an infinitely empty result even when appended to.

        """
        obj1 = create.create_object(TestObjectPropertiesClass, key="obj1")
        obj2 = create.create_object(TestObjectPropertiesClass, key="obj2")

        self.assertEqual(obj1.attr5, [])
        obj1.attr5.append(1)
        self.assertEqual(obj1.attr5, [1])

        # check cross-instance sharing
        self.assertEqual(obj2.attr5, [], "cross-instance sharing detected")

    def test_mutable_defaults__autocreate_false(self):
        """
        Test https://github.com/evennia/evennia/issues/3488, where a mutable default value (like a
        list `[]` or `[None]`) would not be updated in the database when appended to.

        Note that using a mutable default value is not recommended, as the mutable will share the
        same memory space across all instances of the class. This means that if one instance modifiesA
        the mutable, all instances will be affected.

        """
        obj1 = create.create_object(TestObjectPropertiesClass, key="obj1")
        obj2 = create.create_object(TestObjectPropertiesClass, key="obj2")

        self.assertEqual(obj1.attr6, [None])
        obj1.attr6.append(1)
        self.assertEqual(obj1.attr6, [None, 1])

        obj1.attr6[1] = 2
        self.assertEqual(obj1.attr6, [None, 2])

        # check cross-instance sharing
        self.assertEqual(obj2.attr6, [None], "cross-instance sharing detected")

        obj1.delete()
        obj2.delete()

    def test_callable_defaults__autocreate_true(self):
        """
        Test callables with autocreate=True.

        """
        obj1 = create.create_object(TestObjectPropertiesClass, key="obj1")
        obj2 = create.create_object(TestObjectPropertiesClass, key="obj1")

        self.assertEqual(obj1.attr7, [])
        obj1.attr7.append(1)
        self.assertEqual(obj1.attr7, [1])

        # check cross-instance sharing
        self.assertEqual(obj2.attr7, [])

    def test_mutable_defaults__autocreate_true(self):
        """
        Test mutable defaults with autocreate=True.

        """
        obj1 = create.create_object(TestObjectPropertiesClass, key="obj1")
        obj2 = create.create_object(TestObjectPropertiesClass, key="obj2")

        self.assertEqual(obj1.attr8, [None])
        obj1.attr8.append(1)
        self.assertEqual(obj1.attr8, [None, 1])

        obj1.attr8[1] = 2
        self.assertEqual(obj1.attr8, [None, 2])

        # check cross-instance sharing
        self.assertEqual(obj2.attr8, [None])

        obj1.delete()
        obj2.delete()

    def test_mixin_properties_initialized_on_creation(self):
        """
        Test regression for #3155: properties on mixins should initialize on create.
        """
        obj = create.create_object(TestObjectPropertiesMixinClass, key="mixin_prop_obj")

        self.assertEqual(obj.attributes.get("strength", category="stat"), 0)
        self.assertEqual(obj.strength, 0)

        # non-autocreate should still not exist in db until explicitly accessed
        self.assertEqual(obj.attributes.get("agility", category="stat"), None)
        self.assertEqual(obj.agility, 0)
        self.assertEqual(obj.attributes.get("agility", category="stat"), None)

        self.assertTrue(obj.tags.has("mytag", category="mixin_tags"))

        obj.delete()


class TestMsgContentsRecipients(BaseEvenniaTest):
    def test_get_message_recipients_respects_exclude(self):
        self.char2.location = self.room1
        recipients = self.room1.get_message_recipients(exclude=[self.char1])
        self.assertIn(self.char2, recipients)
        self.assertNotIn(self.char1, recipients)

    def test_msg_contents_director_only(self):
        self.char1.location = self.room1
        self.char2.location = self.room1
        with patch.object(self.char2, "msg") as mock_msg:
            self.room1.msg_contents(
                "{speaker} waves.",
                from_obj=self.char1,
                mapping={"speaker": self.char1},
            )
            self.assertTrue(mock_msg.called)
            text = mock_msg.call_args[1].get("text") or mock_msg.call_args[0][0]
            if isinstance(text, tuple):
                text = text[0]
            if hasattr(text, "body"):
                text = text.body
            self.assertIn("waves", text)


class TestExtraDisplayState(BaseEvenniaTest):
    """get_extra_display_state renders via the {extra_state} template key."""

    def test_stub_is_empty(self):
        out = strip_ansi(self.char1.return_appearance(self.char1))
        self.assertNotIn("\n\n", out, msg="Stub should not introduce a blank line")

    def test_override_appears_in_output(self):
        with patch.object(
            DefaultCharacter,
            "get_extra_display_state",
            return_value="\nis poised for combat.",
        ):
            out = strip_ansi(self.char1.return_appearance(self.char1))
        self.assertIn("is poised for combat.", out)


class TestMovementHookRenames(BaseEvenniaTest):
    """Renamed and new movement hooks fire with the right semantics."""

    def test_at_pre_leave_veto_aborts_move(self):
        with patch.object(type(self.room1), "at_pre_leave", return_value=False):
            ok = self.char1.move_to(self.room2, quiet=True)
        self.assertFalse(ok)
        self.assertEqual(self.char1.location, self.room1)

    def test_at_pre_arrive_veto_aborts_move(self):
        with patch.object(type(self.room2), "at_pre_arrive", return_value=False):
            ok = self.char1.move_to(self.room2, quiet=True)
        self.assertFalse(ok)
        self.assertEqual(self.char1.location, self.room1)

    def test_at_post_leave_fires_after_location_change(self):
        observed = {}

        def spy(self, moved_obj, target_location, **kwargs):
            observed["src_contains_mover"] = moved_obj in self.contents
            observed["mover_loc"] = moved_obj.location

        with patch.object(type(self.room1), "at_post_leave", spy):
            self.char1.move_to(self.room2, quiet=True)
        self.assertFalse(observed["src_contains_mover"])
        self.assertEqual(observed["mover_loc"], self.room2)

    def test_at_post_arrive_fires_after_location_change(self):
        observed = {}

        def spy(self, moved_obj, source_location, **kwargs):
            observed["dest_contains_mover"] = moved_obj in self.contents

        with patch.object(type(self.room2), "at_post_arrive", spy):
            self.char1.move_to(self.room2, quiet=True)
        self.assertTrue(observed["dest_contains_mover"])


class TestAtPreRename(BaseEvenniaTest):
    """at_pre_rename can veto a rename."""

    def test_veto_blocks_rename(self):
        with patch.object(type(self.obj1), "at_pre_rename", return_value=False):
            old = self.obj1.key
            self.obj1.key = "shouldnotapply"
        self.assertEqual(self.obj1.key, old)

    def test_allow_lets_rename_proceed(self):
        self.obj1.key = "renamed_ok"
        self.assertEqual(self.obj1.key, "renamed_ok")

    def test_identity_rename_skips_hooks(self):
        same = self.obj1.key
        with (
            patch.object(type(self.obj1), "at_pre_rename") as pre,
            patch.object(type(self.obj1), "at_post_rename") as post,
        ):
            self.obj1.key = same
            pre.assert_not_called()
            post.assert_not_called()


class TestTraverseRefactor(BaseEvenniaTest):
    """do_traverse routes through at_pre_traverse for veto semantics."""

    def test_at_pre_traverse_veto_routes_to_failed(self):
        # self.exit goes from room1 -> room2; self.char1 is in room1.
        with (
            patch.object(type(self.exit), "at_pre_traverse", return_value=False),
            patch.object(type(self.exit), "at_failed_traverse") as failed,
        ):
            self.exit.do_traverse(self.char1, self.room2)
        failed.assert_called_once()
        self.assertEqual(self.char1.location, self.room1)

    def test_at_pre_traverse_allow_lets_move_through(self):
        self.exit.do_traverse(self.char1, self.room2)
        self.assertEqual(self.char1.location, self.room2)


class TestAtPostLoadRename(BaseEvenniaTest):
    """at_post_load replaces at_init as the cache-load hook."""

    def test_hook_exists_on_typed_object(self):
        # The hook is defined; the rename did not silently drop it.
        self.assertTrue(callable(getattr(self.obj1, "at_post_load", None)))
        self.assertFalse(hasattr(type(self.obj1), "at_init"))


class TestVetoRule(BaseEvenniaTest):
    """is_veto: implicit None allows; explicit False (and other non-None
    falsy) vetoes. Applied across every vetoable pre-hook in the engine.
    """

    def test_at_pre_move_none_allows(self):
        # Regression for the implicit-None footgun: an override that does
        # side effects and forgets `return True` should not block the move.
        with patch.object(type(self.char1), "at_pre_move", return_value=None):
            ok = self.char1.move_to(self.room2, quiet=True)
        self.assertTrue(ok)
        self.assertEqual(self.char1.location, self.room2)

    def test_at_pre_move_false_vetoes(self):
        with patch.object(type(self.char1), "at_pre_move", return_value=False):
            ok = self.char1.move_to(self.room2, quiet=True)
        self.assertFalse(ok)
        self.assertEqual(self.char1.location, self.room1)

    def test_at_pre_leave_none_allows(self):
        with patch.object(type(self.room1), "at_pre_leave", return_value=None):
            ok = self.char1.move_to(self.room2, quiet=True)
        self.assertTrue(ok)

    def test_at_pre_arrive_none_allows(self):
        with patch.object(type(self.room2), "at_pre_arrive", return_value=None):
            ok = self.char1.move_to(self.room2, quiet=True)
        self.assertTrue(ok)

    def test_at_pre_traverse_none_allows(self):
        with patch.object(type(self.exit), "at_pre_traverse", return_value=None):
            self.exit.do_traverse(self.char1, self.room2)
        self.assertEqual(self.char1.location, self.room2)

    def test_at_pre_rename_none_allows(self):
        with patch.object(type(self.obj1), "at_pre_rename", return_value=None):
            self.obj1.key = "renamed_via_none"
        self.assertEqual(self.obj1.key, "renamed_via_none")

    def test_at_pre_rename_false_vetoes(self):
        old = self.obj1.key
        with patch.object(type(self.obj1), "at_pre_rename", return_value=False):
            self.obj1.key = "should_not_apply"
        self.assertEqual(self.obj1.key, old)

    def test_at_pre_move_zero_vetoes(self):
        # Defensive coverage: a botched expression returning 0 should
        # block, not silently allow.
        with patch.object(type(self.char1), "at_pre_move", return_value=0):
            ok = self.char1.move_to(self.room2, quiet=True)
        self.assertFalse(ok)


class TestAtPrePuppetVeto(BaseEvenniaTest):
    """at_pre_puppet is now vetoable: False blocks the puppet attach."""

    def test_false_blocks_puppet(self):
        # Detach the fixture session first, then re-attempt with a vetoing
        # at_pre_puppet override on the character. Restore location
        # because at_post_unpuppet clears it and we're skipping the
        # location-restoration logic in DefaultCharacter.at_pre_puppet.
        self.account.unpuppet_object(self.session)
        self.char1.location = self.room1
        with patch.object(type(self.char1), "at_pre_puppet", return_value=False):
            self.account.puppet_object(self.session, self.char1)
        # Puppet did not attach; session drives no body.
        self.assertIsNone(self.session.get_puppet())
        self.assertIsNone(self.session.bid)

    def test_none_allows_puppet(self):
        self.account.unpuppet_object(self.session)
        self.char1.location = self.room1
        with patch.object(type(self.char1), "at_pre_puppet", return_value=None):
            self.account.puppet_object(self.session, self.char1)
        self.assertEqual(self.session.get_puppet(), self.char1)


class TestTransformHookNoneRule(BaseEvenniaTest):
    """C-class transform hooks: None means "use original"; non-None falsy
    aborts; truthy replaces. Regression for the symmetric footgun fix.
    """

    def test_at_pre_say_none_uses_original(self):
        # An override that does side effects and forgets to return the
        # message must NOT silently kill the say.
        from evennia.commands.default.general import CmdSay

        spoken = []
        original_at_say = type(self.char1).at_say

        def capture_say(self, speech, **kwargs):
            spoken.append(speech)
            return original_at_say(self, speech, **kwargs)

        with (
            patch.object(type(self.char1), "at_pre_say", return_value=None),
            patch.object(type(self.char1), "at_say", capture_say),
        ):
            cmd = CmdSay()
            cmd.caller = self.char1
            cmd.args = "hello world"
            cmd.func()
        self.assertEqual(spoken, ["hello world"])

    def test_at_pre_say_false_aborts(self):
        from evennia.commands.default.general import CmdSay

        with (
            patch.object(type(self.char1), "at_pre_say", return_value=False),
            patch.object(type(self.char1), "at_say") as say_mock,
        ):
            cmd = CmdSay()
            cmd.caller = self.char1
            cmd.args = "hello world"
            cmd.func()
        say_mock.assert_not_called()

    def test_at_pre_say_truthy_replaces(self):
        from evennia.commands.default.general import CmdSay

        spoken = []

        def at_say_spy(self, speech, **kwargs):
            spoken.append(speech)

        with (
            patch.object(type(self.char1), "at_pre_say", return_value="REWRITTEN"),
            patch.object(type(self.char1), "at_say", at_say_spy),
        ):
            cmd = CmdSay()
            cmd.caller = self.char1
            cmd.args = "original"
            cmd.func()
        self.assertEqual(spoken, ["REWRITTEN"])


class TestContentGroupLabel(BaseEvenniaTest):
    """get_content_group_label drives the 'Characters:' / 'You see:' prefixes.
    Stock returns '' so the prefix is suppressed; overrides restore opinionated
    labels.
    """

    def test_stock_characters_has_no_prefix(self):
        self.char2.location = self.room1
        out = strip_ansi(self.room1.get_display_characters(self.char1))
        self.assertNotIn("Characters:", out)
        self.assertIn(self.char2.name, out)

    def test_stock_things_has_no_prefix(self):
        self.obj1.location = self.room1
        out = strip_ansi(self.room1.get_display_things(self.char1))
        self.assertNotIn("You see:", out)

    def test_override_label_restores_prefix(self):
        self.char2.location = self.room1
        with patch.object(
            type(self.room1),
            "get_content_group_label",
            return_value="Characters",
        ):
            out = strip_ansi(self.room1.get_display_characters(self.char1))
        self.assertIn("Characters:", out)

    def test_empty_group_returns_empty_string(self):
        # No characters present besides looker -> empty result with no orphan
        # whitespace from a stale label.
        for char in list(self.room1.contents):
            if char is not self.char1:
                char.location = None
        self.assertEqual(self.room1.get_display_characters(self.char1), "")


class TestSayTemplateHooks(BaseEvenniaTest):
    """Stock at_say templates are empty by default; overrides on the three
    template hooks restore opinionated language without re-implementing the
    broadcast machinery.
    """

    def test_stock_say_broadcasts_nothing(self):
        with (
            patch.object(self.char1, "msg") as self_msg,
            patch.object(self.room1, "msg_contents") as loc_msg,
        ):
            self.char1.location = self.room1
            self.char1.at_say("hello", msg_self=True)
        self_msg.assert_not_called()
        loc_msg.assert_not_called()

    def test_self_template_override_echoes(self):
        with (
            patch.object(
                type(self.char1),
                "get_say_template_self",
                return_value='You say, "{speech}"',
            ),
            patch.object(self.char1, "msg") as self_msg,
        ):
            self.char1.at_say("hi", msg_self=True)
        self_msg.assert_called_once()
        text = self_msg.call_args.kwargs.get("text") or self_msg.call_args.args[0]
        if isinstance(text, tuple):
            text = text[0]
        self.assertEqual(text, 'You say, "hi"')

    def test_location_template_override_broadcasts(self):
        self.char1.location = self.room1
        with (
            patch.object(
                type(self.char1),
                "get_say_template_location",
                return_value='{object} says, "{speech}"',
            ),
            patch.object(self.room1, "msg_contents") as loc_msg,
        ):
            self.char1.at_say("hi")
        loc_msg.assert_called_once()

    def test_whisper_receiver_template_override(self):
        from unittest.mock import MagicMock

        receiver = MagicMock()
        receiver.get_display_name.return_value = "Target"
        with patch.object(
            type(self.char1),
            "get_say_template_receivers",
            return_value='{object} whispers: "{speech}"',
        ):
            self.char1.at_say("secret", receivers=[receiver], whisper=True)
        receiver.msg.assert_called_once()


class TestExitsContentGroupLabel(BaseEvenniaTest):
    """`get_display_exits` routes its prefix through `get_content_group_label`.
    Stock returns "" so no "Exits:" label ships engine-side; overrides
    restore an opinionated prefix without re-implementing the renderer.
    """

    def test_stock_exits_has_no_prefix(self):
        DefaultExit.create("south", self.room1, self.room2, account=self.account)
        out = strip_ansi(self.room1.get_display_exits(self.char1))
        self.assertNotIn("Exits:", out)
        self.assertIn("south", out)

    def test_override_label_restores_prefix(self):
        DefaultExit.create("south", self.room1, self.room2, account=self.account)
        with patch.object(
            type(self.room1),
            "get_content_group_label",
            return_value="Exits",
        ):
            out = strip_ansi(self.room1.get_display_exits(self.char1))
        self.assertIn("Exits:", out)

    def test_empty_exits_returns_empty_string(self):
        # room2 has no exits in BaseEvenniaTest setup
        self.assertEqual(self.room2.get_display_exits(self.char1), "")


class TestSelfPronounHook(BaseEvenniaTest):
    """`{self}` in at_say mappings is resolved via `get_self_pronoun(looker)`."""

    def test_stock_self_pronoun_is_you(self):
        self.assertEqual(self.char1.get_self_pronoun(self.char1), "You")

    def test_self_echo_uses_pronoun_hook(self):
        with (
            patch.object(
                type(self.char1),
                "get_say_template_self",
                return_value='{self} say, "{speech}"',
            ),
            patch.object(
                type(self.char1),
                "get_self_pronoun",
                return_value="Ye",
            ),
            patch.object(self.char1, "msg") as self_msg,
        ):
            self.char1.at_say("ahoy", msg_self=True)
        text = self_msg.call_args.kwargs.get("text") or self_msg.call_args.args[0]
        if isinstance(text, tuple):
            text = text[0]
        self.assertEqual(text, 'Ye say, "ahoy"')

    def test_pronoun_hook_receives_per_receiver_looker(self):
        from unittest.mock import MagicMock

        seen = []

        def fake_pronoun(self, looker, **kwargs):
            seen.append(looker)
            return "Y"

        receiver_a = MagicMock()
        receiver_a.get_display_name.return_value = "A"
        receiver_b = MagicMock()
        receiver_b.get_display_name.return_value = "B"
        with (
            patch.object(type(self.char1), "get_self_pronoun", fake_pronoun),
            patch.object(
                type(self.char1),
                "get_say_template_receivers",
                return_value="{self} hears",
            ),
        ):
            self.char1.at_say("x", receivers=[receiver_a, receiver_b], whisper=True)
        # self pronoun resolved once per receiver, with that receiver as looker
        self.assertEqual(seen, [receiver_a, receiver_b])


class TestListEndsep(BaseEvenniaTest):
    """`list_endsep` class attr controls the trailing joiner used by the
    three appearance-mixin content-group helpers (exits, characters, things).
    """

    def test_default_endsep_used_for_exits(self):
        # iter_to_str only emits ", and" with >= 3 items
        DefaultExit.create("south", self.room1, self.room2, account=self.account)
        DefaultExit.create("north", self.room1, self.room2, account=self.account)
        out = strip_ansi(self.room1.get_display_exits(self.char1))
        self.assertIn(", and ", out)

    def test_override_endsep_used_for_exits(self):
        DefaultExit.create("south", self.room1, self.room2, account=self.account)
        DefaultExit.create("north", self.room1, self.room2, account=self.account)
        with patch.object(type(self.room1), "list_endsep", " | "):
            out = strip_ansi(self.room1.get_display_exits(self.char1))
        self.assertIn(" | ", out)
        self.assertNotIn(", and ", out)


class TestObjectDBFromDbPartialLoad(BaseEvenniaTest):
    """Partial loads must never clobber location tracking on cached instances.

    A partial query on a cached object returns the cached instance itself
    (idmapper resolves ``cls(*values)`` to a cache hit), so ``from_db`` sees
    row data describing an instance fuller than the row. Missing fields mean
    "no information", never "reset tracking". Partial *instantiation* of an
    uncached ObjectDB is unsupported outright: construction reads deferred
    fields, and idmapper cannot refresh a deferred field (the refresh query
    returns the same cached instance without applying values).
    """

    def test_cached_partial_load_preserves_tracking(self):
        char, room2 = self.char1, self.room2
        char.move_to(room2, quiet=True)
        self.assertEqual(char._loaded_location_id, room2.id)

        partial = ObjectDB.objects.filter(id=char.id).only("id", "db_attrs").first()

        self.assertIs(partial, char)
        self.assertEqual(char._loaded_location_id, room2.id)

    def test_full_load_tracks_location_id(self):
        char, room2 = self.char1, self.room2
        char.move_to(room2, quiet=True)

        full = ObjectDB.objects.get(id=char.id)
        self.assertEqual(full._loaded_location_id, room2.id)


class TestObjectDBLocationBaseline(BaseEvenniaTest):
    """A direct save of ``db_location`` rebuilds every contents cache only when the old location is unknown.

    ``None`` means the object is known to have had no location, so there is no cache to take it out of.
    A room is the usual case: it clears its own location in ``basetype_setup``, and the location it was
    created with is then saved straight to the database. That rebuilt the cache of every object in
    memory, 15.6 s on prod with about 18,000 loaded.
    """

    @staticmethod
    def _warn():
        return patch("evennia.objects.models.logger.log_warn")

    @staticmethod
    def _rebuilds(warn):
        return [call for call in warn.call_args_list if "no tracked location" in str(call.args[0])]

    def test_a_room_created_inside_an_object_does_not_rebuild_the_caches(self):
        with self._warn() as warn:
            room = create.create_object(DefaultRoom, key="Inside", location=self.obj1)
        self.assertEqual(self._rebuilds(warn), [])
        self.assertIs(room.location, self.obj1)
        self.assertIn(room, self.obj1.contents)
        self.assertEqual(room._loaded_location_id, self.obj1.pk)

    def test_an_object_with_no_location_can_be_given_one_by_a_direct_save(self):
        loose = create.create_object(DefaultObject, key="loose", location=None, nohome=True)
        self.assertIsNone(loose._loaded_location_id)
        with self._warn() as warn:
            loose.db_location = self.room1
            loose.save(update_fields=["db_location"])
        self.assertEqual(self._rebuilds(warn), [])
        self.assertIn(loose, self.room1.contents)
        self.assertEqual(loose._loaded_location_id, self.room1.pk)

    def test_an_object_with_unknown_tracking_still_rebuilds_every_cache(self):
        thing = create.create_object(DefaultObject, key="thing", location=self.room1)
        self.assertIn(thing, self.room1.contents)
        thing._loaded_location_id = UNTRACKED
        with self._warn() as warn:
            thing.db_location = self.room2
            thing.save(update_fields=["db_location"])
        self.assertEqual(len(self._rebuilds(warn)), 1)
        self.assertNotIn(thing, self.room1.contents)
        self.assertIn(thing, self.room2.contents)
        self.assertEqual(thing._loaded_location_id, self.room2.pk)

    def test_a_known_old_location_is_still_taken_out_of_its_cache(self):
        thing = create.create_object(DefaultObject, key="thing", location=self.room1)
        with self._warn() as warn:
            thing.db_location = self.room2
            thing.save(update_fields=["db_location"])
        self.assertEqual(self._rebuilds(warn), [])
        self.assertNotIn(thing, self.room1.contents)
        self.assertIn(thing, self.room2.contents)


class TestSearchPrefer(BaseEvenniaTest):
    """`prefer` settles a match that would otherwise ask which one."""

    def carried(self, key):
        return DefaultObject.create(key, location=self.char1)[0]

    def on_floor(self, key):
        return DefaultObject.create(key, location=self.room1)[0]

    def worn(self, obj):
        return obj.location == self.char1

    def test_the_preferred_match_wins_over_another(self):
        mine = self.carried("bomber jacket")
        self.on_floor("plaid jacket")
        self.assertEqual(self.char1.search_for("jacket", prefer=self.worn), Found(obj=mine))

    def test_an_exact_match_outside_the_set_beats_a_partial_match_in_it(self):
        self.carried("bomber jacket")
        floor = self.on_floor("jacket")
        self.assertEqual(self.char1.search_for("jacket", prefer=self.worn), Found(obj=floor))

    def test_a_match_the_words_do_not_end_is_asked_about(self):
        mask = self.carried("military gas mask")
        filter_ = self.on_floor("gas mask filter")
        result = self.char1.search_for("gas mask", prefer=self.worn)
        self.assertIsInstance(result, Ambiguous)
        self.assertEqual(set(result.candidates), {mask, filter_})

    def test_words_left_out_of_the_middle_still_end_the_name(self):
        mine = self.carried("red leather jacket")
        self.on_floor("red wool jacket")
        self.assertEqual(self.char1.search_for("red jacket", prefer=self.worn), Found(obj=mine))

    def test_the_names_come_from_get_search_names(self):
        mine = self.carried("bomber jacket")
        floor = self.on_floor("plaid jacket")
        with patch.object(
            type(self.char1),
            "get_search_names",
            lambda searcher, obj: ["jacket lining"],
        ):
            result = self.char1.search_for("jacket", prefer=self.worn)
        self.assertIsInstance(result, Ambiguous)
        self.assertEqual(set(result.candidates), {mine, floor})

    def test_several_matches_none_preferred_are_all_asked_about(self):
        first = self.on_floor("plaid jacket")
        second = self.on_floor("denim jacket")
        result = self.char1.search_for("jacket", prefer=self.worn)
        self.assertIsInstance(result, Ambiguous)
        self.assertEqual(set(result.candidates), {first, second})

    def test_several_preferred_matches_are_asked_about_alone(self):
        first = self.carried("bomber jacket")
        second = self.carried("denim jacket")
        self.on_floor("plaid jacket")
        result = self.char1.search_for("jacket", prefer=self.worn)
        self.assertIsInstance(result, Ambiguous)
        self.assertEqual(result.candidates, [first, second])

    def test_no_preferred_match_searches_everything(self):
        floor = self.on_floor("plaid jacket")
        self.assertEqual(self.char1.search_for("jacket", prefer=self.worn), Found(obj=floor))

    def test_a_hidden_preferred_match_does_not_hide_a_visible_one(self):
        from evennia.actions import perception

        hidden = self.carried("bomber jacket")
        floor = self.on_floor("plaid jacket")
        perception.set_visibility_filter(lambda searcher, obj: obj is not hidden)
        self.addCleanup(perception.set_visibility_filter, None)
        result = self.char1.search_for("jacket", prefer=self.worn)
        self.assertNotEqual(result, Found(obj=hidden))
        self.assertIn(floor, result.candidates if isinstance(result, Ambiguous) else [result.obj])

    def test_a_preferred_match_that_fails_its_lock_searches_everything(self):
        locked = self.carried("bomber jacket")
        floor = self.on_floor("plaid jacket")
        with patch.object(locked, "access", return_value=False):
            result = self.char1.search_for("jacket", prefer=self.worn)
        self.assertEqual(result, Found(obj=floor))

    def test_an_ordinal_counts_the_list_the_prompt_shows(self):
        self.carried("bomber jacket")
        self.on_floor("plaid jacket")
        self.carried("denim jacket")
        listed = self.char1.search_for("jacket", prefer=self.worn).candidates
        self.assertEqual(len(listed), 2)
        for phrase, obj in zip(pick_phrases("jacket", len(listed)), listed):
            self.assertEqual(self.char1.search_for(phrase, prefer=self.worn), Found(obj=obj))

    def test_an_ordinal_past_the_prompt_list_finds_nothing(self):
        self.carried("bomber jacket")
        self.carried("denim jacket")
        self.on_floor("plaid jacket")
        self.assertIsInstance(self.char1.search_for("3 jacket", prefer=self.worn), NotFound)

    def test_a_stack_is_built_from_the_preferred_list(self):
        coins = [self.carried("coin"), self.carried("coin")]
        self.on_floor("coin")
        result = self.char1.search_for("coin", stacked=5, prefer=self.worn)
        self.assertEqual(result, Found(obj=coins[0], stack=coins))

    def test_given_candidates_are_narrowed_too(self):
        mine = self.carried("bomber jacket")
        floor = self.on_floor("plaid jacket")
        result = self.char1.search_for("jacket", candidates=[mine, floor], prefer=self.worn)
        self.assertEqual(result, Found(obj=mine))

    def test_a_typed_scope_is_narrowed_too(self):
        mine = self.carried("bomber jacket")
        other = self.carried("plaid jacket")
        result = self.char1.search_for("my jacket", prefer=lambda obj: obj is mine)
        self.assertEqual(result, Found(obj=mine))
        self.assertNotEqual(result, Found(obj=other))

    def test_self_reference_ignores_prefer(self):
        self.assertEqual(
            self.char1.search_for("me", prefer=lambda obj: False), Found(obj=self.char1)
        )

    def test_a_dbref_search_ignores_prefer(self):
        floor = self.on_floor("plaid jacket")
        result = self.char1.search_for(f"#{floor.id}", use_dbref=True, prefer=lambda obj: False)
        self.assertEqual(result, Found(obj=floor))

    def test_no_prefer_searches_as_before(self):
        mine = self.carried("bomber jacket")
        floor = self.on_floor("plaid jacket")
        result = self.char1.search_for("jacket", prefer=None)
        self.assertIsInstance(result, Ambiguous)
        self.assertEqual(set(result.candidates), {mine, floor})

    def test_search_forwards_prefer(self):
        mine = self.carried("bomber jacket")
        self.on_floor("plaid jacket")
        self.assertIs(self.char1.search("jacket", prefer=self.worn), mine)


class TestSearchNameLikeAPick(BaseEvenniaTest):
    """A name can start with the words that pick one of several: "Third Eye", "worn boots"."""

    def carried(self, key, *aliases):
        return create.create_object(
            DefaultObject, key=key, location=self.char1, aliases=list(aliases)
        )

    def on_floor(self, key, *aliases):
        return create.create_object(
            DefaultObject, key=key, location=self.room1, aliases=list(aliases)
        )

    def rows(self, typed, matches):
        """What the which-one prompt says to type for each of `matches`, in its order."""
        with patch.object(self.char1, "msg") as message:
            at_search_result(matches, self.char1, query=typed)
        _head, *rows, _hint = message.call_args.args[0].splitlines()
        return [row.partition(":")[0].strip() for row in rows]

    def assertRowsPick(self, typed, expected):
        """The prompt for `typed` shows the rows `expected`, and typing one picks its thing."""
        result = self.char1.search_for(typed)
        self.assertIsInstance(result, Ambiguous)
        rows = self.rows(typed, result.candidates)
        self.assertEqual(rows, expected)
        for row, obj in zip(rows, result.candidates):
            self.assertEqual(self.char1.search_for(row), Found(obj=obj), row)

    # the full name

    def test_a_name_that_starts_with_a_number_word_is_found(self):
        for name in (
            "Third Eye",
            "Second Hand Coat",
            "Last Will",
            "Other Mother",
            "2nd Ring",
            "12 Gauge Shell",
            "3-Ring Binder",
        ):
            with self.subTest(name=name):
                thing = self.carried(name)
                self.assertEqual(self.char1.search_for(name.lower()), Found(obj=thing))

    def test_a_name_that_starts_with_a_place_word_is_found(self):
        """Each thing is somewhere else than its name would say."""
        things = [self.on_floor(name) for name in ("Mine Fan", "My Little Book", "Worn Boots")]
        things += [self.carried(name) for name in ("Room Key", "Here Be Dragons")]
        for thing in things:
            with self.subTest(name=thing.key):
                self.assertEqual(self.char1.search_for(thing.key.lower()), Found(obj=thing))

    def test_an_alias_is_a_full_name(self):
        self.on_floor("sun")
        self.on_floor("sun")
        lamp = self.carried("desk lamp", "second sun")
        self.assertEqual(self.char1.search_for("second sun"), Found(obj=lamp))

    def test_the_full_name_wins_over_the_ordinal(self):
        eyes = [self.on_floor("eye") for _ in range(3)]
        drug = self.carried("Third Eye")
        self.assertEqual(self.char1.search_for("third eye"), Found(obj=drug))
        for typed in ("3rd eye", "3-eye", "3 eye"):
            with self.subTest(typed=typed):
                self.assertEqual(self.char1.search_for(typed), Found(obj=eyes[2]))

    def test_the_full_name_wins_over_the_place(self):
        worn = self.carried("leather boots")
        worn.db.worn = True
        floor = self.on_floor("worn boots")
        self.assertEqual(self.char1.search_for("worn boots"), Found(obj=floor))
        self.assertEqual(self.char1.search_for("worn leather boots"), Found(obj=worn))

    def test_the_full_name_wins_over_prefer(self):
        for _ in range(3):
            self.carried("eye")
        floor = self.on_floor("Third Eye")
        result = self.char1.search_for("third eye", prefer=lambda obj: obj.location == self.char1)
        self.assertEqual(result, Found(obj=floor))

    def test_a_place_word_goes_in_front_of_the_full_name(self):
        for _ in range(3):
            self.carried("eye")
        mine = self.carried("Third Eye")
        floor = self.on_floor("Third Eye")
        self.assertEqual(self.char1.search_for("my third eye"), Found(obj=mine))
        self.assertEqual(self.char1.search_for("here third eye"), Found(obj=floor))

    def test_an_ordinal_goes_in_front_of_the_full_name(self):
        first = self.carried("Third Eye")
        second = self.carried("Third Eye")
        self.assertEqual(self.char1.search_for("first third eye"), Found(obj=first))
        self.assertEqual(self.char1.search_for("second third eye"), Found(obj=second))

    def test_the_full_name_is_found_among_given_candidates(self):
        inside = self.on_floor("Third Eye")
        self.carried("Third Eye")
        result = self.char1.search_for("third eye", candidates=[inside, self.obj1])
        self.assertEqual(result, Found(obj=inside))

    def test_things_of_the_full_name_stack(self):
        eyes = [self.carried("Third Eye"), self.carried("Third Eye")]
        result = self.char1.search_for("third eye", stacked=5)
        self.assertEqual(result, Found(obj=eyes[0], stack=eyes))

    def test_a_global_search_reads_the_full_name(self):
        self.room2.key = "Second Street"
        result = self.char1.search_for("second street", global_search=True)
        self.assertEqual(result, Found(obj=self.room2))

    # what counts as before

    def test_an_ordinal_picks_as_before(self):
        military = self.carried("military knife")
        kitchen = self.carried("kitchen knife")
        self.assertEqual(self.char1.search_for("first knife"), Found(obj=military))
        for typed in (
            "second knife",
            "other knife",
            "last knife",
            "2nd knife",
            "2-knife",
            "2 knife",
            "my second knife",
        ):
            with self.subTest(typed=typed):
                self.assertEqual(self.char1.search_for(typed), Found(obj=kitchen))
        self.assertIsInstance(self.char1.search_for("third knife"), NotFound)

    def test_a_place_word_narrows_as_before(self):
        mine = self.carried("knife")
        floor = self.on_floor("knife")
        self.assertEqual(self.char1.search_for("my knife"), Found(obj=mine))
        self.assertEqual(self.char1.search_for("here knife"), Found(obj=floor))
        self.assertIsInstance(self.char1.search_for("worn knife"), NotFound)

    def test_an_ordinal_wins_over_part_of_a_name(self):
        self.carried("second hand coat")
        bag = self.carried("leather hand bag")
        self.assertEqual(self.char1.search_for("second hand"), Found(obj=bag))

    def test_a_thing_the_searcher_cannot_see_does_not_take_the_name(self):
        eyes = [self.on_floor("eye") for _ in range(3)]
        hidden = self.on_floor("Third Eye")
        perception.set_visibility_filter(lambda searcher, obj: obj is not hidden)
        self.addCleanup(perception.set_visibility_filter, None)
        self.assertEqual(self.char1.search_for("third eye"), Found(obj=eyes[2]))

    def test_a_thing_that_fails_the_other_filters_does_not_take_the_name(self):
        eyes = [self.on_floor("eye") for _ in range(3)]
        named = self.on_floor("Third Eye")
        with patch.object(named, "access", return_value=False):
            self.assertEqual(self.char1.search_for("third eye"), Found(obj=eyes[2]))
        for eye in eyes:
            eye.tags.add("glass")
        self.assertEqual(self.char1.search_for("third eye", tags=[("glass",)]), Found(obj=eyes[2]))

    def test_an_attribute_search_reads_its_words_as_before(self):
        self.on_floor("eye")
        second = self.on_floor("eye")
        result = self.char1.search_for("second eye", attribute_name="key")
        self.assertEqual(result, Found(obj=second))

    # part of a name

    def test_part_of_the_name_is_found_when_nothing_is_picked(self):
        coat = self.carried("second hand coat")
        boots = self.on_floor("worn leather boots")
        hat = self.on_floor("The Last Hat")
        for typed, thing in (
            ("second hand", coat),
            ("second coat", coat),
            ("my second coat", coat),
            ("worn boots", boots),
            ("last hat", hat),
        ):
            with self.subTest(typed=typed):
                self.assertEqual(self.char1.search_for(typed), Found(obj=thing))

    def test_the_number_or_place_must_be_a_word_of_the_name(self):
        self.carried("30-round magazine")
        self.on_floor("mythic knife")
        for typed in ("3 magazine", "second magazine", "my knife", "worn knife"):
            with self.subTest(typed=typed):
                self.assertIsInstance(self.char1.search_for(typed), NotFound)

    def test_an_exact_search_takes_no_part_of_a_name(self):
        self.carried("second hand coat")
        self.assertIsInstance(self.char1.search_for("second hand", exact=True), NotFound)

    # the which-one prompt

    def test_the_prompt_keeps_the_full_name_whole(self):
        for name in ("Third Eye", "Worn Boots"):
            with self.subTest(name=name):
                self.on_floor(name)
                self.on_floor(name)
                typed = name.lower()
                self.assertRowsPick(typed, [f"first {typed}", f"other {typed}"])

    def test_the_prompt_keeps_a_place_word_in_front_of_the_full_name(self):
        self.carried("Third Eye")
        self.carried("Third Eye")
        self.on_floor("Third Eye")
        self.assertRowsPick("my third eye", ["my first third eye", "my other third eye"])

    def test_the_prompt_keeps_part_of_a_name_whole(self):
        for names, typed in (
            (("worn leather jacket", "worn denim jacket"), "worn jacket"),
            (("third hand coat", "third hand boots"), "third hand"),
        ):
            with self.subTest(typed=typed):
                for name in names:
                    self.on_floor(name)
                self.assertRowsPick(typed, [f"first {typed}", f"other {typed}"])

    def test_the_prompt_cuts_a_place_word_that_was_read_as_one(self):
        for name in ("worn leather jacket", "worn denim jacket"):
            self.carried(name).db.worn = True
        self.on_floor("worn wool jacket")
        self.assertRowsPick("worn jacket", ["worn first jacket", "worn other jacket"])

    def test_a_row_never_says_the_full_name_of_another_thing(self):
        self.on_floor("glass eye")
        self.on_floor("Third Eye")
        self.on_floor("cat's eye")
        self.on_floor("needle's eye")
        self.assertRowsPick("eye", ["first eye", "second eye", "3rd eye", "last eye"])

    def test_a_row_can_say_the_full_name_of_its_own_thing(self):
        self.on_floor("glass eye")
        self.on_floor("cat's eye")
        self.on_floor("Third Eye")
        self.on_floor("needle's eye")
        self.assertRowsPick("eye", ["first eye", "second eye", "third eye", "last eye"])
