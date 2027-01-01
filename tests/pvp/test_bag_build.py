"""Backpack builds use the same pre-soul panel for both text referees."""
from copy import deepcopy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pvp import bag_build, catalog, equipment
from pvp.session import Match
from pvp.state import Unit


def mark(series, stats, *owners):
    return dict(name='测试刻印', note='', series=series, stats=stats, owners=list(owners))


class BagBuild(unittest.TestCase):
    def setUp(self):
        # Supply only the public interface so the engine branch can run independently.
        self.rows = {
            10001: mark('攻击', {'atk': 5}),
            10002: mark('攻击', {'atk': 10}),
            10003: mark('攻击', {'atk': 15}),
            42733: mark('专属', {'atk': 55, 'def': 25, 'spd': 25, 'spe': 40, 'hp': 95}, 4950),
            50001: mark('另一系列', {'hp': 1}, 4950, 3432),
            50002: mark('攻速', {'spa': 17, 'spe': 9}),
        }
        self.eyes = {
            1301039: dict(name='漫游者-AS', stats={'atk': 30, 'spa': 30, 'spe': 15}, note=''),
            1301040: dict(name='漫游者-AH', stats={'atk': 30, 'spa': 30, 'hp': 40}, note=''),
            1301041: dict(name='漫游者-S', stats={'spe': 20}, note=''),
        }
        source = SimpleNamespace(marks=lambda: self.rows, eyes=lambda: self.eyes)
        stub = patch.object(bag_build, '_catalog', return_value=source)
        stub.start()
        self.addCleanup(stub.stop)
        self.member = dict(key='a-1', uid=4950, label='首发', iv=27, marks=[10001, 10001, 42733],
                           effort={'atk': 255, 'def': 3, 'spe': 248, 'hp': 4})
        self.gear = dict(suit=447, title=494, eye=1301041)

    def test_aggregate_marks_eye_and_effort_before_team_gear(self):
        # 255//4 = 63, 248//4 = 62, and the eye adds 20 speed before gear.
        raw = {'atk': 300, 'spa': 172, 'def': 297, 'spd': 297, 'spe': 434, 'hp': 593}
        expected = {'atk': 330, 'spa': 202, 'def': 327, 'spd': 327, 'spe': 519, 'hp': 693}
        spec = bag_build.compile_member(self.member, self.gear)
        self.assertEqual(spec['uid'], 4950)
        self.assertEqual(spec['iv'], 27)
        self.assertEqual(spec['panel'], raw)
        self.assertFalse(spec.keys() & {'key', 'label', 'marks', 'gear', 'equipment', 'eye', 'suit', 'title'})
        self.assertEqual(bag_build.preview(self.member, self.gear), expected)
        side = dict(suit=447, title=494)
        self.assertEqual(Unit(side=0, slot=0, equipment=side, **spec).base, expected)
        game = Match([spec], [4950], equipment=[side, {}])
        self.assertEqual(game.battle.front(0).base, expected)
        self.assertEqual(game.battle.front(1).base, catalog.stats(4950))

    def test_defaults_advance_and_pool_boundaries(self):
        pet = dict(key='standard', uid=3432, effort={}, marks=[])
        self.assertEqual(bag_build.preview(pet, {}, experimental=False),
                         {'atk': 322, 'spa': 196, 'def': 284, 'spd': 284, 'spe': 314, 'hp': 501})
        self.assertEqual(bag_build.preview(pet, {}), bag_build.preview(dict(pet, iv=31), dict.fromkeys(self.gear, 0)))
        self.assertEqual(bag_build.preview(dict(pet, iv=0), {})['hp'], 470)
        self.assertEqual(bag_build.preview(dict(pet, uid=2724), {})['hp'], 405)
        with self.assertRaises(ValueError):
            bag_build.compile_member(dict(pet, uid=2724), {}, experimental=False)
        with self.assertRaises(ValueError):
            bag_build.preview(dict(pet, uid=12), {})

    def test_no_input_aliases_or_cross_member_carryover(self):
        snapshot = deepcopy((self.member, self.gear, self.rows, self.eyes))
        spec = bag_build.compile_member(self.member, self.gear)
        self.assertEqual(json.loads(json.dumps(spec)), spec)
        spec['panel']['hp'] = 1
        spec.get('effort', {}).clear()
        preview = bag_build.preview(self.member, self.gear)
        preview['atk'] = 1
        self.assertEqual((self.member, self.gear, self.rows, self.eyes), snapshot)
        self.assertEqual(bag_build.preview(self.member, self.gear)['atk'], 330)
        other = dict(self.member, key='a-2', marks=[], effort={}, iv=31)
        self.assertEqual(bag_build.preview(other, {}), catalog.stats(4950))

    def test_different_series_and_multiple_permitted_owners(self):
        for uid in (3432, 4950):
            pet = dict(key='mixed', uid=uid, marks=[10001, 10002, 50001])
            base = catalog.stats(uid)
            self.assertEqual(bag_build.preview(pet, {}), dict(base, atk=base['atk'] + 15, hp=base['hp'] + 1))

    def test_display_category_neither_merges_nor_splits_series(self):
        for code in (10001, 10002, 50002):
            self.rows[code]['group'] = '280'
        self.rows[10003]['group'] = '255'
        mixed = dict(key='mixed', uid=4950, marks=[10001, 10002, 50002])
        base = catalog.stats(4950)
        self.assertEqual(bag_build.preview(mixed, {}), dict(base, atk=191, spa=193, spe=325))
        self.invalid(dict(mixed, marks=[10001, 10002, 10003]), {})
        # A saved selection outside the current catalog must not reuse old stats.
        del self.rows[50002]
        self.invalid(mixed, {})

    def test_full_level_values_from_the_four_selected_series(self):
        # SeerAPI 4c7b35c4. The catalog has already included 42578's hidden 45.
        for code, series, values in (
            (42718, '铠甲勇士', (60, 0, 41, 41, 45, 93)),
            (42578, '记忆之证', (60, 0, 33, 33, 43, 86)),
            (42625, '圣战', (0, 32, 44, 44, 28, 92)),
            (42631, 'V8', (50, 0, 29, 29, 41, 86)),
        ):
            self.rows[code] = mark(series, dict(zip(equipment.STATS, values)))
        pet = dict(key='main', uid=4950, marks=[42718, 42578, 42631])
        self.assertEqual(bag_build.compile_member(pet, self.gear)['panel'],
                         {'atk': 346, 'spa': 176, 'def': 379, 'spd': 379, 'spe': 465, 'hp': 766})
        self.assertEqual(bag_build.preview(pet, self.gear),
                         {'atk': 376, 'spa': 206, 'def': 409, 'spd': 409, 'spe': 550, 'hp': 866})
        pet['marks'][2] = 42625
        self.assertEqual(bag_build.preview(pet, self.gear),
                         {'atk': 326, 'spa': 238, 'def': 424, 'spd': 424, 'spe': 537, 'hp': 872})

    def test_ordinary_build_preserves_both_rosters(self):
        for experimental in (False, True):
            for uid in catalog.data(experimental=experimental):
                with self.subTest(uid=uid, experimental=experimental):
                    member = dict(key='ordinary', uid=uid, effort={'spe': 254}, marks=[50002])
                    side = dict(suit=447, title=494)
                    spec = bag_build.compile_member(member, self.gear, experimental=experimental)
                    raw = catalog.stats(uid, experimental=experimental, effort={'spe': 254},
                                        extra={'spa': 17, 'spe': 29})
                    self.assertEqual(spec['panel'], raw)
                    Unit(side=0, slot=0, equipment=side, experimental=experimental, **spec)
                    self.assertEqual(bag_build.preview(member, self.gear, experimental=experimental),
                                     equipment.panel(raw, **side))

    def test_special_panel_is_not_replaced_by_a_manual_override(self):
        pet = dict(key='special', uid=4661, marks=[50002], iv=0, effort={'hp': 252})
        for gear in ({}, dict(suit=387, title=494)):
            with self.subTest(gear=gear):
                spec = bag_build.compile_member(pet, gear)
                pre = bag_build.preview(pet, gear)
                self.assertEqual(pre, equipment.panel(
                    {'atk': 5, 'def': 5, 'spa': 22, 'spd': 5, 'spe': 14, 'hp': 173},
                    gear.get('suit', 0), gear.get('title', 0)))
                unit = Unit(side=0, slot=0, equipment=gear, **spec)
                self.assertEqual(set(unit.base.values()), {sum(pre.values()) // 2})

    def test_preview_does_not_run_opening_or_count_team_gear_twice(self):
        member = dict(key='high', uid=4800, marks=[10001])
        self.assertEqual(bag_build.preview(member, dict(suit=447, title=494)),
                         {'atk': 321, 'spa': 226, 'def': 286, 'spd': 286, 'spe': 371, 'hp': 541})
        for suit in [0, *equipment.SUITS]:
            for title in [0, *equipment.TITLES]:
                side = dict(suit=suit, title=title)
                eye = 0 if suit == 387 else 1301041
                gear = dict(side, eye=eye)
                spec = bag_build.compile_member(self.member, gear)
                self.assertEqual(spec['panel'], bag_build.compile_member(self.member, {'eye': eye})['panel'])
                self.assertEqual(bag_build.preview(self.member, gear),
                                 Unit(side=1, slot=0, equipment=side, **spec).base)

    def test_corrosion_mask_occupies_eye_slot_without_losing_title_bonus(self):
        for eye in self.eyes:
            for fn in (bag_build.compile_member, bag_build.preview):
                with self.subTest(eye=eye, func=fn.__name__), self.assertRaisesRegex(ValueError, '腐蚀者.*目镜'):
                    fn(self.member, dict(suit=387, eye=eye))
        # Add 30 before the suit's 10% attack increase. 202 * 1.1 rounds down.
        self.assertEqual(bag_build.preview(self.member, dict(suit=387, title=494, eye=0)),
                         {'atk': 363, 'spa': 222, 'def': 327, 'spd': 327, 'spe': 439, 'hp': 633})

    def test_eye_flat_stats_apply_once_to_all_other_suits(self):
        for suit in (0, 365, 429, 446, 447, 462, 476):
            base = bag_build.preview(self.member, {'suit': suit})
            for eye, row in self.eyes.items():
                result = bag_build.preview(self.member, dict(suit=suit, eye=eye))
                self.assertEqual(result, {k: v + row['stats'].get(k, 0) for k, v in base.items()})

    def test_deferred_eye_allows_switching_the_team_eye_without_rebuilding_members(self):
        plain = bag_build.compile_member(self.member, dict(self.gear, eye=0))
        for eye, row in self.eyes.items():
            gear = dict(self.gear, eye=eye)
            deferred = bag_build.compile_member(self.member, gear, bake_eye=False)
            self.assertEqual(deferred, plain)
            baked = bag_build.compile_member(self.member, gear, bake_eye=True)
            self.assertEqual(baked, bag_build.compile_member(self.member, gear))
            fixed = {k: n + row['stats'].get(k, 0) for k, n in deferred['panel'].items()}
            self.assertEqual(baked['panel'], fixed)
            self.assertEqual(bag_build.preview(self.member, gear), equipment.panel(fixed, 447, 494))
            with self.assertRaisesRegex(ValueError, '腐蚀者.*目镜'):
                bag_build.compile_member(self.member, dict(gear, suit=387), bake_eye=False)
        for eye in (False, '1301041', -1, 999999):
            with self.assertRaises(ValueError):
                bag_build.compile_member(self.member, {'eye': eye}, bake_eye=False)
        for flag in (1, 0, None, 'false'):
            with self.assertRaises(ValueError):
                bag_build.compile_member(self.member, self.gear, bake_eye=flag)

    def invalid(self, member, gear):
        for fn in (bag_build.compile_member, bag_build.preview):
            with self.subTest(fn=fn.__name__, member=member, gear=gear), self.assertRaises(ValueError):
                fn(member, gear)

    def test_rejects_old_panels_unknown_options_and_non_json_inputs(self):
        for value in (None, [], '4950', 4950, {}, {'uid': True}, {'uid': 4950.0}):
            self.invalid(value, {})
        for key, bad in (
            ('uid', [0, -1, 999999, 4950.0, '4950', None, [], False]),
            ('iv', [-1, 32, True, 30.5, '31', None]),
            ('key', [1, '', '  ', None]), ('label', [False, 9, None]),
            ('panel', [{}, {'hp': 99999}, None]), ('extra', [{'atk': 10}]),
            ('soul', [976]), ('equipment', [{}]), ('advanced', [False]),
        ):
            for value in bad:
                self.invalid({**self.member, key: value}, {})
        for bad in (0, 1, None, 'true'):
            with self.assertRaises(ValueError):
                bag_build.preview(self.member, {}, experimental=bad)

    def test_single_and_total_effort_limits_are_strict(self):
        pet = dict(key='a', uid=4950, effort={'atk': 255, 'spa': 255})
        self.assertEqual(bag_build.preview(pet, {})['atk'], 239)
        for value in (None, [], 0, '', {'spe': -1}, {'atk': 256}, {'spa': True}, {'def': 3.5},
                      {'hp': '1'}, {'acc': 1}, {'atk': 255, 'spa': 255, 'hp': 1}):
            self.invalid(dict(pet, effort=value), {})

    def test_mark_ownership_series_slot_count_and_ids(self):
        for value in (None, 10001, (10001,), {}, [None], [True], [0], [-1], [10001.0], ['10001'], [[]],
                      [999999], [10001, 10002, 10003], [10001] * 3,
                      [10001, 10002, 50001, 50002], [42733, 50001], [42733, 42733]):
            self.invalid(dict(self.member, marks=value), {})
        self.invalid(dict(self.member, uid=3432, marks=[42733]), {})

    def test_gear_ids_and_types_cannot_inject_stats(self):
        for gear in (None, [], 0, {'panel': {}}, {'extra': {}}, {'eyes': 1300773}):
            self.invalid(self.member, gear)
        for key, valid in self.gear.items():
            for value in (True, False, -1, 999999, None, float(valid), str(valid), []):
                self.invalid(self.member, {key: value})

    def test_bad_catalog_rows_never_create_invalid_referee_panels(self):
        for stats in ({'atk': True}, {'sp_atk': 1}, {'hp': -1000}, {'spe': 100000}, None):
            self.rows[10001]['stats'] = stats
            self.invalid(dict(self.member, marks=[10001]), {})
