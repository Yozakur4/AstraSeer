"""Teams, support and move effects outside the six most played species."""
import unittest
from unittest.mock import patch
from pvp import Battle
from pvp.session import Match
from pvp.state import CURRENT_RULES
from tests.pvp.test_pvp_kits import duel, unit
from tests.pvp.test_trial_session import record


class Serpent(unittest.TestCase):
    def test_snapshot_removes_boost_or_grants_priority(self):
        b, u, v = duel(unit(3673), unit(3432, soul=748))
        b.start()
        self.assertEqual(b.priority(0, 32336), u.skills[32336].priority+1)
        b.change(v, 2)
        b.turn += 1
        b.start()
        self.assertEqual((v.up, b.priority(0, 32336)), (0, u.skills[32336].priority))
        self.assertIn('睡眠', v.status)

    def test_turn_order_modifies_attack_damage(self):
        b, u, v = duel(unit(3673), unit(3432, soul=748))
        for first in (True, False):
            b.rng.seed(5)
            u.uses.clear()
            own = b.execute(u, 32336, first)
            if first:
                high = own.damage
            else:
                self.assertAlmostEqual(high, own.damage*1.5, delta=2)
        b.rng.seed(8)
        one = b.execute(v, 31090, True)
        b.rng.seed(8)
        two = b.execute(v, 31090, False)
        self.assertAlmostEqual(one.damage*2, two.damage, delta=1)

    def test_ignore_attack_immunity_and_clear_on_fall_at_battle_end(self):
        b = Battle([3673, 3788], [unit(3432, soul=748)])
        u, v = b.front(0), b.front(1)
        v.give('免攻', 2)
        c = b.execute(u, 32340, True)
        self.assertFalse(c.invalid)
        self.assertFalse(v.value('免攻'))
        b.cleanse(v)
        b.change(v, 1)
        b.damage(v, u, u.maxhp+1, '真实')
        b.end_phase()
        b.resolve_ko()
        self.assertEqual(v.up, 0)
        self.assertIn('睡眠', v.status)

    def test_fifth_scaling_and_reflect_penalties(self):
        b, u, v = duel(unit(3673), unit(3432, 10000, soul=748))
        b.change(u, -2, ('spe',))
        b.execute(u, 32336, True)
        self.assertEqual((u.up, v.stages['spe']), (6, -2))
        for rate in (2, 3, 4, 4):
            v.hp = v.maxhp
            c = b.execute(u, 32341, False)
            self.assertEqual(v.hp, v.maxhp-c.damage-(u.stat('spa')+u.stat('spe'))*rate//10)


class Monica(unittest.TestCase):
    def test_original_blessings_charge_and_spend(self):
        b, u, v = duel(unit(3711, soul=987), unit(3432, soul=748))
        self.assertEqual(u.memory['自然祝福'], 4)
        self.assertEqual(b.priority(0, 32516), u.skills[32516].priority+4)
        self.assertFalse(b.inflict(v, u, '中毒'))
        b.execute(u, 26358, True)
        b.end_phase()
        self.assertEqual(u.memory['自然祝福'], 3)
        b.execute(u, 32518, True)
        self.assertEqual(u.memory['自然祝福'], 0)
        self.assertEqual(sum(x == 0 for x in v.pp.values()), 3)

    def test_enter_restores_only_matching_empty_slots_and_grants_shelter(self):
        b = Battle([3432, 3711], [unit(4946)])
        p = b.front(0)
        p.pp[38551] = 0
        p.pp[25652] = 2
        b.switch(0, 1)
        u = b.front(0)
        self.assertEqual((p.pp[38551], p.pp[25652]), (20, 2))
        self.assertEqual(u.pp[38317], 0)
        self.assertEqual(p.memory['琼华之庇'], 1)
        self.assertIn(38317, b.actions(0))
        self.assertIn(38319, b.actions(0))
        b.pp(p, -99, [38551])
        self.assertEqual(p.pp[38551], 1)
        self.assertEqual(b.priority(1, 38536), 0)

    def test_intrinsic_zero_pp_stays_zero_half_limit_and_expiration(self):
        b, u, v = duel(unit(3711), unit(3432, 9000, soul=748))
        self.assertEqual(u.pp[38319], 0)
        b.change(u, -2)
        self.assertEqual(b.priority(0, 38318), 7)
        u.hp = 1003
        b.execute(u, 38318, True)
        self.assertEqual(u.hp, 3000)
        self.assertEqual(u.memory['宁界之律'], 2)
        self.assertTrue(v.value('属性命中失效'))
        self.assertFalse(v.value('封属'))
        self.assertIn('空定', v.status)
        u.memory['宁界之律'] = 0
        self.assertNotIn(38319, b.actions(0))

    def test_switch_response_to_no_choice_and_full_law_immunity(self):
        # Keep 雷伊 above the awakening threshold to isolate the switch response.
        b = Battle([3711], [3432, unit(4946, 1000)])
        u = b.front(0)
        b.step(38317, 'switch:1')
        self.assertEqual(u.memory['宁界之律'], 3)
        self.assertIn('沉默', b.front(1).status)
        u.memory['宁界之律'] = 5
        b.end_phase()
        self.assertEqual(u.memory['宁界之律'], 5)

    def test_boosted_purge_pp_combo_uses_pre_clear_state(self):
        b, u, v = duel(unit(3711), unit(3432, 9000, soul=748))
        b.change(v, 1)
        v.give('增伤', 2)
        u.hp = 300
        b.execute(u, 38317, True)
        self.assertEqual((u.hp, v.up, sum(v.pp.values())), (3000, 0, 0))
        self.assertIn('睡眠', v.status)
        self.assertTrue(v.value('封属'))


class Dragon(unittest.TestCase):
    def test_three_scales_wear_only_when_used(self):
        b, u, v = duel(unit(4500), unit(3432, soul=748))
        self.assertNotIn(28328, b.actions(0))
        self.assertTrue(all(u.memory[k+'色龙鳞'] for k in '红黄蓝'))
        self.assertEqual(b.damage(v, u, 123, '真实'), 123)
        v.give('增伤', 2)
        b.change(v, 1)
        v.shield = v.cover = 100
        self.assertFalse(b.damage(v, u, 200, '固定'))
        self.assertFalse(b.inflict(v, u, '烧伤'))
        self.assertFalse(b.change(u, -1))
        b.end_phase()
        b._defeated_at(survivors=True)
        self.assertFalse(v.value('增伤'))
        self.assertEqual(v.up, 0)
        self.assertEqual(v.shield+v.cover, 0)
        self.assertEqual(sum(u.memory[k+'色龙鳞'] for k in '红黄蓝'), 0)
        b.turn += 1
        b.start()
        self.assertIn(28328, b.actions(0))
        self.assertTrue(u.value('白色龙鳞'))
        self.assertEqual(b.damage(v, u, 200, '固定'), 0)
        self.assertEqual(b.damage(v, u, 200, '固定'), 0)
        b.end_phase()
        self.assertEqual(v.hp, 2700)
        b.execute(u, 28328, True)
        self.assertEqual((u.hp, u.pp[28328]), (u.maxhp, 1))
        self.assertFalse(u.value('白色龙鳞'))
        self.assertEqual(v.down, 6)

    def test_backpack_freezes_both_benches_and_persistent_colors(self):
        b = Battle([4500, 3432], [4946, 4766])
        u, v = b.front(0), b.front(1)
        b.damage(v, u, 200, '百分比')
        b.switch(0, 1)
        self.assertFalse(b.damage(u, b.teams[1][1], 100, '真实'))
        self.assertEqual(b.pp(u, -99), 0)
        b.switch(0, 0)
        b._defeated_at(survivors=True)
        self.assertTrue(u.memory['红色龙鳞'])
        self.assertTrue(u.memory['黄色龙鳞'])
        u.hp = 300
        b.execute(u, 28327, True)
        self.assertEqual((u.hp, u.stages['atk'], v.hp), (u.maxhp, 2, v.maxhp-300))

    def test_red_attacks_deal_bonus_and_yellow_inflicts_controls(self):
        b, u, v = duel(unit(4500), unit(3432, 5000, soul=748))
        c = b.execute(u, 36632, True)
        self.assertEqual(v.hp, 5000-c.damage-300-900)
        b.execute(u, 36633, True)
        self.assertEqual(len(v.status), 2)
        b.execute(u, 36634, True)
        self.assertEqual(v.stages['spe'], -2)


class Armor(unittest.TestCase):
    def test_backpack_marks_on_four_distinct_events(self):
        b = Battle([3432,4930], [4766,4946])
        u, v = b.front(0), b.front(1)
        b.pp(u, -99)
        self.assertEqual((b.party[0]['金之肃革'], u.pp[38551]), (5,5))
        self.assertFalse(b.inflict(v, u, '中毒', chance=.5))
        self.assertIn('木之伸曲', b.party[1])
        self.assertFalse(b.bench_target(b.teams[1][1], v))
        self.assertIn('水之掩藏', b.party[1])
        c = b.execute(u, 38552, True)
        self.assertTrue(c.invalid)
        self.assertIn('火土之烈岩', b.party[0])

    def test_entry_marks_and_mirror_failsafe(self):
        b, u, v = duel(unit(4930), unit(3432, soul=748))
        self.assertIn('金之肃革', b.party[0])
        self.assertIn('火土之烈岩', b.party[0])
        self.assertIn('木之伸曲', b.party[1])
        self.assertIn('水之掩藏', b.party[1])
        b.execute(u, 29419, True)
        self.assertIsNone(b.execute(v, 31090, False))
        b.cleanse(v)
        self.assertEqual(b.damage(v, u, 400, '固定'), 0)
        self.assertEqual(v.hp, 2600)
        u.give('封属', 2)
        u.hp = 100
        self.assertTrue(b.execute(u, 29419, True).invalid)
        self.assertEqual(u.hp, 2100)

    def test_fifth_locks_and_ignores_attack_immunity_twice(self):
        b = Battle([unit(4930),unit(4766)], [unit(3432, 7000, soul=748)])
        u, v = b.front(0), b.front(1)
        b.teams[0][1].hp -= 200
        b.execute(u, 29420, True)
        self.assertEqual(b.teams[0][1].hp, 2900)
        v.give('免攻', 3)
        self.assertFalse(b.execute(u, 38485, True).invalid)
        self.assertTrue(b.immune(u, '固定'))
        self.assertFalse(b.execute(u, 38484, True).invalid)
        self.assertTrue(b.execute(u, 38484, True).invalid)


class Machines(unittest.TestCase):
    def test_counter_uses_red_damage_and_one_hp_only_if_knockout(self):
        b, u, v = duel(unit(3056, 400), unit(3432, 600, soul=748))
        b.damage(v, u, 300, '攻击')
        b.damage(v, u, 220, '固定')
        self.assertEqual((u.hp, v.hp), (0, 300))
        b, u, v = duel(unit(3056, 400), unit(3432, 600, soul=748))
        b.damage(v, u, 700, '攻击')
        self.assertEqual((u.hp, v.hp), (1, 0))
        b.resolve_ko()
        self.assertEqual(b.winner, 0)

    def test_sustain_only_after_action_and_one_stay(self):
        b = Battle([unit(3056), unit(3432)], [unit(4946)])
        u = b.front(0)
        u.hp = 900
        b.end_phase()
        self.assertEqual(u.hp, 900)
        b.execute(u, 24780, True)
        b.end_phase()
        self.assertEqual(u.hp, 1900)
        b.switch(0, 1)
        b.switch(0, 0)
        b.end_phase()
        self.assertEqual(u.hp, 1900)

    def test_pickup_trigger_and_execution_after_hit(self):
        b, u, v = duel(unit(3056), unit(3432, 10000, soul=748))
        v.give('先制', 3)
        c = b.execute(u, 19369, True)
        self.assertEqual((u.stages['atk'],u.stages['spe']), (2,2))
        self.assertEqual(v.hp, v.maxhp-c.damage-c.damage*4//10)
        v.hp = 290
        b.execute(u, 19368, False)
        self.assertEqual(v.hp, 0)

    def test_compute_and_resonance_only_matching_traits(self):
        b = Battle([unit(4797, traits=['顽强']),3432], [unit(4946,traits=['顽强'])])
        b.start()
        u = b.front(0)
        self.assertEqual((u.memory['算力'],u.maxhp), (50,3300))
        self.assertTrue(u.temp['算力乱流'])
        self.assertFalse(u.charges['算力限制'])
        b.turn += 1
        b.start()
        self.assertEqual((u.memory['算力'],u.maxhp), (0,3300))
        b.switch(0,1)
        self.assertEqual(u.maxhp, 3000)

    def test_fifth_both_sides_emptied_before_applied(self):
        b, u, v = duel(unit(4797), unit(3432, 8000, soul=748))
        u.hp = 100
        b.change(v, 1)
        u.give('先制', 2)
        b.inflict(u, u, '流血')
        c = b.execute(u, 38020, True)
        self.assertEqual((c.damage, u.hp, u.status), (0,3000,{}))
        self.assertEqual(sum(u.pp.values())+sum(v.pp.values()), 0)
        self.assertFalse(u.value('先制'))
        self.assertEqual(v.down, 3)
        self.assertIn('臣服', v.status)
        self.assertEqual(b.actions(0), ['wait'])

    def test_blood_conversion_and_full_pay_distinct(self):
        b, u, v = duel(unit(4797), unit(3432, 6000, soul=748))
        b.execute(u, 29107, True)
        self.assertEqual(u.hp, 1500)
        self.assertIn('流血', v.status)
        b.execute(u, 38018, True)
        self.assertNotIn('流血', v.status)
        self.assertIn('诅咒', v.status)
        b.execute(u, 29107, True)
        self.assertEqual((u.hp, v.pp[31090]), (3000,3))


class Mystic(unittest.TestCase):
    def test_debut_seal_consumes_pp_and_reacts_to_chosen_move(self):
        b, u, v = duel(unit(4676), unit(3432, soul=748))
        c = b.execute(v, 25653, True)
        self.assertTrue(c.invalid)
        self.assertEqual(v.pp[25653], 4)
        self.assertEqual((v.down, v.hp), (2, 2000))
        self.assertFalse(v.up)
        self.assertEqual(v.charges['下击易伤'], 1)
        b.execute(v, 31090, True)
        self.assertEqual(u.down, 0)
        b.turn += 1
        b.start()
        self.assertEqual(b.priority(0, 37511), 1)
        self.assertTrue(u.value('必中'))

    def test_sacrifice_passes_shield_and_lock_decay(self):
        b = Battle([unit(4676), 3432], [unit(4946)])
        u, v = b.front(0), b.front(1)
        b.execute(u, 37510, True)
        self.assertEqual((u.hp, v.memory['蚩庸之锁']), (0,3))
        self.assertEqual(v.stage('acc'), -3)
        b.resolve_ko()
        w = b.front(0)
        self.assertEqual((w.shield,w.cover), (1500,1500))
        b.turn += 1
        b.start()
        self.assertTrue(b.execute(v, 29456, False).invalid)
        self.assertFalse(b.inflict(v, w, '烧伤'))
        b.finish_conditions()
        self.assertEqual(v.memory['蚩庸之锁'], 2)

    def test_overflow_nonremovable_down_and_attack_pp(self):
        b, u, v = duel(unit(4676), unit(3432, 12000, soul=748))
        v.memory['蚩庸之锁'] = 3
        b.execute(u, 28809, True)
        self.assertEqual(v.effects['降先制'].value, 1)
        b.execute(u, 28808, True)
        self.assertEqual(b.priority(0, 28808), u.skills[28808].priority+2)
        self.assertFalse(b.reverse_down(v))
        b.execute(u, 37511, True)
        self.assertTrue(all(v.pp[m.id] == 0 for m in v.skills.values() if m.attack))


@patch('pvp.engine.CURRENT_RULES', max(CURRENT_RULES, 14))
class MysticPriority(unittest.TestCase):
    @staticmethod
    def game(speed=500, experimental=False, version=14):
        mystic = dict(uid=4676, panel={'hp': 6000, 'spe': speed})
        # Keep the opponent alive through two drains and the attribute penalty.
        foe = dict(uid=3432, soul=748, panel={'hp': 6000, 'spe': 350}, resist={'百分比': 20})
        return Match([mystic], [foe], seed=17, experimental=experimental, rules_version=version)

    def test_fifth_after_28809_and_opposing_attack_in_both_orders(self):
        for experimental in (False, True):
            for speed, first, legacy in ((500, 0, (1, 0)), (180, 1, (2, 2))):
                for version in (13, 14):
                    with self.subTest(experimental=experimental, speed=speed, version=version):
                        game = self.game(speed, experimental, version)
                        b = game.battle
                        u = b.front(0)
                        self.assertEqual((u.soul, b.priority(0, 37511)), (1878, 0))
                        game.play(28809, 31090)
                        self.assertEqual(b.initiative[0], first)
                        second, third = (3, 2) if version == 14 else legacy
                        self.assertEqual(b.priority(0, 37511), second)
                        self.assertEqual(b.priority(0, 37509), 3 + second)
                        self.assertTrue(u.value('必中'))
                        game.play(37511, 25653)
                        self.assertEqual((b.turn, u.pp[37511], b.priority(0, 37511)), (3, 4, third))
                        self.assertFalse(u.value('必中'))
                        replay = Match.replay(record(game), experimental=experimental)
                        self.assertEqual(b.snapshot(), replay.battle.snapshot())
                        self.assertEqual(b.rng.getstate(), replay.battle.rng.getstate())

    def test_only_skill_or_only_soul(self):
        for own, opposing, bonus, sure in ((28809, 25653, 2, False), (37509, 31090, 1, True)):
            with self.subTest(own=own, opposing=opposing):
                game = self.game()
                game.play(own, opposing)
                b = game.battle
                self.assertEqual((b.priority(0, 37511), bool(b.front(0).value('必中'))), (bonus, sure))

    def test_purge_removes_skill_bonus_but_keeps_soul_priority_and_accuracy(self):
        for speed in (500, 180):
            with self.subTest(speed=speed):
                game = self.game(speed)
                game.play(28809, 31090)
                b = game.battle
                u = b.front(0)
                self.assertTrue(b.purge(u))
                self.assertEqual(b.priority(0, 37511), 1)
                self.assertTrue(u.value('必中'))
                self.assertFalse(b.purge(u))
                game.play(37511, 25653)
                self.assertEqual(b.priority(0, 37511), 0)
                self.assertFalse(u.value('必中'))


class Radiance(unittest.TestCase):
    def test_base_soul_revive_once_and_half_most_recent_red(self):
        b, u, v = duel(unit(3311, advanced=False), unit(3432, soul=748))
        self.assertIn(30469, u.pp)
        b.damage(v, u, 300, '攻击')
        b.damage(v, u, 200, '固定')
        c = b.execute(u, 30469, True)
        self.assertEqual(v.hp, v.maxhp-c.damage-150)
        b.change(v, 1)
        v.give('先制', 2)
        b.damage(v, u, 4000, '真实')
        self.assertEqual((u.hp, v.up, v.value('先制')), (3000, 0, 0))
        self.assertEqual(u.element, '远古圣灵')
        self.assertEqual(b.execute(u, 30469, True).power, 320)
        b.damage(v, u, 4000, '真实')
        self.assertEqual(u.hp, 0)

    def test_advanced_light_layers_once_per_skill_and_form(self):
        b = Battle([unit(3311), 3432],[unit(3432, 9000, soul=748), 4946])
        u, v = b.front(0), b.front(1)
        for sid in (38633, 38633, 29506, 29507):
            b.execute(u, sid, True)
        self.assertEqual(u.memory['神途之熠'], 6)
        b.inflict(u, u, '流血')
        b.damage(v, u, 5000, '真实')
        self.assertEqual((u.hp, u.element, u.memory['神途之熠']), (3000,'神灵',7))
        self.assertNotIn('流血',u.status)
        for s in (0,1):
            self.assertNotIn('switch:1', b.actions(s))
        u.pp[38635] = 0
        self.assertIn(38635, b.actions(0))
        v.cover = 500
        self.assertEqual(b.damage(u, v, 100, '百分比'), 100)
        self.assertEqual(v.cover, 500)
        b.turn += 1
        b.start()
        self.assertEqual(u.memory['神途之熠'], 3)
        for _ in range(2):
            b.turn += 1
            b.start()
        self.assertEqual(u.element,'远古圣灵')
        self.assertIn('switch:1', b.actions(1))

    def test_extra_fifth_stacks_effects_without_spending_component_skills(self):
        b, u, v = duel(unit(3311), unit(3432, 9000, soul=748))
        u.memory['神途之熠'] = 7
        b.change(v, 2)
        v.give('先制', 2)
        u.hp = 500
        c = b.execute(u, 38635, True)
        self.assertEqual((c.power, u.hp, v.up), (180, 3000, 0))
        self.assertTrue(v.value('禁疗'))
        self.assertFalse(v.value('先制'))
        self.assertEqual(sum(u.uses.values()), 1)
        self.assertTrue(u.value('免异常'))


class Ancient(unittest.TestCase):
    def test_entry_checks_alive_and_dead_at_thresholds(self):
        b = Battle([3524, 4946, 4766], [3432])
        u = b.front(0)
        self.assertEqual((u.shield, u.charges['破晓'], u.charges['抵暴']), (300,1,1))
        b.switch(0,1)
        u1 = b.front(0)
        u1.hp = 0
        u1.out = True
        b.switch(0,0)
        self.assertEqual((u.shield,u.charges['抵暴']), (200,0))
        self.assertEqual(u.charges['古龙增伤'],1)

    def test_same_category_recovers_pp_and_different_category_siphons(self):
        b, u, v = duel(unit(3524), unit(3432, 10000, soul=748))
        v.pp.update(dict.fromkeys(v.pp,0))
        u.hp = 1000
        b.step(38074,'wait')
        self.assertEqual(u.memory['逆命之威'],1)
        self.assertEqual(b.priority(0,38075), u.skills[38075].priority+1+2)
        before = u.pp[38074]
        b.step(38075,'wait')
        self.assertEqual(u.pp[38074],before+1)
        self.assertEqual(v.memory['荒古之慑'],1)
        b.change(u,-1,('spe',))
        self.assertEqual(u.stage('spe'),1)
        before = v.hp
        b.step(29142,'wait')
        self.assertLessEqual(v.hp, before-1000)

    def test_mark_hurts_the_replacement_and_older_form_shield(self):
        b = Battle([unit(3524, soul=832)], [unit(3432),unit(4946)])
        u, v = b.front(0),b.front(1)
        v.memory['荒古之慑'] = 2
        b.switch(1,1)
        self.assertEqual(b.front(1).hp, 2730)
        self.assertEqual((u.shield, u.charges['减半']), (100,2))
        self.assertIn(31570,u.pp)

    def test_multihit_bypasses_shield_and_disables_missed_threshold(self):
        b, u, v = duel(unit(3524), unit(3432, 10000, soul=748))
        v.shield = 700
        u.give('先制',2,6)
        c = b.execute(u,38075,True)
        self.assertEqual((c.hits, v.shield), (5,700))


class EmperorBlade(unittest.TestCase):
    def test_entry_caps_damage_then_stacks_and_exhausts(self):
        b = Battle([unit(4903), 3432], [unit(3432, soul=748)])
        b.start()
        u,v = b.front(0),b.front(1)
        self.assertEqual(v.down,3)
        self.assertEqual(b.damage(v,u,1200,'攻击'),750)
        for _ in range(2):
            b.switch(0,1)
            b.switch(0,0)
        self.assertTrue(u.value('帝录增伤'))
        self.assertTrue(u.value('免暴'))
        for _ in range(4):
            b.switch(0,1)
            b.switch(0,0)
        self.assertFalse(u.value('帝录增伤'))
        self.assertFalse(u.value('免暴'))

    def test_low_power_double_and_red_zero_absorb(self):
        b,u,v = duel(unit(4903), unit(3432, soul=748))
        u.hp = 1100
        b.turn += 1
        b.start()
        self.assertEqual(b.priority(0,38392),1)
        v.give('免攻击',1)
        c = b.execute(u,38392,True)
        self.assertEqual((c.power,c.damage), (u.skills[38392].power*2,0))
        self.assertEqual((v.hp, u.hp), (0,3000))

    def test_fifth_pp_delta_and_reverse(self):
        b, u, v = duel(unit(4903),unit(3432, soul=748))
        v.pp[31091] = 1
        self.assertEqual(b.priority(0,29351), u.skills[29351].priority+u.pp[38393]-1)
        b.change(u,-1,('spa',))
        b.change(v,2,('def',))
        self.assertEqual(b.priority(0,38393),3)
        b.execute(u,38393,True)
        self.assertEqual((u.down, u.stages['def'],v.stages['def']), (0,2,-2))
        self.assertTrue(u.value('免弱化'))


class Forest(unittest.TestCase):
    def test_enemy_choice_gates_cap_or_immunities(self):
        b, u, v = duel(unit(3613), unit(3432, soul=748))
        b.trigger('selected', u, 37193, 31090)
        self.assertEqual(sum(n == 0 for n in v.pp.values()),1)
        self.assertEqual(b.damage(v,u,1800,'攻击'),1000)
        b.turn += 1
        b.start()
        b.trigger('selected', u, 37193, 25653)
        self.assertFalse(b.inflict(v,u,'睡眠'))
        self.assertFalse(b.change(u,-1))
        b.trigger('selected', u, 37193, 'switch:1')
        self.assertEqual(u.memory['灵茉之芯'],1)

    def test_death_blessing_temporary_max_survives_switch(self):
        b = Battle([unit(3613), unit(3432, soul=748), 4946], [4766])
        u, v = b.front(0), b.front(1)
        u.memory['灵茉之芯'] = 2
        b.damage(v, u, 4000, '真实')
        b.resolve_ko()
        self.assertEqual(b.actions(0), ['switch:1', 'switch:2'])
        b.step('switch:1', 'wait')
        first = b.front(0)
        self.assertEqual((first.shield, first.cover, first.maxhp), (500,500,3500))
        self.assertEqual(b.turn, 2)
        self.assertTrue(b.immune(first, '异常'))
        b.switch(0,2)
        self.assertEqual(first.maxhp,3500)
        b.turn = 5
        b.start()
        self.assertEqual(first.maxhp,3000)

    def test_cover_pp_and_first_attack_block(self):
        b,u,v = duel(unit(3613), unit(3432, 9000, soul=748))
        b.execute(u, 37193, True)
        self.assertEqual((u.cover, v.down), (300,6))
        u.pp[37195] = 0
        b.damage(v, u, 300, '固定')
        self.assertEqual(u.pp[37195], u.skills[37195].pp)
        b.execute(u,37194,True)
        self.assertEqual(b.execute(v,31090,False).damage,0)

    def test_full_three_core_chained_ailments(self):
        b, u, v = duel(unit(3613), unit(3432, 10000, soul=748))
        v.give('免攻', 2)
        u.memory['灵茉之芯'] = 3
        self.assertFalse(b.execute(u,37195,True).invalid)
        self.assertTrue({'感染','中毒','睡眠','寄生'} <= v.status.keys())


class Chaos(unittest.TestCase):
    def test_entry_and_persistent_equalization(self):
        b = Battle([4946,3414], [unit(3432, soul=748)])
        v = b.front(1)
        b.change(v,2)
        b.switch(0,1)
        u = b.front(0)
        self.assertEqual(v.up,0)
        self.assertTrue(b.execute(v,25653,False).invalid)
        b.change(v,2)
        self.assertEqual(v.up,0)
        b.change(u,1)
        v.effects.clear()
        b.change(v,3)
        self.assertEqual(v.stages['def'],1)
        u.hp = 100
        b.end_phase()
        self.assertEqual(u.hp,100+u.maxhp//3)

    def test_fifth_matches_all_stages_and_verdict(self):
        b,u,v = duel(unit(3414),unit(3432, 8000, soul=748))
        c = b.execute(u,30995,True)
        self.assertEqual(v.hp,8000-c.damage-720)
        b.verdict(c)
        self.assertEqual(u.effects['先制'].value,2)
        v.shield = 300
        b.execute(u,25604,True)
        self.assertFalse(v.shield)
        self.assertEqual(v.down,6)

    def test_chaos_guard_is_one_or_half_damage(self):
        for seed in (1, 2):
            b, u, v = duel(unit(3414), unit(3432, soul=748),seed=seed)
            b.start()
            c = b.execute(v,31090,True)
            if seed == 1:
                self.assertTrue(c.damage_guard)
                self.assertFalse(c.invalid)
                self.assertEqual(c.damage, 0)
                self.assertGreater(b.execute(v,31090,False).damage, 0)
            else:
                self.assertEqual(c.damage, c.raw//2)


class Constellation(unittest.TestCase):
    def test_unique_highest_status_replaces_accepted_status_only(self):
        b = Battle([unit(3432, soul=748), unit(4643, resist={'睡眠': 65, '中毒': 50, '暴击': 80})], [4766])
        u, v = b.front(0), b.front(1)
        self.assertEqual(b.party[0]['星执'], '睡眠')
        self.assertTrue(b.inflict(v,u,'睡眠'))
        self.assertEqual(u.status, {'星赐':4})
        b = Battle([unit(4643, resist={'睡眠': 60,'中毒': 60})], [4766])
        self.assertFalse(b.party[0].get('星执'))

    def test_energy_uses_percent_then_minimum_and_expires(self):
        b = Battle([unit(4643,1200), unit(3432, 3000, soul=748)],[unit(4946,9000)])
        u, v = b.front(0), b.front(1)
        b.damage(v,u,1500,'真实')
        b.resolve_ko()
        w = b.front(0)
        self.assertEqual(b.party[0]['星执者'],1200)
        b.turn += 1
        b.start()
        self.assertTrue(b.inflict(v,w,'麻痹'))
        self.assertIn('星赐',w.status)
        self.assertNotIn('麻痹',w.status)
        w.hp = 1200
        c = b.execute(w,31090,True)
        self.assertEqual(v.hp,9000-c.damage-180)
        self.assertEqual(b.party[0]['星执者'],1020)
        b.team_phase()
        self.assertEqual(w.hp,1353)
        self.assertEqual(b.party[0]['星执者'],867)
        b.party[0]['星执者'] = 100
        b.team_phase()
        self.assertEqual((w.hp,b.party[0].get('星执者',0)), (1453,0))

    def test_control_record_adds_heal_and_only_red_converts(self):
        b,u,v = duel(unit(4643, resist={'疲惫':65}),unit(3432, soul=748))
        u.hp = 1000
        b.execute(u,28722,True)
        self.assertEqual(b.damage(v,u,100,'固定'),100)
        self.assertEqual(b.damage(v,u,100,'攻击'),0)
        self.assertEqual(u.hp,1000)
        b.end_phase()
        self.assertEqual((u.hp, v.hp),(1240,2760))
        b.execute(u,28723,True)
        self.assertEqual(u.stages['atk'],2)


class Captain(unittest.TestCase):
    def test_defenses_healing_and_first_enemy_action(self):
        b, u, v = duel(unit(4510),unit(3432, soul=748))
        self.assertEqual((u.stat('def'),u.stat('spd')), (min(u.stat('atk'),u.stat('spa')),)*2)
        v.hp = 1200
        self.assertEqual(b.heal(v,600),300)
        c = b.execute(v,31090,True)
        self.assertTrue(u.charges['拥君之盾'])
        self.assertEqual(c.damage,0)
        self.assertLess(u.shield,300)
        self.assertFalse(b.inflict(v,u,'臣服'))
        b.execute(u,28316,False)
        self.assertEqual(u.cover,300)
        self.assertFalse(b.inflict(v,u,'麻痹'))

    def test_sacrifice_restores_successor_and_inherits_two_buffs(self):
        b = Battle([unit(4510),unit(4946)],[unit(3432, soul=748)])
        u,v = b.front(0),b.front(1)
        w = b.teams[0][1]
        w.hp=100
        w.pp[38536] = 0
        b.execute(u,28316,True)
        b.change(v,1)
        v.give('先制',3)
        b.execute(u,28318,False)
        self.assertEqual(u.hp,0)
        b.resolve_ko()
        self.assertEqual((w.hp,w.pp[38536]),(w.maxhp,20))
        b.turn += 1
        b.start()
        v.hp = 1000
        self.assertEqual(b.heal(v,600),0)
        self.assertEqual(b.damage(w,v,100,'固定'),150)
        self.assertEqual(b.party[0]['继承拥君'],3)

    def test_no_action_opens_both_following_round(self):
        b = Battle([unit(4510)], [unit(3432),unit(4946)])
        u = b.front(0)
        b.step(36614,'switch:1')
        b.start()
        self.assertTrue(u.charges['拥君之盾'])
        self.assertTrue(u.charges['绝缘之罩'])
