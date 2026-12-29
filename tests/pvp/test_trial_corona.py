"""Rule 11. Conditional loadout interactions and signature checks."""

import unittest
from unittest.mock import patch

from pvp import Battle, registry, trial_effects
from pvp.session import Match
from pvp.state import CURRENT_RULES
from pvp.terms import references
from tests.pvp.test_trial_classic import paired, supported
from tests.pvp.test_trial_session import record
from tests.pvp.test_trial_watchers import cast
from tests.pvp.test_trial_spans import advance


class ConditionalAttacks(unittest.TestCase):
    def test_only_reviewed_signatures_expose_the_engine_query(self):
        for mid, eid in ((38273, 2273), (37860, 2273), (37989, 2313)):
            self.assertFalse(trial_effects.has(mid, eid, rules_version=13))
            self.assertTrue(trial_effects.has(mid, eid, rules_version=14))
        self.assertFalse(trial_effects.has(37860, 1445, rules_version=14))
        self.assertFalse(trial_effects.has(37989, 2240, rules_version=14))
        swapped = {'38273': [[2273, [100, 10]]], '37860': [[2273, [99, 30]]],
                   '37989': [[2313, [2]]], '34894': [[2313, [3]]]}
        self.addCleanup(trial_effects._plan.cache_clear)
        with patch.dict(references()['skills'], swapped):
            trial_effects._plan.cache_clear()
            for mid, rows in swapped.items():
                self.assertFalse(trial_effects.has(int(mid), rows[0][0], rules_version=14))

    @patch('pvp.engine.CURRENT_RULES', max(CURRENT_RULES, 14))
    def test_2273_adds_three_only_against_an_attack_before_the_hit_roll(self):
        for version in (13, 14):
            for uid, mid, args in ((4872, 38273, [99, 30]), (4745, 37860, [100, 10])):
                for against in (38461, 27495):
                    with self.subTest(version=version, mid=mid, against=against):
                        game = Match([dict(uid=uid, panel={'hp': 5000, 'spe': 100})],
                                     [dict(uid=4184, soul=1580, panel={'hp': 4000, 'spe': 900})],
                                     experimental=True, rules_version=version, seed=37)
                        b = game.battle
                        rng = b.rng.getstate()
                        attack = against == 38461
                        self.assertEqual(b.priority(0, mid), 3)
                        self.assertEqual(b.priority(0, mid, against=against), 6 if attack and version == 14 else 3)
                        self.assertEqual(b.rng.getstate(), rng)
                        game.play(mid, against)
                        self.assertEqual(b.initiative, (1, 0) if attack and version == 13 else (0, 1))
                        row, = [r for r in game.steps[0]['trace']['rules']
                                if r.get('seerapi') == [dict(effect_id=2273, args=args)]]
                        self.assertEqual(row['triggered'], attack)
                        replay = Match.replay(record(game), experimental=True)
                        self.assertEqual(replay.battle.snapshot(), b.snapshot())
                        self.assertEqual(replay.battle.rng.getstate(), b.rng.getstate())

    @patch('pvp.engine.CURRENT_RULES', max(CURRENT_RULES, 14))
    def test_2313_pierces_attack_immunity_and_drains_only_without_it(self):
        for version in (13, 14):
            for guard in ('无', '回合', '次数', '封攻'):
                with self.subTest(version=version, guard=guard):
                    b = Battle([dict(uid=4105, panel={'hp': 5000})],
                               [dict(uid=4184, soul=1580, panel={'hp': 3000})],
                               experimental=True, rules_version=version, audit=True, seed=37)
                    u, v = b.front(0), b.front(1)
                    b.start()
                    if guard == '回合':
                        v.give('免攻', 1, removable=False)
                    elif guard == '次数':
                        v.charges['免攻'] = 1
                    elif guard == '封攻':
                        u.give('封攻', 1)
                    c = b.execute(u, 37989, True)
                    protected = guard in ('回合', '次数')
                    invalid = guard == '封攻' or (version == 13 and protected)
                    self.assertEqual(c.invalid, invalid)
                    self.assertEqual(c.broke_guard, version == 14 and protected)
                    self.assertEqual(c.damage > 0, not invalid)
                    if guard == '次数':
                        self.assertEqual(v.charges['免攻'], int(version == 14))
                    losses = [e['loss'] for e in b.ledger.report(b)['events'] if e['kind'] == '百分比']
                    self.assertEqual(losses, [v.maxhp // 3] if guard == '无' else [])


class RosterClauses(unittest.TestCase):
    def test_singularities(self):
        b, c = paired(4450, 28167)
        u, v = c.user, c.target
        registry.opponent_use(b, cast(v, u))
        self.assertEqual(u.memory['未来奇点'], 1)
        self.assertNotIn(v.memory['解析技能'], b.actions(1))
        old = u.stage('spe')
        trial_effects.hit(b, c)
        self.assertEqual(u.memory['未来奇点'], 2)
        self.assertEqual(u.stage('spe') - old, 2)
        self.assertFalse(b.inflict(v, u, '烧伤'))
        self.assertEqual(u.memory['未来奇点'], 1)
        b.change(v, 1)
        v.give('必先', 2)
        self.assertFalse(b.inflict(v, u, '麻痹'))
        self.assertFalse(v.up or v.value('必先'))
        registry.leave(b, u, reason='主动')
        self.assertFalse(v.memory['解析技能'])

    def test_frost(self):
        b, c = paired(3886, 37809)
        u = c.user
        b.party[1]['肃霜之禁'] = 118
        trial_effects.prepare(b, c)
        self.assertEqual(c.hits, 110)
        b.change(u, 1)
        trial_effects.prepare(b, c)
        self.assertEqual(c.hits, 220)
        b, c = paired(3886, 37810)
        trial_effects.hit(b, c)
        self.assertGreater(b.party[1]['肃霜之禁'], 0)
        b, c = paired(3886, 37811)
        c.user.memory['寂杀之魄'] = 3
        trial_effects.prepare(b, c)
        self.assertTrue(c.ignore_shield and c.project_attack)

    def test_seasonal_fire_and_sun(self):
        b, c = paired(4627, 28674)
        u, v = c.user, c.target
        u.status['烧伤'], v.status['烧伤'] = b.turn + 3, b.turn + 2
        trial_effects.hit(b, c)
        self.assertNotIn('烧伤', u.status)
        self.assertNotIn('烧伤', v.status)
        self.assertEqual(b.party[0]['佑灵灼火'], 3)
        advance(b)
        self.assertEqual(u.value('增伤'), 1)
        b, c = paired(4219, 38042)
        c.user.charges.clear()
        trial_effects.hit(b, c)
        self.assertTrue(c.user.charges['灼阳之焰'])

    def test_lotus(self):
        b, c = paired(4872, 38274)
        u, v = c.user, c.target
        u.charges.clear()
        u.charges['怀生菩怜态'] = 1
        trial_effects.verdict(b, c, False)
        self.assertEqual(u.charges['百天浮世络'], 3)
        self.assertFalse(u.charges['怀生菩怜态'])
        self.assertTrue(v.value('封属'))

    def test_carry_2190_and_sole_enchant(self):
        b, c = paired(4001, 29245)
        self.assertTrue(supported(29245, 2190))
        self.assertFalse(supported(29245, 2190, 10))
        u, v = c.user, c.target
        strike = cast(v, u)
        strike.crit = True
        before = v.hp
        self.assertEqual(b.damage(v, u, 120, '攻击', cast=strike), 0)
        self.assertEqual(v.hp, before)

    def test_oscar_protections(self):
        b, c = paired(3425, 38525)
        u = c.user
        u.status['烧伤'] = u.turn + 3
        u.status['冻伤'] = u.turn + 2
        registry.trial_event(b, u, 'turn_end')
        self.assertFalse(u.status)
        advance(b)
        self.assertEqual(u.value('加护先制'), 2)

    def test_1889_invalid(self):
        b, c = paired(4450, 28166)
        v = c.target
        c.invalid = True
        before = v.hp
        trial_effects.used(b, c)
        self.assertEqual(before - v.hp, 400)
        self.assertIn('疲惫', v.status)

    def test_shield_and_charges(self):
        b, c = paired(4002, 27061)
        u, v = c.user, c.target
        v.shield = 423
        trial_effects.hit(b, c)
        self.assertEqual((u.shield, v.shield), (423 + 300, 0))  # 1754 also grants 300.
        b, c = paired(4002, 33984, panel={'hp': 900})
        u, v = c.user, c.target
        before = v.hp
        trial_effects.hit(b, c)
        self.assertEqual((u.hp, before - v.hp), (450, 300))

    def test_shield_overflow(self):
        b, c = paired(3763, 29020, panel={'hp': 1000})
        u, v = c.user, c.target
        trial_effects.hit(b, c)
        u.hp, u.shield = 812, 0
        before = v.hp
        registry.trial_event(b, u, 'used', c)
        self.assertEqual((before - v.hp, u.hp, u.shield), (188, 1000, 312))
