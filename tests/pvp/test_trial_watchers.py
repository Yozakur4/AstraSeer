"""Entry, use and end-of-battle hooks introduced with the expanded roster."""

import unittest
from unittest.mock import patch

from pvp import Battle, registry, trial_souls
from pvp.session import Match
from pvp.state import CURRENT_RULES, Cast
from tests.pvp.test_trial_spans import advance
from tests.pvp.test_trial_session import record
from tests.pvp import NEUTRAL


def battle(uid, foe=NEUTRAL, bench=2724, **kwargs):
    b = Battle(
        [uid, bench],
        [dict(uid=foe, panel={'hp': 5000}), 2724],
        seed=117,
        experimental=True,
        audit=True,
        **kwargs,
    )
    return b, b.front(0), b.front(1)


def cast(u, v, attack=True, first=True):
    m = next(m for m in u.skills.values() if m.attack == attack)
    return Cast(u, v, m, first, power=m.power)


class Timing(unittest.TestCase):
    def test_1685_high_and_low(self):
        b, u, v = battle(3506)
        v.hp = 40
        b.trigger('start', u)
        c = cast(u, v)
        registry.prepare(b, c)
        self.assertTrue(c.ignore_positive_defense)
        self.assertGreaterEqual(registry.damage_bonus(b, c), 1)
        v.hp = v.maxhp
        advance(b)
        b.trigger('start', u)
        strike = cast(v, u)
        self.assertEqual(b.damage(v, u, 90, '攻击', cast=strike), 45)
        u.hp = 1
        trial_souls.get_hook(b, u, 'used')(b, cast(u, v))
        self.assertEqual(u.hp, u.maxhp)

    def test_1229_enter_and_cap(self):
        b, u, v = battle(3964)
        b.trigger('start', u)
        start = v.maxhp
        b.trigger('use', u, cast(u, v))
        self.assertEqual(start - v.maxhp, 125)
        advance(b)
        b.trigger('use', u, cast(u, v))
        self.assertEqual(start - v.maxhp, 125)
        b.enter(u)
        b.trigger('use', u, cast(u, v))
        self.assertEqual(start - v.maxhp, 205)

    def test_1081_spare(self):
        b, u, v = battle(3806)
        loss = b.damage(v, u, 9999, '固定')
        self.assertEqual((u.hp, loss), (1, u.maxhp - 1))
        self.assertGreater(loss, 0)

    def test_393_relay(self):
        b, u, v = battle(3033)
        v.stages['atk'] = 3
        v.give('必暴', 2)
        u.hp = 0
        b.trigger('defeated', u)
        self.assertFalse(any(v.pp.values()))
        self.assertFalse(v.up or v.value('必暴'))
        from pvp.trial_passives import enter

        ally = b.teams[0][1]
        enter(b, ally)
        self.assertEqual(ally.stage('atk'), 3)

    def test_1833_ignition(self):
        b, u, v = battle(4627)
        registry.opponent_use(b, cast(v, u))
        self.assertIn('烧伤', v.status)
        self.assertIn('烧伤', u.status)
        registry.opponent_use(b, cast(v, u))
        self.assertEqual(u.status['烧伤'] - u.turn, 5)
        b.trigger('start', u)
        self.assertEqual((u.stage('spa'), u.stage('spe')), (5, 5))

    def test_1258_accumulation(self):
        b, u, v = battle(NEUTRAL, bench=4002)
        from pvp.trial_passives import team_after_turn

        p = b.teams[0][1]
        for _ in range(12):
            team_after_turn(b, 0)
            advance(b)
        self.assertEqual(p.memory['蓄力层'], 9)

    def test_912_switch(self):
        b, u, v = battle(3564)
        v.stages['atk'] = 2
        b.trigger('start', u)
        self.assertFalse(v.up)
        advance(b)
        b.trigger('start', u)
        self.assertEqual(u.temp['先制'], 1)

    def test_1939_recovery_once(self):
        b, u, v = battle(4525)
        u.hp = 1
        k = next(iter(u.pp))
        u.pp[k] = 0
        b.trigger('post_ko', u)
        self.assertEqual((u.hp, u.pp[k]), (u.maxhp, u.skills[k].pp))
        u.hp = 1
        b.trigger('post_ko', u)
        self.assertEqual(u.hp, 1)

    def test_signed(self):
        for s in (393, 912, 1081, 1229, 1257, 1258, 1340, 1664, 1685, 1710, 1816, 1819, 1833, 1863, 1936, 1939):
            self.assertTrue(s in trial_souls.partial_for(11), s)
            self.assertNotIn(s, trial_souls.partial_for(10))


@patch('pvp.engine.CURRENT_RULES', max(CURRENT_RULES, 14))
class EntryClocks(unittest.TestCase):
    def arrival(self, uid, version, entry, *, attack_on_switch=False):
        lead = dict(uid=3716, soul=993, panel={'hp': 1, 'spe': 1})
        foe = dict(uid=2724, moves=(10008, 10390, 12007, 20030), panel={'hp': 6000, 'spe': 1200})
        owner = dict(uid=uid, panel={'hp': 1 if uid == 3806 else 4000, 'spe': 90})
        team = [owner] if entry == '首发' else [lead, owner]
        if entry == '手动补位':
            team.append(3434)
        game = Match(team, [foe], experimental=True, rules_version=version, seed=1)
        if entry == '主动':
            game.play('switch:1', 10008 if attack_on_switch else 20030)
        elif entry != '首发':
            game.play(26373, 12007)
            if entry == '手动补位':
                game.play('switch:1', 'wait')
        self.assertEqual(game.battle.front(0).uid, uid)
        return game

    def check_replay(self, game):
        replay = Match.replay(record(game), experimental=True)
        self.assertEqual(replay.battle.snapshot(), game.battle.snapshot())
        self.assertEqual(replay.battle.rng.getstate(), game.battle.rng.getstate())

    def test_1257_failed_fear_stacks_with_843_only_next_turn(self):
        # 27060 grants +2 on turns 2 and 3. Only 2724 blocks the fifth's
        # full-HP fear attempt on turn 2, earning the separate +1 on turn 3.
        owner = dict(uid=4001, panel={'hp': 6000, 'spe': 900})
        for version in (13, 14):
            for uid, moves in ((2724, (10008, 10390, 12007, 20030)),
                               (4361, (20030, 27942, 27941, 35830, 35831))):
                with self.subTest(version=version, target=uid):
                    foe = dict(uid=uid, moves=moves, panel={'hp': 6000}, resist={'百分比': 50})
                    game = Match([owner], [foe], experimental=True, rules_version=version, seed=42)
                    b = game.battle
                    game.play(27060, 20030)
                    self.assertEqual(b.priority(0, 33980), 2)
                    log = ''.join(game.play(33980, 20030))
                    self.assertIn('免疫害怕' if uid == 2724 else '进入害怕', log)
                    bonus = 2 if uid == 4361 else (3 if version >= 14 else 1)
                    for mid, base in ((33977, 3), (29245, 0), (33980, 0)):
                        self.assertEqual(b.priority(0, mid), base + bonus)
                    game.play(29245, 20030)
                    self.assertEqual(b.turn, 4)
                    self.assertEqual(b.priority(0, 33980), 0)
                    self.check_replay(game)

    def test_1229_first_use_on_arrival_in_addition_to_fifth(self):
        for version in (13, 14):
            for entry in ('首发', '主动', '自动补位', '手动补位'):
                with self.subTest(version=version, entry=entry):
                    game = self.arrival(3964, version, entry)
                    game.play(37334, 20030)
                    # 2177 adds a separate 20. A voluntary switch used the entry turn.
                    eligible = entry == '首发' or (version >= 14 and entry != '主动')
                    self.assertEqual(6000 - game.battle.front(1).maxhp, 20 + 125 * eligible)
                    self.check_replay(game)

    def test_1081_first_turn_survival_is_guaranteed_before_decay(self):
        for version in (13, 14):
            for entry in ('首发', '主动', '自动补位', '手动补位'):
                with self.subTest(version=version, entry=entry):
                    game = self.arrival(3806, version, entry, attack_on_switch=True)
                    b = game.battle
                    u = b.front(0)
                    if entry != '主动':
                        # Seed 1 fails the premature 75% check in old replacements.
                        game.play(32998, 10008)
                    survived = version >= 14 or entry in ('首发', '主动')
                    self.assertEqual(u.hp, int(survived))
                    self.check_replay(game)
                    if survived:
                        with patch.object(b, 'chance', wraps=b.chance) as roll:
                            b.damage(b.front(1), u, 100, '固定')
                        roll.assert_any_call(.75)

    def test_1816_only_first_turn_conversion_earns_another_at_reentry(self):
        for version in (13, 14):
            for entry, immediate in (('首发', False), ('主动', True), ('主动', False),
                                     ('自动补位', False), ('手动补位', False)):
                with self.subTest(version=version, entry=entry, immediate=immediate):
                    game = self.arrival(3763, version, entry, attack_on_switch=immediate)
                    u = game.battle.front(0)
                    if not immediate:
                        game.play(37141, 10008)
                    renew = entry == '首发' or immediate or (version >= 14 and entry != '主动')
                    self.assertEqual(u.hp, u.maxhp)
                    self.assertNotIn('山祇恩怜', u.charges)
                    self.assertEqual(u.memory['山祇再临'], int(renew))
                    if entry in ('主动', '手动补位'):
                        game.play('switch:2' if entry == '手动补位' else 'switch:0', 20030)
                        game.play('switch:1', 20030)
                        self.assertEqual(bool(u.charges['山祇恩怜']), renew)
                        self.assertEqual(u.shield, 0 if renew else 300)
                    self.check_replay(game)
