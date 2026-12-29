"""Per-owner state, action timing and replacement tests from rule 11 onward."""

import unittest
from unittest.mock import patch

from pvp import Battle, registry, trial_effects
from pvp.session import Match
from pvp.state import CURRENT_RULES
from pvp.trial import soul_note
from pvp.trial_souls import partial_for
from tests.pvp.test_trial_watchers import battle, cast
from tests.pvp.test_trial_spans import advance
from tests.pvp.test_trial_classic import paired
from tests.pvp.test_trial_session import record
from tests.pvp import NEUTRAL


class Covenants(unittest.TestCase):
    def test_monkey_reset_once(self):
        b, u, v = battle(4524)
        self.assertFalse(b.inflict(v, u, '烧伤'))
        self.assertFalse(b.change(u, -1))
        u.hp = 20
        u.status['中毒'] = u.turn + 1
        b.trigger('start', u)
        self.assertEqual(u.hp, u.maxhp)
        self.assertFalse(u.status)
        self.assertTrue(u.value('必暴'))
        u.hp = 20
        u.status['中毒'] = u.turn + 1
        b.trigger('start', u)
        self.assertEqual(u.hp, 20)

    def test_zax_growth_and_both_hp_branches(self):
        b, u, v = battle(3665)
        b.start()
        c = cast(v, u)
        self.assertEqual(b.damage(v, u, 100, '攻击', cast=c), 80)
        registry.on_attack(b, c)
        self.assertIn('先制', u.effects)
        b.trigger('post_ko', u)
        self.assertEqual(b.damage(v, u, 100, '攻击'), 70)
        advance(b)
        b.trigger('start', u)
        registry.on_attack(b, cast(v, u))
        self.assertEqual(u.hp, u.maxhp)

    def test_starlight_is_not_its_alternate_form(self):
        b, u, v = battle(4338)
        b.trigger('start', u)
        self.assertTrue(all(n > 0 for n in u.stages.values()))
        b.trigger('start', u)
        self.assertTrue(u.value('无视强化'))

    def test_milo_resets_after_any_revival(self):
        b, u, v = battle(4925)
        b.change(v, 1)
        b.trigger('enter', u)
        self.assertEqual(u.memory['催眠递减'], 1)
        v.hp = 0
        b.set_hp(v, 80, '复活')
        self.assertFalse(u.memory['催眠递减'])

    def test_pp_matrix_excludes_fifth(self):
        from pvp.soul_covenants import rank

        b, u, v = battle(4748)
        for values, expected in [([0, 0, 0, 0], 0), ([1, 1, 3, 3], 1), ([1, 2, 3, 1], 2)]:
            for mid, n in zip(u.pp, values):
                u.pp[mid] = n
            self.assertEqual(rank(u), expected)
        for mid in list(u.pp)[:4]:
            u.pp[mid] = 0
        self.assertEqual(b.damage(v, u, 100, '攻击'), 0)
        self.assertEqual(v.hp, v.maxhp - 100)
        b.trigger('battle_end', u)
        self.assertTrue(all(u.pp.values()))

    def test_belia_control_converts_and_is_recorded(self):
        b, u, v = battle(4680)
        self.assertTrue({'烈焰诅咒', '虚弱诅咒', '致命诅咒'} <= set(u.status))
        b.inflict(v, u, '麻痹')
        self.assertNotIn('麻痹', u.status)
        self.assertEqual(u.status['诅咒'], u.turn + 2)

    def test_sword_targets_highest_bench_and_revives(self):
        from pvp.soul_covenants import judgment, victory

        b = Battle([4321, NEUTRAL], [2724, dict(uid=NEUTRAL, panel={'hp': 2500}), 3434], experimental=True)
        u = b.front(0)
        victim = b.teams[1][1]
        self.assertIs(judgment(b, 1), victim)
        self.assertEqual(set(u.pp.values()), {1})
        self.assertFalse(b.inflict(b.front(1), u, '疲惫'))
        u.hp = 0
        b.resolve_ko()
        self.assertEqual(b.party[0]['圣剑'], 1)
        victory(b, b.front(0))
        self.assertTrue(u.hp)
        self.assertFalse(u.out)
        u.hp = 0
        b._defeated_at()
        self.assertEqual(b.party[0]['圣剑'], 1)

    def test_kubi_transfers_all_records_even_when_silenced(self):
        b, u, v = battle(4658)
        b.inflict(v, u, '烧伤')
        b.inflict(v, u, '害怕')
        self.assertEqual(tuple(u.status), ('沉默',))
        b.switch(0, 1)
        self.assertTrue({'烧伤', '害怕'} <= set(b.front(0).status))

    def test_tea_converts_poison_tick_and_first_heal(self):
        b, u, v = battle(4750)
        v.status['中毒'] = v.turn + 2
        b.action_start(u, cast(u, v).id)
        self.assertEqual(v.maxhp - v.hp, v.maxhp // 6)
        v.status.clear()
        v.give('琼花仙荼', 3)
        b.heal(v, 5)
        self.assertIn('中毒', v.status)
        b.cleanse(v)
        b.heal(v, 5)
        self.assertNotIn('中毒', v.status)

    def test_shield_and_low_hp_thresholds(self):
        b, u, v = battle(3716)
        v.shield = 1
        self.assertEqual(b.damage(v, u, 36, '百分比'), 18)
        self.assertFalse(b.inflict(v, u, '石化'))
        b, u, v = battle(3932)
        self.assertTrue(v.value('封属'))
        v.hp = 299
        b.trigger('start', u)
        self.assertTrue(u.value('必暴'))
        b, u, v = battle(4332)
        u.status['冻伤'] = u.turn + 2
        b.trigger('start', u)
        self.assertTrue(u.value('闪避攻击'))


# Allow explicit candidate replays in tests without changing the live default.
@patch('pvp.engine.CURRENT_RULES', max(CURRENT_RULES, 14))
class NextTurnPriority(unittest.TestCase):
    def match(self, uid, soul, version):
        owner = dict(uid=uid, soul=soul, panel={'hp': 3000, 'spe': 400})
        foe = dict(uid=2724, moves=(10008, 10390, 12007, 20030), panel={'hp': 6000, 'spe': 350})
        return Match([owner], [foe], experimental=True, rules_version=version, seed=17)

    def test_1547_expires_while_the_second_turn_of_843_remains(self):
        for version in (13, 14):
            with self.subTest(version=version):
                game = self.match(4321, 1547, version)
                b = game.battle
                game.play(27841, 20030)
                self.assertGreater(b.front(1).hp * 2, b.front(1).maxhp)
                self.assertEqual(b.priority(0, 35613), 7 if version >= 14 else 5)
                self.assertEqual(b.priority(0, 27840), 3 if version >= 14 else 1)
                game.play(27840, 20030)
                self.assertLess(b.front(1).hp * 2, b.front(1).maxhp)
                self.assertEqual(b.priority(0, 27840), 2 if version >= 14 else 0)
                replay = Match.replay(record(game), experimental=True)
                self.assertEqual(replay.battle.snapshot(), b.snapshot())
                self.assertEqual(replay.battle.rng.getstate(), b.rng.getstate())

    def test_anka_and_uranus_existing_passives_are_counted_only_once(self):
        # 35067 burns the target. 27348 also grants 843 while the target lacks paralysis.
        for uid, soul, opener, attribute, fifth in ((4219, 1438, 35067, 27579, 35072),
                                                    (4219, 1992, 35067, 27579, 38042),
                                                    (4126, 1357, 27348, 27347, 34599)):
            for version in (13, 14):
                with self.subTest(soul=soul, version=version):
                    owner = dict(uid=uid, soul=soul, panel={'hp': 3000, 'spe': 400})
                    foe = dict(uid=NEUTRAL, panel={'hp': 6000, 'spe': 350})
                    game = Match([owner], [foe], experimental=True, rules_version=version, seed=17)
                    game.play(opener, 10008)
                    b = game.battle
                    bonus = 3 if uid == 4126 else 1
                    self.assertEqual((b.priority(0, attribute), b.priority(0, fifth)), (bonus, bonus))
                    b.purge(b.front(0))
                    self.assertEqual((b.priority(0, attribute), b.priority(0, fifth)), (1, 1))

    def test_purge_removes_only_843_and_binding_suppresses_the_remaining_bonus(self):
        # Each opener has 843 [2, 2]. The independent soul bonus lasts one turn.
        for uid, soul, opener, fifth in ((4321, 1547, 27841, 35620), (4386, 1605, 27997, 35945),
                                         (4353, 1577, 27921, 35787), (4663, 1867, 28787, 37475),
                                         (4969, 2168, 29523, 38658), (4169, 1394, 27454, 34812)):
            for version in (13, 14):
                with self.subTest(uid=uid, version=version):
                    game = self.match(uid, soul, version)
                    game.play(opener, 12007 if uid == 4169 else 20030)
                    b = game.battle
                    u, v = b.front(0), b.front(1)
                    bonus = 3 if version >= 14 else 1
                    self.assertEqual((b.priority(0, opener), b.priority(0, fifth)), (bonus, bonus))
                    self.assertTrue(b.purge(u))
                    self.assertEqual((b.priority(0, opener), b.priority(0, fifth)), (1, 1))
                    self.assertTrue(b.inflict(v, u, '束缚'))
                    self.assertEqual((b.priority(0, opener), b.priority(0, fifth)), (0, 0))
                    b.cleanse(u)
                    self.assertEqual((b.priority(0, opener), b.priority(0, fifth)), (1, 1))


@patch('pvp.engine.CURRENT_RULES', max(CURRENT_RULES, 14))
class AttackReductions(unittest.TestCase):
    def test_attack_and_extra_damage_have_distinct_rates(self):
        # SeerAPI 951, 1564 and 1904 name attack damage only. 1769 names all three.
        for version in (13, 14):
            for uid, foe, attack in ((3665, 4604, 80), (4338, 4950, 85), (4338, 4604, 70),
                                     (4332, 4604, 50), (3716, 4604, 50)):
                with self.subTest(version=version, uid=uid, foe=foe):
                    b, u, v = battle(dict(uid=uid, panel={'hp': 2000}), foe=foe, rules_version=version)
                    if uid == 4332:
                        u.status['冻伤'] = u.turn + 2
                    if uid == 3716:
                        v.shield = 1
                    b.trigger('start', u)
                    extra = attack if version == 13 or uid == 3716 else 100
                    self.assertEqual(b.damage(v, u, 100, '攻击'), attack)
                    self.assertEqual(b.damage(v, u, 100, '固定'), extra)
                    self.assertEqual(b.damage(v, u, 100, '百分比'), extra)
                    self.assertEqual(b.damage(v, u, 100, '真实'), 100)
                    if uid == 3665:
                        b.trigger('post_ko', u)
                        self.assertEqual(b.damage(v, u, 100, '攻击'), 70)
                        self.assertEqual(b.damage(v, u, 20, '固定'), 14 if version == 13 else 20)

    def test_1904_reads_status_at_start_not_on_the_hit(self):
        b, u, v = battle(4332, rules_version=14)
        b.trigger('start', u)
        u.status['冻伤'] = u.turn + 2
        self.assertEqual(b.damage(v, u, 100, '攻击'), 100)
        advance(b)
        b.trigger('start', u)
        b.cleanse(u)
        self.assertEqual(b.damage(v, u, 100, '攻击'), 50)
        self.assertEqual(b.damage(v, u, 100, '百分比'), 100)
        advance(b)
        b.trigger('start', u)
        self.assertEqual(b.damage(v, u, 100, '攻击'), 100)

    def test_order_fifth_keeps_attack_drain_and_immunity_fallback_separate(self):
        for version in (13, 14):
            for uid, legacy in ((3665, 128), (4338, 112), (4332, 80)):
                for first in (False, True):
                    for immune in (False, True):
                        with self.subTest(version=version, uid=uid, first=first, immune=immune):
                            b = Battle([dict(uid=4604, panel={'hp': 4000})],
                                       [dict(uid=uid, panel={'hp': 4000})],
                                       experimental=True, rules_version=version, seed=37)
                            u, v = b.front(0), b.front(1)
                            u.hp -= 400
                            if uid == 4332:
                                v.status['冻伤'] = b.turn + 2
                            b.trigger('start', v)
                            if immune:
                                v.give('免固定', 1)
                            c = b.execute(u, 37114, first)
                            self.assertGreater(c.damage, 0)  # 1809 bypasses 1904's evasion.
                            extra = legacy if version == 13 and not immune else 160
                            self.assertEqual(v.maxhp - v.hp, c.damage + extra)
                            self.assertEqual(u.hp, 3600 + (0 if immune else extra))


@patch('pvp.engine.CURRENT_RULES', max(CURRENT_RULES, 14))
class JudgmentMarks(unittest.TestCase):
    def _check_judgment(self, game, victim, expected):
        lost = [victim.maxhp - victim.hp]
        for mid in (35613, 27840, 35619, 27841):
            game.play(mid, 20030)
            lost.append(victim.maxhp - victim.hp)
        self.assertEqual(lost, expected)
        self.assertEqual(victim.memory['处决印记'], 1)
        replay = Match.replay(record(game), experimental=True)
        self.assertEqual(game.battle.snapshot(), replay.battle.snapshot())
        self.assertEqual(game.battle.rng.getstate(), replay.battle.rng.getstate())

    def test_three_starts_from_switch_or_between_turn_replacement(self):
        lead = dict(uid=3716, soul=993, panel={'hp': 1, 'spe': 1})
        owner = dict(uid=4321, panel={'hp': 6000})
        foe = dict(uid=2724, moves=(10008, 10390, 12007, 20030), panel={'hp': 6000, 'spe': 400})
        for version in (13, 14):
            for entry in ('主动', '自动补位', '手动补位'):
                with self.subTest(version=version, entry=entry):
                    team = [lead, owner, 3434] if entry == '手动补位' else [lead, owner]
                    game = Match(team, [foe, 3716], experimental=True, rules_version=version)
                    bench = game.battle.teams[1][1]
                    if entry == '主动':
                        game.play('switch:1', 20030)
                        expected = [100, 200, 300, 300, 300]
                    else:
                        game.play(26373, 12007)
                        if entry == '手动补位':
                            self.assertFalse(bench.memory['处决印记'])
                            game.play('switch:1', 'wait')
                        expected = [0, 100, 200, 300, 300] if version == 14 else [0, 100, 200, 200, 200]
                    self.assertEqual(game.battle.front(0).uid, 4321)
                    self._check_judgment(game, bench, expected)

    def test_35620_restarts_next_turn_after_the_target_switches_in(self):
        owner = dict(uid=4321, panel={'hp': 6000})
        front = dict(uid=3716, soul=993, panel={'hp': 6000})
        bench = dict(uid=2724, moves=(10008, 10390, 12007, 20030), panel={'hp': 6000})
        for version in (13, 14):
            with self.subTest(version=version):
                game = Match([owner], [front, bench], experimental=True, rules_version=version)
                game.play(35620, 'switch:1')
                victim, entrant = game.battle.teams[1]
                self.assertFalse(entrant.memory.get('处决截止'))
                self.assertFalse(victim.memory['处决印记'])
                self.assertEqual(game.battle.party[0]['再裁决'], 2)
                self._check_judgment(game, victim, [0, 100, 200, 300, 300])

    def test_35620_restarts_below_but_not_at_half_on_last_judgment_turn(self):
        owner = dict(uid=4321, panel={'hp': 6000})
        foe = dict(uid=2724, moves=(10008, 10390, 12007, 20030), panel={'hp': 6000})
        for hp in (599, 600):
            with self.subTest(hp=hp):
                bench = dict(uid=3716, panel={'hp': hp})
                game = Match([owner], [foe, bench], experimental=True, rules_version=14)
                victim = game.battle.teams[1][1]
                for mid in (35613, 27840, 35620):
                    game.play(mid, 20030)
                self.assertEqual(victim.hp, hp - 300)
                self.assertEqual(game.battle.party[0].get('再裁决'), 4 if hp == 599 else None)
                game.play(35619, 20030)
                self.assertEqual(victim.hp, 199 if hp == 599 else 300)
                self.assertEqual(victim.memory['处决印记'], 2 if hp == 599 else 1)

    def test_both_mark_sources_cap_but_judgment_restarts(self):
        foe = dict(uid=2724, moves=(10008, 10390, 20030, 12007))
        for version in (13, 14):
            with self.subTest(version=version):
                game = Match([4321, 3716], [foe, 3716], experimental=True, rules_version=version)
                self.assertEqual('处决印记上限 2 层' in partial_for(version)[1547].active, version >= 14)
                front, bench = game.battle.teams[1]
                self.assertEqual(bench.memory['处决印记'], 1)
                for count in range(1, 4):
                    game.play('switch:1', 20030)
                    self.assertFalse(bench.memory.get('处决截止'))
                    self.assertEqual(front.memory['处决印记'], min(count, 2) if version >= 14 else count)
                    log = ''.join(game.play('switch:0', 20030))
                    capped = version >= 14 and count >= 2
                    self.assertEqual(bench.memory['处决印记'], 2 if capped else count + 1)
                    self.assertEqual('处决印记 +1' in log, not capped)
                    self.assertEqual('处决印记已满 2 层' in log, capped)
                    self.assertEqual(bench.memory['处决截止'], game.battle.turn + 1)
                    self.assertEqual(bench.maxhp - bench.hp, 100 * count)
                replay = Match.replay(record(game), experimental=True)
                self.assertEqual(game.battle.snapshot(), replay.battle.snapshot())
                self.assertEqual(game.battle.rng.getstate(), replay.battle.rng.getstate())

    def test_two_marks_block_healing_only_while_under_judgment(self):
        b = Battle([4321, 3716], [2724, 3716], experimental=True, rules_version=14)
        bench = b.teams[1][1]
        bench.hp -= 50
        self.assertEqual(b.heal(bench, 10), 10)
        b.switch(0, 1)
        b.switch(0, 0)
        self.assertEqual(bench.memory['处决印记'], 2)
        self.assertEqual(b.heal(bench, 10), 0)
        b.switch(1, 1)
        self.assertFalse(bench.memory.get('处决截止'))
        self.assertEqual(bench.memory['处决印记'], 2)
        self.assertEqual(b.heal(bench, 10), 10)


@patch('pvp.engine.CURRENT_RULES', max(CURRENT_RULES, 14))
class SoulInterference(unittest.TestCase):
    def test_coverage_describes_the_selected_rules(self):
        for version in (13, 14):
            mark = partial_for(version)[1769]
            note = soul_note(3716, 1769, rules_version=version)
            self.assertEqual((mark.owner, mark.eid), (3716, 2160))
            self.assertEqual('灵魂干涉' in mark.active, version == 14)
            self.assertEqual('100% 尝试使对手疲惫' in mark.active, version == 14)
            self.assertIn(mark.missing, note)
            self.assertEqual('暂不结算' in note, version == 13)
            self.assertEqual('疲惫持续回合' in note and note.endswith('待核'), version == 14)
            for soul in (993, 1769):
                description = partial_for(version)[soul].active
                self.assertEqual('暗影魔盾' in description and '幽冥魔盾' in description, version == 14)

    def test_magic_shields_distinguish_attack_types_and_sure_hits(self):
        foe = dict(uid=2724, moves=(10008, 10390, 12007, 20190), panel={'hp': 6000})
        for version in (13, 14):
            for soul, attack, attribute in ((993, 32547, 26373), (1769, 36878, 28456)):
                for opener, blocked in ((attack, 10008), (attribute, 10390)):
                    # 12007 is a guaranteed physical attack, 20190 is an attribute move.
                    for mid in foe['moves']:
                        with self.subTest(version=version, soul=soul, opener=opener, mid=mid):
                            b = Battle([dict(uid=3716, soul=soul)], [foe], seed=17,
                                       experimental=True, rules_version=version, audit=True)
                            b.start()
                            u, v = b.front(0), b.front(1)
                            b.execute(u, opener, True)
                            before = b.rng.getstate()
                            c = b.execute(v, mid, False)
                            expected = version >= 14 and mid == blocked
                            self.assertEqual((c.evaded, c.invalid, c.missed), (expected, expected, False))
                            self.assertEqual(c.damage > 0, c.move.attack and not expected)
                            if expected:
                                self.assertEqual(before, b.rng.getstate())

    def test_both_orders_and_historical_replays(self):
        owner = dict(uid=3716, soul=1769, panel={'hp': 6000})
        foe = dict(uid=2724, moves=(10390, 10008, 20190, 20030), panel={'hp': 6000})
        for version in (11, 12, 13, 14):
            for first, second in ((36878, 28456), (28456, 36878)):
                with self.subTest(version=version, first=first):
                    game = Match([owner], [foe], seed=17, experimental=True, rules_version=version)
                    self.assertNotIn('灵魂干涉', ''.join(game.play(first, 10390)))
                    # The opening immunity of 2724 lasts through turn two.
                    log = ''.join(game.play(second, 10390))
                    self.assertEqual(log.count('灵魂干涉'), 1)
                    self.assertEqual('附加效果待核' in log, version < 14)
                    self.assertEqual('免疫疲惫' in log, version >= 14)
                    pp = game.battle.front(1).pp[10390]
                    log = ''.join(game.play(first, 10390))
                    self.assertEqual(log.count('灵魂干涉'), 1)
                    self.assertEqual('进入疲惫' in log, version >= 14)
                    self.assertEqual(pp - game.battle.front(1).pp[10390], int(version < 14))
                    replay = Match.replay(record(game), experimental=True)
                    self.assertEqual(game.battle.snapshot(), replay.battle.snapshot())
                    self.assertEqual(game.battle.rng.getstate(), replay.battle.rng.getstate())

    def test_same_shield_refresh_and_expiry(self):
        b, u, v = battle(3716, rules_version=14)
        for _ in range(2):
            registry.move_hook(b, 'used', cast(u, v))
            self.assertTrue(u.value('暗影魔盾'))
            self.assertFalse(u.attempts)
            advance(b)
        self.assertTrue(u.value('暗影魔盾'))
        advance(b)
        registry.move_hook(b, 'used', cast(u, v, False))
        self.assertFalse(u.value('暗影魔盾'))
        self.assertTrue(u.value('幽冥魔盾'))
        self.assertFalse(u.attempts)

    def test_base_soul_opens_both_shields_without_interference(self):
        b, u, v = battle(dict(uid=3716, soul=993), rules_version=14)
        for attack in (True, False):
            c = cast(u, v, attack)
            b.trigger('use', u, c)
            registry.move_hook(b, 'used', c)
        self.assertTrue(u.value('暗影魔盾') and u.value('幽冥魔盾'))
        self.assertFalse(u.attempts)

    def test_guaranteed_attempt_respects_immunity_resistance_and_reflection(self):
        for guard in (None, '免异常', '抗性', '弹控'):
            with self.subTest(guard=guard):
                b, u, v = battle(3716, rules_version=14)
                if guard == '抗性':
                    v.resist['疲惫'] = 100
                elif guard:
                    v.give(guard, 1)
                v.acted = True
                before = b.rng.getstate()
                registry.move_hook(b, 'used', cast(u, v))
                registry.move_hook(b, 'used', cast(u, v, False))
                self.assertEqual(u.attempts, [('疲惫', 1)])
                self.assertEqual(v.status.get('疲惫'), v.turn + 2 if not guard else None)
                self.assertEqual('疲惫' in u.status, guard == '弹控')
                self.assertEqual(b.rng.getstate(), before)

    def test_replacement_does_not_inherit_interference(self):
        b, u, v = battle(3716, rules_version=14)
        registry.move_hook(b, 'used', cast(u, v))
        c = cast(u, v, False)
        b.switch(1, 1)
        registry.move_hook(b, 'used', c)
        self.assertTrue(u.value('幽冥魔盾'))
        self.assertFalse(u.attempts)
        self.assertNotIn('疲惫', b.front(1).status)
        self.assertNotIn('疲惫', v.status)

    def test_miss_still_counts_once_but_ko_and_bonus_do_not(self):
        for missed in (True, False):
            with self.subTest(missed=missed):
                b, u, v = battle(3716, rules_version=14)
                b.start()
                u.give('幽冥魔盾', 2, removable=False)
                if missed:
                    v.give('强制落空', 1)
                else:
                    v.hp = 1
                c = b.execute(u, 32549, True)
                self.assertEqual(c.missed, missed)
                self.assertEqual(bool(v.hp), missed)
                self.assertTrue(u.value('暗影魔盾'))
                self.assertEqual('疲惫' in v.status, missed)
                if missed:
                    extra = cast(u, v)
                    extra.bonus = True
                    registry.move_hook(b, 'used', extra)
                self.assertEqual(u.attempts, [('疲惫', 1)] if missed else [])
                self.assertEqual(sum('灵魂干涉' in line for line in b.log), int(missed))


class CounterCarry(unittest.TestCase):
    def test_1757_consumes_only_this_skill_and_settles_at_end(self):
        b, c = paired(4321, 27840)
        u, v = c.user, c.target
        u.effects.clear()
        trial_effects.hit(b, c)
        hp = v.hp
        b.inflict(v, u, '烧伤')
        b.inflict(v, u, '麻痹')
        self.assertFalse(u.status)
        self.assertEqual(v.hp, hp)
        registry.turn_end(b, u)
        self.assertEqual(hp - v.hp, 300)
        registry.turn_end(b, u)
        self.assertEqual(hp - v.hp, 300)

    def test_legendary_corpse_at_one(self):
        b, c = paired(4925, 29409)
        ally = b.teams[0][1]
        ally.hp = 0
        ally.out = True
        trial_effects.hit(b, c)
        self.assertFalse(c.user.hp)
        b.resolve_ko()
        self.assertEqual(ally.hp, 1)
        self.assertFalse(ally.out)
        self.assertTrue(c.user.memory['消逝'])
        self.assertTrue(b.done)

    def test_2462_bite_resources_and_color_windows(self):
        b, c = paired(3575, 29338)
        u, v = c.user, c.target
        u.charges['邪龙之噬'] = 2
        trial_effects.hit(b, c)
        self.assertFalse(u.charges['邪龙之噬'])
        self.assertEqual(u.memory['金色龙鳞'], 1)
        self.assertFalse(b.change(u, -1))
        self.assertEqual(b.damage(v, u, u.maxhp + 1, '攻击'), 0)
        b.trigger('battle_end', u)
        self.assertFalse(u.memory['金色龙鳞'])
        self.assertFalse(u.memory['蓝色龙鳞'])

    def test_1387_only_the_last_point_and_once(self):
        b, c = paired(4445, 28146)
        u, v = c.user, c.target
        trial_effects.hit(b, c)
        v.hp = 500
        b.damage(v, u, u.shield - 1, '攻击')
        self.assertEqual(v.hp, 500)
        b.damage(v, u, 1, '攻击')
        self.assertEqual(v.hp, 260)
        u.shield = 1
        b.clear_shield(u)
        self.assertEqual(v.hp, 260)

    def test_preloaded_shield_is_transferred_with_remainder(self):
        b, u, v = battle(4187, bench=NEUTRAL)
        c = cast(u, v, False)
        self.assertEqual(c.id, 29399)
        trial_effects.hit(b, c)
        self.assertGreaterEqual(u.shield, 300)
        u.shield = 132
        b.switch(0, 1)
        ally = b.front(0)
        self.assertEqual(ally.shield, 132)
        b.inflict(v, ally, '中毒')
        self.assertIn('砥砺', ally.status)

    def test_grandma_and_ancestor_thresholds(self):
        b, u, v = battle(4445)
        b.trigger('start', u)
        self.assertIn('中毒', v.status)
        b.trigger('battle_end', u)
        self.assertIn('寄生', v.status)
        b, u, v = battle(4394)
        b.trigger('start', u)
        self.assertFalse(b.inflict(v, u, '中毒'))

    def test_jazz_marks_do_not_reset_on_switch(self):
        b, u, v = battle(4454)
        bench = b.teams[0][1]
        bench.hp -= 150
        registry.move_hook(b, 'used', cast(u, v))
        self.assertEqual(bench.hp, bench.maxhp - 50)
        self.assertEqual(u.memory['爵刻'], 0)
        b.trigger('enter', u)
        self.assertEqual(u.memory['爵刻'], 2)
