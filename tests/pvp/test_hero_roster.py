"""Hero's Light audit of fixed status probabilities. Dynamic cases stay open."""

import unittest
from unittest.mock import patch

from pvp import Battle, attack_rules, terms
from pvp.session import Match
from pvp.soul_group_d_middle import _LOW_CHANCE_11, _NO_LOW_CHANCE_11
from pvp.state import CURRENT_RULES, Cast
from tests.pvp import NEUTRAL
from tests.pvp.test_trial_session import record


class HeroRoster(unittest.TestCase):
    def test_new_fixed_low_chance_counts_once(self):
        for ally in (3434, 3584, 3766, 3797, 3806, 3816, 3840, 4521, 4663, 4972):
            with self.subTest(uid=ally):
                b = Battle([4800, ally, NEUTRAL, 2724, 5000, 4677], [NEUTRAL], experimental=True, rules_version=11)
                u = b.front(0)
                self.assertEqual((u.memory['英雄之耀'], u.hp, u.maxhp), (3, 481, 481))
                self.assertGreater(b.teams[0][1].hp, 0)
        self.assertFalse(_LOW_CHANCE_11 & _NO_LOW_CHANCE_11)

    def test_fixed_but_unrelated_chances_and_no_soul(self):
        for slot in (0, 1):
            roster = [NEUTRAL, 3033, 4677, 4622, 4797]
            roster.insert(slot, 4800)
            b = Battle(roster, [NEUTRAL], experimental=True)
            u = b.teams[0][slot]
            self.assertEqual((u.memory.get('英雄之耀'), u.hp), (5, 508))

    def test_unconfirmed_dynamic_probabilities_and_legacy_stay_open(self):
        for ally, version in ((4946, 11), (3406, 11), (4657, 11), (4716, 11), (3532, 11), (3033, 10)):
            b = Battle([4800, ally, 5000], [NEUTRAL], experimental=True, rules_version=version)
            self.assertNotIn('英雄之耀', b.front(0).memory)
            self.assertTrue(any('特性分类待核' in line for line in b.log))


# Exercise the candidate on its own until the engine enables rule 14.
@patch('pvp.engine.CURRENT_RULES', max(CURRENT_RULES, 14))
class HeroExpansion(unittest.TestCase):
    @staticmethod
    def battle(version, *allies):
        # Two known positive marks make a third ally cross the zero-PP threshold.
        team = [4800, dict(uid=3711, soul=2072), 5000, *allies]
        return Battle(team, [dict(uid=2724, panel={'hp': 6000})], experimental=True,
                      seed=17, rules_version=version)

    def test_all_expansion_marks_by_equipped_owner_across_versions(self):
        # Pin the rule-13 groups and the 4c7b35c4 review independently of
        # the runtime classification sets. None means the opening was skipped.
        changes = {}
        for key, row in terms.expansion()['pets'].items():
            uid = int(key)
            for sid in row['souls']:
                with self.subTest(uid=uid, soul=sid):
                    layers = []
                    for version in (13, 14):
                        b = self.battle(version, dict(uid=uid, soul=sid))
                        self.assertEqual(b.teams[0][-1].soul, sid)
                        value = b.front(0).memory.get('英雄之耀')
                        self.assertEqual(any('跳过英雄之耀' in line for line in b.opening), value is None)
                        layers.append(value)
                    changes.setdefault(tuple(layers), set()).add((uid, sid))
        self.assertEqual({k: len(v) for k, v in changes.items()},
                         {(3, 3): 107, (1, 1): 10, (None, 3): 23, (None, 1): 3, (None, None): 3})
        self.assertEqual({sid for _, sid in changes[1, 1]},
                         {750, 885, 1081, 1091, 1113, 1733, 1867, 1936, 1952, 2173})
        self.assertEqual(changes[None, 1], {(3766, 1045), (3797, 1073), (4147, 1376)})
        self.assertEqual(changes[None, 3], {
            (3156, 497), (3396, 709), (3506, 819), (3592, 886), (3623, 917),
            (3631, 920), (3670, 956), (3716, 993), (3932, 1197), (3983, 1245),
            (4184, 1408), (4246, 1466), (4332, 1558), (4333, 1559), (4361, 1586),
            (4525, 1739), (4589, 1797), (4887, 2074), (4915, 2100),
            (3564, 864), (3705, 984), (3763, 1043), (4657, 1859),
        })
        self.assertEqual(changes[None, None], {(4001, 1257), (4716, 1920), (4938, 2133)})

    def test_mixed_party_and_same_owner_alternate_marks_at_three_layers(self):
        # 497 gives one layer. The two marks of 4147 contribute opposite signs.
        for sid, layers, hp in ((1376, 2, 468), (2110, 4, 495)):
            b = self.battle(14, dict(uid=3156, soul=497), dict(uid=4147, soul=sid))
            u = b.front(0)
            self.assertEqual((u.memory['英雄之耀'], u.hp, u.maxhp), (layers, hp, hp))
            self.assertEqual(b.priority(0, 38086), 3 + int(layers >= 3))
        for ally, layers in ((dict(uid=3564, soul=864), 3), (4001, None), (4716, None), (4938, None)):
            b = self.battle(14, dict(uid=3156, soul=497), dict(uid=4147, soul=1376), ally)
            self.assertEqual(b.front(0).memory.get('英雄之耀'), layers)
            self.assertEqual(b.front(0).maxhp, 441 if layers is None else 481)
            self.assertEqual(b.priority(0, 38086), 3 if layers is None else 4)
            b.front(0).pp[38086] = 0
            self.assertEqual(38086 in b.actions(0), layers == 3)

    def test_shared_eid_keeps_both_signatures_and_the_old_opening(self):
        for sid, args in ((864, [60, 1, 40, 2, 1]), (912, [70, 1, 40, 2, 1, 1])):
            self.assertEqual(terms.references()['souls'][str(sid)], [1151, args])
            for version in (13, 14):
                b = self.battle(version, dict(uid=3564, soul=sid))
                available = sid == 912 or version >= 14
                self.assertEqual(b.front(0).memory.get('英雄之耀'), 3 if available else None)
                b.front(0).pp[38086] = 0
                self.assertEqual(38086 in b.actions(0), available)

    def test_random_selection_and_blade_triggers_do_not_scale_the_status_roll(self):
        for ally, chance in (
            (dict(uid=3705, soul=984), .6),
            (dict(uid=4657, moves=[37429, 37430, 28765, 28766, 37432]), 1),
            (dict(uid=4657, moves=[28764, 37430, 28765, 28766, 38296]), None),
        ):
            with self.subTest(ally=ally):
                b = self.battle(14, ally)
                hero = b.front(0)
                self.assertEqual(hero.memory.get('英雄之耀'), 3)
                b.switch(0, 3)
                u, v = b.front(0), b.front(1)
                u.shield = 100
                # Select fear for 984. For 1859, 0.8 passes the sun gate,
                # but fails the moon gate even with the upgraded fifth.
                mid = 32488 if u.soul == 984 else 37430
                with patch.object(b.rng, 'randrange', return_value=2), patch.object(
                        b.rng, 'random', return_value=.8), patch.object(b, 'inflict') as inflict:
                    b.trigger('use', u, Cast(u, v, u.skills[mid], False))
                if chance is None:
                    inflict.assert_not_called()
                else:
                    inflict.assert_called_once_with(u, v, '害怕' if u.soul == 984 else '焚烬', chance=chance)
                self.assertEqual(hero.memory['英雄之耀'], 3)

    def test_mirrored_reflection_has_no_second_probability_roll(self):
        ally = dict(uid=3763, soul=1043)
        b = Battle([ally, 4800], [ally, 4800], experimental=True, seed=17, rules_version=14)
        u, v = b.front(0), b.front(1)
        for side in (0, 1):
            self.assertEqual(b.teams[side][1].memory.get('英雄之耀'), 1)
        v.hp -= 1
        b.trigger('battle_end', u)
        u.hp -= 2
        b.trigger('battle_end', v)
        self.assertTrue(u.value('弹控') and v.value('弹控'))
        with patch.object(b, 'inflict', wraps=b.inflict) as inflict:
            self.assertFalse(b.inflict(v, u, '麻痹'))
        self.assertEqual(inflict.call_count, 2)
        self.assertTrue(inflict.call_args.kwargs['reflected'])
        self.assertEqual(inflict.call_args.kwargs.get('chance', 1), 1)
        self.assertFalse(u.status or v.status)

    def test_rule_14_unlocks_only_the_three_inherent_moves_at_zero_pp(self):
        for mid in (38086, 29149, 29150):
            for version in (13, 14):
                with self.subTest(mid=mid, rules=version):
                    b = self.battle(version, dict(uid=3156, soul=497))
                    u = b.front(0)
                    u.pp[mid] = u.pp[38088] = 0
                    self.assertNotIn(38088, b.actions(0))
                    if version == 13:
                        self.assertNotIn(mid, b.actions(0))
                        with self.assertRaisesRegex(ValueError, '非法选择'):
                            b.step(mid, 17226)
                    else:
                        self.assertIn(mid, b.actions(0))
                        b.step(mid, 17226)
                        self.assertEqual(u.last_move, mid)


@patch('pvp.engine.CURRENT_RULES', max(CURRENT_RULES, 14))
class WuzhuDefense(unittest.TestCase):
    def test_opener_and_fifth_use_the_projected_defense_before_clearing_boosts(self):
        owner = dict(uid=4800, panel={'hp': 6000, 'spe': 600})
        foe = dict(uid=3716, soul=1769, panel={'hp': 6000, 'spe': 100, 'def': 240})
        for version in (13, 14):
            for mid, old_defense in ((38086, 480), (38088, 240)):
                with self.subTest(version=version, mid=mid):
                    game = Match([owner, 5000, 4677, 3033], [foe], experimental=True,
                                 rules_version=version, seed=17)
                    game.play(29150, 28456)
                    target = game.battle.front(1)
                    self.assertEqual(target.stages['def'], 2)
                    self.assertEqual(target.effects['武诛'].stop - target.turn, 2)
                    game.play(mid, 28456)
                    trace = game.steps[-1]['trace']
                    packet, = (e for e in trace['events'] if e['skill'] == mid and e['kind'] == '攻击')
                    self.assertEqual(packet['crit'], mid == 38088)
                    self.assertEqual(packet['formula']['defense'], 120 if version == 14 else old_defense)
                    self.assertFalse(target.value('武诛'))
                    self.assertFalse(any(r.get('review') for r in trace['rules']))
                    replay = Match.replay(record(game), experimental=True)
                    self.assertEqual(game.battle.snapshot(), replay.battle.snapshot())
                    self.assertEqual(game.battle.rng.getstate(), replay.battle.rng.getstate())

    def test_special_multi_hit_projects_each_segment_but_not_another_cast(self):
        owner = dict(uid=4800, moves=(38100, 29149, 29150, 38086), panel={'hp': 6000})
        foe = dict(uid=2724, panel={'hp': 6000, 'spd': 240})
        b = Battle([owner, 5000], [foe], experimental=True, rules_version=14, seed=1, audit=True)
        b.start()
        u, v = b.front(0), b.front(1)
        v.stages['spd'] = 2
        c = b.execute(u, 38100, False)
        packets = [e for e in b.ledger.report(b)['events'] if e['kind'] == '攻击']
        self.assertGreater(c.hits, 1)
        self.assertEqual([p['formula']['defense'] for p in packets], [120] * c.hits)
        self.assertEqual(v.stages['spd'], 2)
        self.assertFalse(v.value('武诛'))
        extra = Cast(u, v, u.skills[38100], False, bonus=True)
        self.assertEqual(attack_rules.stats(extra, 'spa', 'spd', rules_version=14)[1], 480)

    def test_no_mark_ignores_boost_and_neither_branch_reverses_a_drop(self):
        for marked, stage, defense in ((False, 2, 240), (False, -2, 120), (True, -2, 120)):
            with self.subTest(marked=marked, stage=stage):
                foe = dict(uid=2724, panel={'hp': 6000, 'def': 240})
                b = Battle([4800, 5000] if marked else [4800], [foe], experimental=True,
                           rules_version=14, seed=17, audit=True)
                b.start()
                u, v = b.front(0), b.front(1)
                self.assertEqual(bool(v.value('武诛')), marked)
                v.stages['def'] = stage
                c = b.execute(u, 38088, False)
                self.assertFalse(c.crit)
                self.assertEqual(c._formula['defense'], defense)
                self.assertEqual(v.stages['def'], stage)
