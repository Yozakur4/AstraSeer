"""Boundary and timing checks for eight peak loadouts, independent of parameter lookups."""
import unittest
from unittest.mock import patch

from pvp import Battle, armor
from pvp.session import Match
from pvp.state import CURRENT_RULES, Cast
from tests.pvp.test_pvp_kits import duel, unit
from tests.pvp.test_pvp_trace import record


def pair(uid, **options):
    return duel(unit(uid, 1200, **options), unit(3432, 1800, soul=748))


def hit(b, u, v, sid, damage=0):
    # Inject a known attack result to test exact comparisons without a random damage roll.
    b.resolve_hit(Cast(u, v, u.skills[sid], True, damage=damage))


class PeakBoundaries(unittest.TestCase):
    def test_abyss_silence_is_strictly_below_200(self):
        for damage in (199, 200, 299, 300):
            with self.subTest(damage=damage):
                b, u, v = pair(4797)
                hit(b, u, v, 38018, damage)
                self.assertEqual(bool(v.value('封属')), damage < 200)
                if damage == 199:
                    self.assertEqual(v.effects['封属'].stop, b.turn+2)

    def test_inherent_cleanse_survives_invalid_attack_but_pp_clear_does_not(self):
        b, u, v = pair(4797)
        b.inflict(u, u, '流血')
        u.give('封攻', 2)
        before = dict(v.pp)
        self.assertTrue(b.execute(u, 38020, True).invalid)
        self.assertNotIn('流血', u.status)
        self.assertEqual(v.pp, before)
        self.assertFalse(u.value('渎神'))

    def test_conversion_is_not_an_infliction_attempt(self):
        for uid, sid, expected in ((4797, 38018, {'诅咒', '中毒'}), (4643, 37353, {'疲惫'})):
            with self.subTest(sid=sid):
                b, u, v = pair(uid, resist={'疲惫': 65})
                v.give('弹控', 2, removable=False)
                v.charges['免异常'] = 1
                v.status.update({'流血': 2, '中毒': 2})
                hit(b, u, v, sid, damage=300)
                self.assertEqual(set(v.status), expected)
                self.assertFalse(u.attempts)
                self.assertFalse(u.status)
                self.assertEqual(v.charges['免异常'], 1)

    def test_no_source_status_means_no_conversion(self):
        b, u, v = pair(4797)
        v.status['中毒'] = 2
        hit(b, u, v, 38018, damage=300)
        self.assertEqual(v.status, {'中毒': 2})

    def test_armor_recovery_is_not_a_full_attribute_block(self):
        for hp, restored, turns in ((300, 1100, 2), (600, 1000, 2), (601, 1001, 3)):
            with self.subTest(hp=hp):
                b, u, v = pair(4930)
                b.cleanse(v)
                u.hp = hp
                u.give('封属', 1)
                self.assertTrue(b.execute(u, 29419, True).invalid)
                self.assertEqual((u.hp, v.effects['属性命中失效'].stop), (restored, b.turn+turns))
                c = b.execute(v, 25653, False)
                self.assertFalse(c.invalid)
                self.assertTrue(c.hit_muted)

    def test_armor_bench_damage_uses_complete_hundreds_and_half_cap(self):
        for loss, amount in ((99, 0), (199, 100), (1400, 900)):
            with self.subTest(loss=loss):
                b = Battle([unit(4930, 1200), unit(4797, 1200)], [unit(3432, 1800, soul=748)])
                u, v = b.front(0), b.front(1)
                ally = b.teams[0][1]
                ally.hp = 100
                b.party[0]['场下受伤'] = loss
                hit(b, u, v, 38485)
                self.assertEqual((v.hp, ally.hp), (1800-amount, 100+amount))
                self.assertEqual(b.party[0]['五行免粉'], b.turn+3)

    def test_armor_counts_each_failed_status_only_after_successful_removal(self):
        b = Battle([4797, 4930], [unit(3432, 1800, soul=748)])
        v = b.front(1)
        v.give('免异常', 3, removable=False)
        v.give('增伤', 2)
        b.change(v, 1)
        b.switch(0, 1)
        self.assertEqual((v.up, v.value('增伤')), (0, 0))
        self.assertEqual(len(b.front(0).attempts), 2)
        self.assertEqual(v.effects['技能无效'].stop, b.turn+2)
        b.switch(0, 0)
        b.turn += 1
        b.start()
        b.change(v, 1)
        b.switch(0, 1)
        self.assertEqual(len(b.front(0).attempts), 1)
        self.assertEqual(v.effects['技能无效'].stop, b.turn+1)

    def test_dawn_threshold_and_next_skill_charge(self):
        for damage in (299, 300, 301):
            with self.subTest(damage=damage):
                b, u, v = pair(4643)
                u.hp = 100
                hit(b, u, v, 37349, damage)
                self.assertEqual((u.hp, v.hp), (700, 1200) if damage > 300 else (100, 1800))
                b.turn += 2
                b.start()
                self.assertEqual(b.priority(0, 28722), int(damage < 300))
                b.execute(u, 28722, True)
                self.assertEqual(b.priority(0, 28722), 0)

    def test_low_hp_blade_caps_the_doubled_amount_before_damage(self):
        for hp, loss in ((1, 1199), (599, 601), (600, 600), (1199, 1), (1200, 0)):
            b, u, v = pair(4903)
            u.hp = hp
            b.execute(u, 29352, True)
            self.assertEqual((u.hp, v.hp, u.stages['atk']), (1200, 1800-loss, 2))

    def test_low_hp_captain_only_doubles_the_recovery(self):
        b, u, v = pair(4510)
        u.hp = 100
        b.execute(u, 28317, True)
        self.assertEqual((u.hp, v.hp), (1200, 1200))

    def test_muted_on_hit_clause_does_not_purge_or_double(self):
        for uid, sid in ((4903, 38391), (4643, 37349), (4510, 36613)):
            with self.subTest(sid=sid):
                b, u, v = pair(uid)
                v.give('增伤', 3)
                u.charges['命中失效'] = 1
                c = b.execute(u, sid, True)
                self.assertTrue(c.hit_muted)
                self.assertTrue(v.value('增伤'))
                self.assertFalse(v.status)
                self.assertGreater(c.damage, 0)
                ordinary, actor, _ = pair(uid)
                fallback = ordinary.execute(actor, sid, True)
                self.assertEqual(fallback.multiplier, 2*c.multiplier)


class PeakTiming(unittest.TestCase):
    def test_counter_excludes_end_of_turn_fixed_damage(self):
        b, u, v = pair(3056)
        b.damage(v, u, 1100, '攻击')
        v.give('圣甲气魄', 1, 150)
        b.end_phase()
        self.assertEqual((u.hp, v.hp), (0, 1800))

    def test_dragon_white_scale_fires_only_at_battle_end(self):
        for interrupted in (False, True):
            b, u, v = pair(4500)
            u.give('白色龙鳞', 3, removable=False)
            self.assertEqual(b.damage(v, u, 50, '固定'), 0)
            b.end_phase(interrupted=interrupted)
            self.assertEqual(v.hp, 1800 if interrupted else 1500)

    def test_losing_white_scale_on_switch_purges_foe(self):
        b = Battle([4500, 4797], [unit(3432, 1800, soul=748)])
        u, v = b.front(0), b.front(1)
        u.give('白色龙鳞', 3, removable=False)
        v.give('增伤', 2)
        b.change(v, 1)
        v.shield = v.cover = 100
        b.switch(0, 1)
        self.assertFalse(u.value('白色龙鳞'))
        self.assertEqual((v.up, v.value('增伤'), v.shield, v.cover), (0, 0, 0, 0))

    def test_star_transformation_does_not_count_as_a_fallen_ally(self):
        b = Battle([unit(4643, 1200), unit(4797, 1200)], [unit(3432, 1800, soul=748)])
        u, v = b.front(0), b.front(1)
        b.damage(v, u, 1200, '真实')
        b.resolve_ko()
        self.assertEqual((u.memory['消逝'], u.maxhp, b.party[0]['星执者']), (1, 0, 1200))
        w = b.front(0)
        hit(b, w, v, 29107)
        self.assertEqual((w.shield, w.cover), (0, 0))

    def test_star_successor_first_skill_keeps_damage(self):
        b = Battle([unit(4643, 1200)], [unit(3056, 10), unit(3432, 1500, soul=748)])
        c = b.execute(b.front(0), 37353, True)
        b.verdict(c)
        b.resolve_ko()
        w = b.front(1)
        attack = b.execute(w, 31090, True)
        self.assertGreater(attack.damage, 0)
        self.assertTrue(attack.hit_muted)
        self.assertFalse(b.execute(w, 31090, True).hit_muted)

    def test_mystic_entry_and_off_field_lock_both_block_attached_drops(self):
        # Glossary 277 explicitly includes drops while Mystic is off the field.
        for away in (False, True):
            with self.subTest(away=away):
                b = Battle([unit(4500, 1200)], [unit(4676, 2500), unit(3432, 2500, soul=748)])
                u = b.front(0)
                if away:
                    b.switch(1, 1)
                    b.turn += 2
                    b.start()
                    u.memory['蚩庸之锁'] = 2
                v = b.front(1)
                b.execute(u, 36634, True)
                self.assertEqual(v.down, 0)
                b.execute(u, 36633, True)
                self.assertFalse(v.status)
                self.assertTrue(b.execute(u, 28327, True).invalid)
                if away:
                    u.memory['蚩庸之锁'] = 0
                    b.execute(u, 36634, True)
                    self.assertEqual(v.down, 6)

    def test_mystic_soul_does_not_inherit_skill_overflow(self):
        b, u, v = pair(4676)
        b.start()
        v.memory['蚩庸之锁'] = 2
        b.trigger('after_turn', u, v)
        self.assertEqual(v.memory['蚩庸之锁'], 3)
        self.assertNotIn('降先制', v.effects)
        hit(b, u, v, 28809)
        penalty = v.effects['降先制']
        self.assertEqual((penalty.start, penalty.stop, penalty.value), (2, 4, 1))

    def test_alternative_moves_have_their_own_source_and_rewards(self):
        b, u, v = pair(4500, moves=[36635, 36636, 36637, 28327])
        hit(b, u, v, 36635)
        self.assertEqual(v.hp, 1800-300-360)
        b, u, v = pair(4676, moves=[24834, 19473, 37509, 28809])
        hit(b, u, v, 24834)
        self.assertEqual((u.value('圣甲气魄'), u.effects['圣甲气魄'].stop), (150, 4))
        hit(b, u, v, 19473)
        self.assertEqual((b.party[0]['后继护盾'], b.party[0]['后继封属']), (500, 3))
        self.assertNotIn('后继护罩', b.party[0])
        self.assertEqual(v.memory['蚩庸之锁'], 0)


@patch('pvp.engine.CURRENT_RULES', max(CURRENT_RULES, 14))
class ArmorEntryClock(unittest.TestCase):
    def test_2125_five_turns_feed_2527_on_the_default_fifth(self):
        for version in (13, 14):
            for entry in ('首发', '主动', '自动补位', '手动补位'):
                with self.subTest(version=version, entry=entry):
                    owner = dict(uid=4930, panel={'hp': 6000, 'spe': 1200})
                    team = [owner] if entry == '首发' else [unit(4422, 1), owner]
                    if entry == '手动补位':
                        team.append(3432)
                    game = Match(team, [unit(3056, 6000)], seed=1, rules_version=version)
                    if entry == '主动':
                        game.play('switch:1', 24779)
                    elif entry != '首发':
                        game.play(28090, 19366)
                        if entry == '手动补位':
                            game.play('switch:1', 'wait')
                    b = game.battle
                    self.assertEqual(b.front(0).uid, 4930)
                    shifted = version >= 14 and entry in ('自动补位', '手动补位')
                    for key in armor.MARKS:
                        side = 0 if key in (armor.GOLD, armor.ROCK) else 1
                        self.assertEqual(b.party[side][key], 6 if shifted else 5)
                    game.play(38485, 24779)
                    # Five remaining turns per mark yield four turns of protection.
                    # An active switch has already spent one turn on each mark.
                    self.assertEqual(b.party[0]['五行免粉'], 5 if shifted else 4)
                    replay = Match.replay(record(game))
                    self.assertEqual(replay.battle.snapshot(), b.snapshot())
                    self.assertEqual(replay.battle.rng.getstate(), b.rng.getstate())

    def test_2125_clear_during_replacement_neither_shortens_nor_stacks(self):
        for during_start in (False, True):
            b = Battle([4422, 4930], [3056], rules_version=14)
            b.front(0).hp = 0
            b.resolve_ko(during_start=during_start)
            u = b.front(0)
            self.assertEqual((b.turn, u.turn), (1, 1 if during_start else 2))
            due = u.turn + 4
            self.assertEqual(b.party[0][armor.GOLD], due)
            b.pp(u, -99, [38483])
            self.assertEqual(u.pp[38483], 5)
            self.assertEqual(b.party[0][armor.GOLD], due)
            self.assertEqual(sum('阵营获得金之肃革' in line for line in b.log), 1)
