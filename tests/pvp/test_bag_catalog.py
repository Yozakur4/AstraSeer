"""Offline bag choices and the boundary between fixed stats and battle effects."""
import unittest
from collections import Counter

from pvp import bag_catalog, equipment


class BagCatalog(unittest.TestCase):
    def test_records_are_standalone_and_zero_is_reserved_for_unequipped(self):
        for fetch in (bag_catalog.marks, bag_catalog.eyes, bag_catalog.suits, bag_catalog.titles):
            with self.subTest(group=fetch.__name__):
                choices = fetch()
                self.assertIsInstance(choices, dict)
                for item_id, item in choices.items():
                    self.assertIs(type(item_id), int)
                    self.assertGreater(item_id, 0)
                    self.assertTrue(item['name'].strip())
                    self.assertTrue(item['note'].strip())
                    self.assertEqual(set(item['stats']), set(equipment.STATS))
                    for value in item['stats'].values():
                        self.assertIs(type(value), int)
                        self.assertGreaterEqual(value, 0)
                first = next(iter(choices))
                choices[first]['name'] = ''
                choices[first]['stats']['hp'] = -1
                choices.pop(next(reversed(choices)))
                fresh = fetch()
                self.assertEqual(len(fresh), len(choices) + 1)
                self.assertTrue(fresh[first]['name'])
                self.assertGreaterEqual(fresh[first]['stats']['hp'], 0)

    def test_four_groups_keep_the_actual_equip_series(self):
        rows = bag_catalog.marks()
        groups = (
            ('综合 280', '铠甲勇士系列', range(42717, 42725), {280: 8}),
            ('综合 255 / 体力 265', '露希欧之梦系列', range(42578, 42586), {255: 6, 265: 2}),
            ('圣战升级版', '巅峰圣战系列', range(42625, 42631), {240: 6}),
            ('V8 升级版', 'V8系列', range(42631, 42635), {235: 4}),
        )
        self.assertEqual(len(rows), 26)
        for group, series, ids, totals in groups:
            with self.subTest(group=group):
                selected = {i for i, m in rows.items() if m['group'] == group}
                self.assertEqual(selected, set(ids))
                self.assertEqual({rows[i]['series'] for i in selected}, {series})
                self.assertEqual(Counter(sum(rows[i]['stats'].values()) for i in selected), totals)
                self.assertTrue(all(rows[i]['owners'] == [] for i in selected))
                for i in selected:
                    m = rows[i]
                    self.assertIn('物攻' if m['stats']['atk'] else '特攻', m['note'])
                    self.assertIn(str(sum(m['stats'].values())), m['note'])
        rows[42717]['owners'].append(4930)
        self.assertEqual(bag_catalog.marks()[42717]['owners'], [])

    def test_level_five_includes_unlocked_bonus_once_and_keeps_both_hp_models(self):
        rows = bag_catalog.marks()
        self.assertEqual(rows[42578]['name'], '记忆之证·雷伊')
        self.assertEqual(rows[42578]['stats'],
                         {'atk': 60, 'spa': 0, 'def': 33, 'spd': 33, 'spe': 43, 'hp': 86})
        self.assertEqual({i for i, m in rows.items() if '隐藏' in m['note']}, set(range(42578, 42586)))
        for key, offense in ((42582, 'atk'), (42583, 'spa')):
            self.assertEqual(rows[key]['stats'][offense], 43)
            self.assertEqual(rows[key]['stats']['hp'], 134)
        # The two armor HP models are not simple physical/special mirrors.
        self.assertEqual(rows[42723]['stats'],
                         {'atk': 0, 'spa': 47, 'def': 32, 'spd': 32, 'spe': 34, 'hp': 135})
        self.assertEqual(rows[42724]['stats'],
                         {'atk': 46, 'spa': 0, 'def': 33, 'spd': 33, 'spe': 33, 'hp': 135})

    def test_upgrades_exclude_base_items_aliases_and_other_generations(self):
        rows = bag_catalog.marks()
        self.assertEqual(rows[42630]['name'], '圣战之巅α[Ⅰ]')
        self.assertEqual(rows[42630]['stats'],
                         {'atk': 49, 'spa': 0, 'def': 30, 'spd': 30, 'spe': 41, 'hp': 90})
        self.assertEqual(rows[42634]['name'], 'V8-04[Ⅰ]')
        self.assertEqual(rows[42634]['stats'],
                         {'atk': 0, 'spa': 64, 'def': 27, 'spd': 27, 'spe': 35, 'hp': 82})
        for key in (41112, 41329, 42310, 42240, 42368, 42501, 42636, 42691, 42714,
                    42716, 42725, 42742, 45070):
            self.assertNotIn(key, rows)

    def test_eyes_use_only_pet_flat_stats(self):
        eyes = bag_catalog.eyes()
        self.assertEqual(set(eyes), {1300698, 1300715, 1300773, 1300838, 1300874, 1300895,
                                    1300954, 1300994, 1301039, 1301040, 1301041})
        self.assertEqual(eyes[1300874]['stats'],
                         {'atk': 0, 'spa': 0, 'def': 25, 'spd': 25, 'spe': 15, 'hp': 0})
        self.assertEqual(eyes[1301039]['stats']['spa'], 30)
        self.assertEqual(eyes[1301040]['stats']['hp'], 40)
        self.assertEqual(eyes[1301041]['name'], '漫游者-S')
        self.assertEqual(eyes[1301041]['stats']['spe'], 20)
        self.assertEqual(sum(eyes[1301041]['stats'].values()), 20)
        # Avatar PK numbers, dodge, accuracy and a suit component aren't pet stats.
        for item_id in (100087, 1300871, 1300872, 1300769):
            self.assertNotIn(item_id, eyes)

    def test_joint_equipment_ids_and_percentage_order(self):
        suits, titles = bag_catalog.suits(), bag_catalog.titles()
        self.assertEqual(set(suits), {365, 387, 429, 446, 447, 462, 476})
        self.assertEqual(set(titles), {236, 272, 300, 493, 494, 564, 572, 591})
        for source, items in ((equipment.SUITS, suits), (equipment.TITLES, titles)):
            for item_id, row in items.items():
                self.assertEqual(row['stats'], dict(zip(equipment.STATS, source[item_id])))
        self.assertEqual(sum(suits[387]['stats'].values()), 0)
        self.assertIn('10%', suits[387]['note'])
        self.assertIn('目镜', suits[387]['note'])
        self.assertEqual(titles[494]['name'], '星光之旅')
        self.assertEqual(suits[446]['stats']['hp'], 65)
        base = dict.fromkeys(equipment.STATS, 100)
        self.assertEqual(equipment.panel(base, 387, 494)['atk'], 143)
