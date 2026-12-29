"""Rule 11. Round effects should have independent activation, removal and expiry."""

import unittest
from unittest.mock import patch

from pvp import Battle, registry, trial_effects
from pvp.state import CURRENT_RULES, Cast
from tests.pvp.test_trial_classic import paired, supported


def advance(b):
    b.turn += 1
    for side in (0, 1):
        unit = b.front(side)
        unit.turn = b.turn
        unit.temp.clear()
        unit.acted = False


class RoundWindows(unittest.TestCase):
    def jetro(self, version):
        # Swap one slot for non-guaranteed 迷惑. Keep 散云迅影 and 千影之封.
        team = dict(uid=4358, moves=[35809, 20190, 27934, 35813, 38358], panel={'hp': 6000})
        b = Battle([team], [dict(uid=2724, panel={'hp': 6000})],
                   experimental=True, seed=17, rules_version=version)
        b.start()
        u = b.front(0)
        b.execute(u, 27934, True)
        self.assertFalse(u.value('必中') or u.value('攻击必中') or u.value('必暴'))
        return b, u, b.front(1)

    @patch('pvp.engine.CURRENT_RULES', max(CURRENT_RULES, 14))
    def test_681_sure_hit_only_covers_attacks_for_the_next_two_turns(self):
        for version in (13, 14):
            with self.subTest(version=version):
                b, u, v = self.jetro(version)
                advance(b)
                v.temp['闪避'] = 1
                self.assertEqual(b.execute(u, 20190, True).evaded, version == 14)
                advance(b)
                v.temp['闪避'] = 1
                attack = b.execute(u, 35809, True)
                self.assertTrue(attack.crit and attack.damage > 0)
                advance(b)
                self.assertFalse(u.value('必中') or u.value('攻击必中') or u.value('必暴'))
                v.temp['闪避'] = 1
                self.assertTrue(b.execute(u, 35809, True).evaded)

    @patch('pvp.engine.CURRENT_RULES', max(CURRENT_RULES, 14))
    def test_681_purge_and_independent_sure_hit(self):
        b, u, v = self.jetro(14)
        advance(b)
        self.assertTrue(u.value('攻击必中') and u.value('必暴'))
        u.give('必中', 1, removable=False)
        b.purge(u)
        self.assertFalse(u.value('攻击必中') or u.value('必暴'))
        v.temp['闪避'] = 1
        self.assertFalse(b.execute(u, 20190, True).evaded)

    def test_642_hit_and_662_critical_only(self):
        b, c = paired(4509, 36609)
        u, v = c.user, c.target
        before = v.hp
        strike = Cast(v, u, v.skills[10008], True)
        registry.on_attack(b, strike)
        self.assertEqual(v.hp, before)
        trial_effects.hit(b, c)
        before = v.hp
        strike.missed = True
        registry.on_attack(b, strike)
        self.assertEqual(v.hp, before)
        strike.missed = False
        registry.on_attack(b, strike)
        self.assertEqual(before - v.hp, 300)
        b.purge(u)
        registry.on_attack(b, strike)
        self.assertEqual(before - v.hp, 300)
        b, c = paired(4105, 34482)
        trial_effects.hit(b, c)
        self.assertTrue(c.user.value('免暴伤'))
        for _ in range(2):
            advance(b)
        self.assertFalse(c.user.value('免暴伤'))

    def test_721_target_and_675_gate(self):
        b, c = paired(4745, 37862)
        c.first = False
        trial_effects.hit(b, c)
        self.assertFalse(c.user.value('强制落空'))
        advance(b)
        self.assertTrue(c.user.value('强制落空'))
        self.assertFalse(c.target.value('强制落空'))
        self.assertTrue(b.execute(c.target, 10008, True).missed)
        for sure in (True, False):
            b, c = paired(4866, 36264)
            trial_effects.hit(b, c)
            advance(b)
            c.target.give('必暴', 2)
            if sure:
                c.target.give('必中', 2)
            result = b.execute(c.target, 10008, True)
            self.assertEqual((result.invalid, result.missed), (not sure, False))

    def test_730_delayed_and_759_clear_gate(self):
        b, c = paired(3627, 24559)
        u = c.user
        trial_effects.hit(b, c)
        initial = (u.stage('atk'), u.stage('spe'))
        for t in range(5):
            registry.trial_event(b, u, 'start')
            self.assertEqual((u.stage('atk'), u.stage('spe')), tuple(n + min(t, 3) for n in initial))
            advance(b)
        for level in (0, 1):
            b, c = paired(4938, 38509)
            u, v = c.user, c.target
            v.stages['atk'] = level
            trial_effects.hit(b, c)
            self.assertEqual(v.stage('atk'), 0)
            for t in range(1, 5):
                self.assertEqual(v.stage('def'), -2 * min(t, 3) * level)
                advance(b)
                registry.trial_event(b, u, 'start')

    def test_829_stacks_and_removes(self):
        b, c = paired(4682, 37551)
        u, v = c.user, c.target
        for amount, tick in [(301, 0), (153, 100), (0, 151), (0, 151), (0, 51), (0, 0)]:
            if amount:
                c.damage = amount
                trial_effects.hit(b, c)
            before = v.hp
            registry.trial_event(b, u, 'turn_end')
            self.assertEqual(before - v.hp, tick)
            advance(b)
        c.damage = 600
        trial_effects.hit(b, c)
        b.purge(u)
        advance(b)
        before = v.hp
        registry.trial_event(b, u, 'turn_end')
        self.assertEqual(v.hp, before)

    def test_615_uses_actual_amount_and_low_threshold(self):
        b, c = paired(4834, 29190, panel={'hp': 5000})
        trial_effects.hit(b, c)
        u = c.user
        advance(b)
        for hp, want in ((2500, 2900), (2499, 5000)):
            u.hp = hp
            registry.trial_event(b, u, 'used', c)
            self.assertEqual(u.hp, want)

    def test_915_purge_success_only(self):
        for grant in (True, False):
            b, c = paired(3156, 37168)
            u, v = c.user, c.target
            if grant:
                v.give('免弱', 2)
            trial_effects.hit(b, c)
            self.assertNotIn('害怕', v.status)
            advance(b)
            registry.trial_event(b, u, 'used', c)
            self.assertEqual('害怕' in v.status, grant)

    def test_gate(self):
        for mid, eid in [
            (36609, 642),
            (34482, 662),
            (36264, 675),
            (24559, 730),
            (38509, 759),
            (37551, 829),
            (29190, 615),
            (37168, 915),
        ]:
            self.assertFalse(supported(mid, eid, 10))
            self.assertTrue(supported(mid, eid))
