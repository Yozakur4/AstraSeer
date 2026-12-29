"""Coverage and isolation of the 241-pet catalogue and its original 120-pet comparison set."""
import json
import unittest
from unittest.mock import patch

from pvp import Battle, trial_effects, trial_souls
from pvp.catalog import DEFAULT, data, loadout, profile, skill
from pvp.session import Match, canonical
from pvp.state import CURRENT_RULES, Cast, Unit
from pvp.terms import ROOT, combat, explain, references, trigger_tag, trial_table
from pvp.trial import missing, skill_detail, skill_note, soul_note
from pvp.trial_effects import covered, used
from tools import audit_trial


class TrialReport(unittest.TestCase):
    def test_expanded_tags_are_reported_outside_effect_coverage(self):
        report = audit_trial.report()
        self.assertNotIn('扩展 121 只的 SeerAPI 分类标签', audit_trial.report(ranked_only=True))
        self.assertEqual('当前版本尚未启用规则 14' in report, CURRENT_RULES < 14)
        self.assertIn('从 117 枚增加到 143 枚', report)
        self.assertIn('1257、1920、2133 仍待核', report)
        for change in ('双魔盾', '处决印记', '穿限攻击', '虚拟烧伤', '洞见 37989', '681 的必中仅限攻击技能',
                       '武诛', '分别计时', '帝皇铠甲第五', '1767 [0]', '疲惫时长暂按 1 回合'):
            self.assertIn(change, report.split('## 规则 14 的结算变化')[1])
        for row in ('默认技能位 | 604 / 605 | 99.83%', '默认第五技能位 | 121 / 121 | 100.00%',
                    '全部持有者与技能组合 | 2069 / 2355 | 87.86%', '按技能编号去重 | 1814 / 1957 | 92.69%',
                    '魂印 | 146 / 146 | 100.00%'):
            self.assertIn(f'| {row} |', report)

    def test_rule14_settlement_changes_do_not_create_new_coverage(self):
        trial = {uid: pet for uid, pet in data(experimental=True).items() if uid not in DEFAULT}
        moves = {m['id'] for pet in trial.values() for m in pet['skills']}
        for mid in moves:
            self.assertEqual(covered(mid, rules_version=13), covered(mid, rules_version=14), mid)
        self.assertEqual(trial_souls.partial_for(13).keys(), trial_souls.partial_for(14).keys())
        for soul, text in ((2009, '正防御等级'), (1920, '分别计时'),
                           (1904, '仅减攻击伤害'), (1816, '补位后首回合')):
            self.assertNotIn(text, explain('soul', soul, rules_version=13))
            self.assertIn(text, explain('soul', soul, rules_version=14))

    def test_rule_five_counts_a_split_hit_and_verdict_once(self):
        report = audit_trial.report(ranked_only=True)
        self.assertEqual('规则 5 候选待联调' in report, CURRENT_RULES < 5)
        for row in ('默认配招 | 898 / 1682 | 1563 / 1682 | +665',
                    '默认第五技能 | 160 / 352 | 307 / 352 | +147',
                    '全部可选招式 | 2022 / 3380 | 3177 / 3380 | +1155',
                    '部分接入魂印 | 11 | 126 | +115',
                    '883 降低下只出战精灵最大体力 | 3 | 1 | 3',
                    '1709 百分比附伤与未击败回血 | 3 | 3 | 5'):
            self.assertIn(f'| {row} |', report)
        self.assertIn('列有普通效果的属性技能共 195 招，195 招至少有一个处理分支', report)
        for uid, sid in ((3437, 31117), (4717, 37752)):
            self.assertTrue(missing(uid, sid, rules_version=4))
            self.assertFalse(missing(uid, sid, rules_version=5))
        for uid, sid, eid in ((4258, 27680, '164'), (4942, 38524, '1959'), (4329, 36696, '1959')):
            self.assertIn(eid, missing(uid, sid, rules_version=4))
            self.assertNotIn(eid, missing(uid, sid, rules_version=5))

    def test_rules_five_additions_stay_with_trial_learnsets(self):
        moves = {m['id'] for uid, pet in data(experimental=True).items() if uid not in DEFAULT
                 for m in pet['skills']}
        changed = []
        baseline = {sid for pet in trial_table(ranked_only=True)['pets'].values() for sid, *_ in pet['moves']}
        for key in references()['skills']:
            sid = int(key)
            previous, candidate = (covered(sid, rules_version=v) for v in (4, 5))
            if previous != candidate:
                self.assertIn(sid, moves)
                for (eid, _), old, new in zip(references()['skills'][key], previous, candidate, strict=True):
                    if old != new:
                        self.assertTrue(new)
                        changed.append((sid, eid))
        original = [(s, e) for s, e in changed if s in baseline]
        self.assertEqual((len(original), len({s for s, _ in original}), len({e for _, e in original})),
                         (1155, 742, 773))
        self.assertEqual((len(changed), len({s for s, _ in changed}), len({e for _, e in changed})),
                         (1244, 828, 773))

    def test_five_engine_effects_are_a_subset_of_rule_four(self):
        report = audit_trial.report(ranked_only=True)
        self.assertEqual('实际伤害和消回合回调待联调' in report, CURRENT_RULES < 4)
        for eid, expected in ((697, (4, 1, 8)), (1874, (5, 0, 6)), (1767, (3, 0, 3)),
                              (1304, (5, 1, 5)), (1400, (4, 0, 5))):
            line, = (s for s in report.splitlines() if s.startswith(f'| {eid} '))
            self.assertEqual(tuple(map(int, line.split('|')[2:5])), expected)

    def test_rules_four_delta_excludes_pending_clauses_and_unreleased_totals(self):
        report = audit_trial.report(ranked_only=True)
        self.assertEqual('规则 4 候选待联调' in report, CURRENT_RULES < 4)
        self.assertIn('| 默认配招 | 802 / 1682 | 898 / 1682 | +96 |', report)
        self.assertIn('| 默认第五技能 | 123 / 352 | 160 / 352 | +37 |', report)
        self.assertIn('| 全部可选招式 | 1900 / 3380 | 2022 / 3380 | +122 |', report)
        self.assertIn('| 部分接入魂印 | 6 | 11 | +5 |', report)
        for uid, sid, eid in ((4706, 28886, 2237), (4872, 38275, 1963), (13311, 38625, 1962),
                              (4000, 29371, 697), (4468, 36391, 1767)):
            self.assertIn(str(eid), missing(uid, sid, rules_version=4))
        for uid, sid in ((3577, 31847), (4355, 35797), (4732, 37815), (4358, 38358)):
            self.assertTrue(missing(uid, sid, rules_version=3))
            self.assertFalse(missing(uid, sid, rules_version=4))
            self.assertIn(f"{data(experimental=True)[uid]['name']} {sid}", report)

    def test_jetro_fifth_note_and_effects_follow_replay_version(self):
        from tests.pvp.test_trial_session import record
        for version in range(1, min(CURRENT_RULES, 4)+1):
            m = Match([4358], [dict(uid=2724, panel={'hp': 3000})],
                      experimental=True, seed=1, rules_version=version)
            m.play(38358, 17226)
            action = m.steps[0]['actions'][0]
            self.assertEqual('未实现 2349、547、1953、1773' in action, version < 4)
            self.assertEqual('魂印 1905 部分接入' in action, version == 4)
            for side in (0, 1):
                self.assertEqual('超频' in m.battle.front(side).status, version == 4)
            saved = record(m)
            if version == 1:
                del saved['setup']['rules_version']
            replay = Match.replay(saved, experimental=True)
            self.assertEqual(replay.battle.snapshot(), m.battle.snapshot())

    def test_unseen_signatures_and_wrong_tags_stay_out_of_rules_four(self):
        sid = 990038358
        rows = [[2349, [1]], [547, [35, 3]], [165, [1, 2]], [1756, [100, 8]], [1040, [80, 7, 1]]]
        try:
            with patch.dict(references()['skills'], {str(sid): rows}), \
                 patch.object(trial_effects, 'trigger_tag', side_effect=lambda e: (
                     'iconInherent' if e == 1040 else trigger_tag(e))):
                self.assertEqual(covered(sid, rules_version=4), (False,)*len(rows))
        finally:
            trial_effects._plan.cache_clear()

    def test_phase_counts_are_separate_from_current_totals_until_dispatch(self):
        report = audit_trial.report(ranked_only=True)
        self.assertEqual('规则 3 候选待联调' in report, CURRENT_RULES < 3)
        for phase, counts in (('击败判定', (28, 18, 34)), ('回合结束', (5, 1, 10)), ('先制计算', (11, 3, 14))):
            row, = (line for line in report.splitlines() if line.startswith(f'| {phase} |'))
            self.assertEqual(tuple(map(int, row.split('|')[3:6])), counts)
        for sid, eid in ((38009, 2105), (36391, 1767), (38541, 1156)):
            index, = (i for i, (code, _) in enumerate(references()['skills'][str(sid)]) if code == eid)
            self.assertFalse(covered(sid, rules_version=3)[index])

    def test_historical_coverage_repeats_without_leaking_newer_skill_or_soul_notes(self):
        original = trial_table(ranked_only=True)['pets']
        pool = {uid: p for uid, p in data(experimental=True).items()
                if uid not in DEFAULT and str(uid) in original}
        defaults = {m.id: m for uid in pool for m in loadout(uid, experimental=True)}
        groups = (defaults, {s for s, m in defaults.items() if m.fifth},
                  {m['id'] for p in pool.values() for m in p['skills']})
        for version, totals in ((4, (898, 160, 2022)), (2, (758, 101, 1842)), (1, (673, 84, 1748)),
                                (3, (802, 123, 1900)), (2, (758, 101, 1842))):
            counts = tuple(sum(sum(covered(s, rules_version=version)) for s in ids) for ids in groups)
            self.assertEqual(counts, totals)
        for version in (3, 1, 2, 3):
            old = version < 3
            self.assertEqual('1821' in missing(3541, 38372, rules_version=version), old)
            self.assertEqual('433' in skill_detail(3577, 26032, rules_version=version), old)
            self.assertEqual('2302' in skill_note(4933, 38492, rules_version=version), old)
            text = explain('skill', 38372, rules_version=version)
            self.assertIn('效果 1821 · 命中 · 新增精灵'+('未实现' if old else '已接入'), text)
            for uid, soul in ((4605, 1810), (4732, 1930)):
                self.assertEqual('部分接入' in soul_note(uid, soul, rules_version=version), not old)
                self.assertEqual('部分接入' in explain('soul', soul, rules_version=version), not old)
            self.assertEqual('形态免弱化' in soul_note(3577, 881, rules_version=version), not old)
            self.assertEqual('光之惩戒形态与圣光祝福' in soul_note(3577, 881, rules_version=version),
                             version == 2)
        self.assertEqual(trial_souls.PARTIAL, trial_souls.partial_for(CURRENT_RULES))

    def test_partial_souls_are_identified_separately_from_skill_coverage(self):
        from pvp.trial_souls import PARTIAL
        report = audit_trial.report()
        ranked = audit_trial.report(ranked_only=True)
        original = trial_table(ranked_only=True)['pets']
        self.assertEqual(ranked.count('（部分接入）'),
                         sum(str(mark.owner) in original for mark in PARTIAL.values()))
        self.assertNotIn('soulmark/2008)', ranked)
        self.assertIn('soulmark/2008)', report)
        self.assertIn(f'{len(PARTIAL)} 个仅部分接入', report)
        self.assertEqual(report.count('（部分接入）'), len(PARTIAL))
        for sid, mark in PARTIAL.items():
            self.assertEqual(references()['souls'][str(sid)], [mark.eid, list(mark.expected)])
            self.assertIn(f'| {mark.eid} | {mark.active} | {mark.missing} |', report)

    def test_coverage_includes_separate_default_fifth_subset(self):
        lines = audit_trial.report().splitlines()
        self.assertIn('## 默认配招高频缺失词条', lines)
        trial = {uid: p for uid, p in data(experimental=True).items() if uid not in DEFAULT}
        defaults = [m for uid in trial for m in loadout(uid, experimental=True)]
        groups = {
            '默认配招': {m.id for m in defaults},
            '默认第五技能': {m.id for m in defaults if m.fifth},
            '全部可选招式': {m['id'] for p in trial.values() for m in p['skills']},
        }
        for label, ids in groups.items():
            total = sum(len(references()['skills'][str(sid)]) for sid in ids)
            done = sum(sum(covered(sid)) for sid in ids)
            row = f'| {label} | {len(ids)} | {done} / {total} | {total-done} | {done/total:.2%} |'
            self.assertIn(row, lines)

    def test_frequent_missing_counts_rows_once_per_skill_and_all_owners(self):
        rows = {'1': [[20, []], [20, []], [10, []], [30, []], [30, []], [30, []]],
                '2': [[20, []], [20, []], [10, []], [10, []], [10, []], [30, []], [40, []]],
                '3': [[40, []]] * 4}
        flags = {1: (False,) * 6, 2: (False,) * 5 + (True, False), 3: (False,) * 4}
        owners = {1: {1, 2}, 2: {1}, 3: {3}}
        with patch.object(audit_trial, 'references', return_value={'skills': rows}), \
             patch.object(audit_trial, 'covered', side_effect=flags.__getitem__):
            ranked = audit_trial.frequent_missing(owners, {2})
        self.assertEqual(ranked, [(40, 5, 1, 2), (10, 4, 3, 2), (20, 4, 2, 2)])


class TrialAttackSouls(unittest.TestCase):
    @staticmethod
    def attack(uid, mid, damage, soul=None, **flags):
        b = Battle([dict(uid=uid, soul=soul, panel={'hp': 1800})],
                   [dict(uid=2724, panel={'hp': 1200})], experimental=True, audit=True,
                   rules_version=4 if uid in (3577, 3739) else CURRENT_RULES)
        u, v = b.front(0), b.front(1)
        u.hp = 500
        return b, Cast(u, v, u.skills[mid], True, damage=damage, **flags)

    def test_oscar_recovery_and_one_turn_bonus_for_each_version(self):
        for soul, bonus in ((740, .5), (1030, 1)):
            for damage in (598, 600):
                with self.subTest(soul=soul, damage=damage):
                    b, c = self.attack(3425, 31056, damage, soul)
                    u = c.user
                    u.give('禁疗', 3)
                    used(b, c)
                    self.assertEqual(u.hp, 500+damage//2)
                    self.assertFalse(u.value('增伤'))
                    b.purge(u)
                    u.turn += 1
                    self.assertEqual(u.value('增伤'), bonus if damage < 600 else 0)
                    used(b, c)
                    self.assertEqual(u.hp, 500+damage//2+(damage if damage < 600 else damage//2))
                    u.turn += 1
                    self.assertFalse(u.value('增伤'))
        b, c = self.attack(3425, 31056, 600)
        c.user.hp = 1799
        used(b, c)
        c.user.turn += 1
        self.assertEqual(c.user.value('增伤'), 1)

    def test_attack_thresholds_are_strict_and_use_different_damage_kinds(self):
        for uid, mid, threshold in ((3577, 31846, 280), (3739, 32664, 300)):
            for delta in (-1, 0, 1):
                with self.subTest(uid=uid, delta=delta):
                    b, c = self.attack(uid, mid, threshold+delta)
                    u, v = c.user, c.target
                    v.resist.update(固定=20, 百分比=25)
                    used(b, c)
                    if uid == 3577:
                        self.assertEqual(v.hp, 900 if delta else 1200)
                        self.assertEqual(u.hp, 800 if delta < 0 else 500)
                    else:
                        self.assertEqual((u.hp, v.hp), (740, 960) if delta > 0 else (500, 1200))
                    self.assertFalse(v.value('封属') or u.value('必暴'))
                    u.turn += 1
                    v.turn += 1
                    self.assertEqual(bool(v.value('封属')), uid == 3577 and delta > 0)
                    self.assertEqual(bool(u.value('必暴')), delta < 0)

    def test_soul_requires_positive_attack_damage_and_correct_owner_and_eid(self):
        for uid, atk, status in ((3577, 31846, 26032), (3425, 31056, 25635), (3739, 32664, 26426)):
            for mid, damage, flags in ((status, 400, {}), (atk, 0, {}), (atk, 200, {'missed': True}),
                                       (atk, 400, {'invalid': True})):
                b, c = self.attack(uid, mid, damage, **flags)
                before = b.snapshot()
                used(b, c)
                self.assertEqual(b.snapshot(), before)
        for key in ('uid', 'soul', 'soul_eid', 'trial_only'):
            b, c = self.attack(3577, 31846, 100)
            setattr(c.user, key, 0)
            before = b.snapshot()
            used(b, c)
            self.assertEqual(b.snapshot(), before)

    def test_real_attack_and_audit_distinguish_partial_soul_from_skill(self):
        b, c = self.attack(3577, 31846, 0)
        c.user.give('必中', 1)
        attack = b.execute(c.user, c.id, True)
        self.assertGreater(attack.damage, 0)
        self.assertEqual(c.target.hp, 1200-attack.damage-400)
        rules = [r for r in b.ledger.report(b)['rules'] if r.get('soul') == 881]
        self.assertEqual([r['eid'] for r in rules], [1164])
        for uid, soul in ((3425, 740), (3425, 1030), (3577, 881), (3739, 1017)):
            self.assertIn('部分接入', soul_note(uid, soul))
            self.assertIn('未实现', explain('soul', soul))
            self.assertIn('部分接入', explain('soul', soul))
        self.assertIn('未实现', soul_note(4586, 1791))
        self.assertIn('未实现', soul_note(4586, 881))
        self.assertEqual(soul_note(4950, 2149), '')

    def test_next_turn_soul_bonus_does_not_remove_an_existing_longer_effect(self):
        for damage, key in ((281, '封属'), (279, '必暴')):
            b, c = self.attack(3577, 31846, damage)
            unit = c.target if damage > 280 else c.user
            unit.give(key, 3)
            used(b, c)
            self.assertTrue(unit.value(key))
            unit.turn += 2
            self.assertTrue(unit.value(key))


class TrialStandingSouls(unittest.TestCase):
    @staticmethod
    def setup_cast(uid, mid, allies=(), version=3):
        b = Battle([uid, *allies], [2724], experimental=True, audit=True, rules_version=2)
        b.rules_version = version
        u = b.front(0)
        return b, Cast(u, b.front(1), u.skills[mid], True, power=u.skills[mid].power)

    def test_1810_uses_battle_clock_and_grants_priority_to_status_moves_too(self):
        for turn in (1, 9, 10, 19, 20):
            for mid in (37132, 28610):
                b, c = self.setup_cast(4605, mid)
                b.turn = turn
                before = b.snapshot(), b.rng.getstate(), list(b.log)
                for _ in range(2):
                    self.assertEqual(trial_effects.priority_bonus(b, c.user, mid), turn//10)
                self.assertEqual((b.snapshot(), b.rng.getstate(), b.log), before)
                trial_effects.prepare(b, c)
                self.assertEqual(c.power, 85+5*turn if mid == 37132 else 0)

    def test_881_priority_is_bound_to_the_form_and_never_added_to_older_rules(self):
        for version in (1, 2, 3):
            b, c = self.setup_cast(3577, 31846, version=version)
            for mid in c.user.skills:
                self.assertEqual(trial_effects.priority_bonus(b, c.user, mid), int(version == 3))
        c.user.soul_eid = 0
        self.assertEqual(trial_effects.priority_bonus(b, c.user, c.id), 0)

    def test_1930_counts_other_living_slots_and_heals_once_after_damage(self):
        b, c = self.setup_cast(4732, 37813, (4950, 3577, 4605, 4808))
        u, pair, _, fallen, gone = b.teams[0]
        self.assertIsNotNone(pair.reserve)
        fallen.hp, gone.memory['消逝'] = 0, 1
        u.hp = 100
        u.give('禁疗', 1)
        c.damage = 399
        trial_effects.prepare(b, c)
        self.assertAlmostEqual(c.multiplier, 1.1)
        self.assertEqual(u.hp, 100)
        used(b, c)
        self.assertEqual(u.hp, 139)
        self.assertEqual(len([r for r in b.ledger.report(b)['rules'] if r.get('soul') == 1930]), 2)

    def test_1930_does_not_heal_a_miss_status_or_solo_attacker(self):
        for mid, allies, miss in ((37813, (), False), (28976, (4950,), False), (37813, (4950,), True)):
            b, c = self.setup_cast(4732, mid, allies)
            c.user.hp, c.damage, c.missed = 100, 399, miss
            trial_effects.prepare(b, c)
            used(b, c)
            self.assertEqual((c.multiplier, c.user.hp), (1, 100))

    def test_new_standing_effects_require_the_right_eid_and_version(self):
        for uid, mid in ((4605, 37132), (4732, 37813)):
            for version in (1, 2, 3):
                b, c = self.setup_cast(uid, mid, (4950,), version)
                b.turn, c.damage, c.user.hp = 10, 400, 100
                if version == 3:
                    c.user.soul_eid = 0
                trial_effects.prepare(b, c)
                used(b, c)
                self.assertEqual((c.power, c.multiplier, c.user.hp), (c.move.power, 1, 100))
                self.assertEqual(trial_effects.priority_bonus(b, c.user, mid), 0)

    def test_execute_1930_multiplies_attack_and_heals_once_from_actual_damage(self):
        for version in (2, 3, 2):
            with self.subTest(version=version):
                b, c = self.setup_cast(4732, 37813, (4950, 3896), version)
                c.user.hp = 100
                c.user.give('必中', 1)
                c.target.shield = 50
                attack = b.execute(c.user, c.id, True)
                events = b.ledger.report(b)['events']
                formula, = (e['formula'] for e in events if e['kind'] == '攻击')
                self.assertAlmostEqual(formula['multiplier'], 1.1 if version == 3 else 1)
                self.assertEqual(attack.raw, int(formula['base'] * formula['multiplier']))
                self.assertGreater(attack.damage, 0)
                self.assertEqual(attack.damage, attack.raw-50)
                recovered = [e['recovered'] for e in events if e['kind'] == '恢复']
                self.assertEqual(recovered, [attack.damage//10] if version == 3 else [])
                self.assertEqual(c.user.hp, 100+sum(recovered))

    def test_execute_1810_uses_versioned_power_once_in_damage_formula(self):
        damage = {}
        for version, power in ((2, 85), (3, 135)):
            b, c = self.setup_cast(4605, 37132, version=version)
            b.turn = 10
            b.start()
            c.user.give('必中', 1)
            attack = b.execute(c.user, c.id, True)
            report = b.ledger.report(b)
            formula, = (e['formula'] for e in report['events'] if e['kind'] == '攻击')
            self.assertEqual((attack.power, formula['power']), (power, power))
            self.assertEqual(c.move.power, 85)
            self.assertEqual([r['eid'] for r in report['rules'] if r.get('soul') == 1810],
                             [2203] if version == 3 else [])
            damage[version] = attack.damage
        self.assertGreater(damage[3], damage[2])

    def test_execute_rejects_valid_soul_and_eid_from_the_wrong_owner(self):
        for uid, mid, soul, eid in ((4605, 37132, 1930, 2346), (4732, 37813, 1810, 2203)):
            with self.subTest(uid=uid):
                b, c = self.setup_cast(uid, mid, (4950,))
                b.turn = 10
                b.start()
                c.user.soul, c.user.soul_eid = soul, eid
                c.user.hp = 100
                c.user.give('必中', 1)
                attack = b.execute(c.user, c.id, True)
                self.assertGreater(attack.damage, 0)
                self.assertEqual((attack.power, attack.multiplier, c.user.hp), (c.move.power, 1, 100))
                self.assertEqual(trial_effects.priority_bonus(b, c.user, mid), 0)
                self.assertFalse(any('soul' in r for r in b.ledger.report(b)['rules']))

    def test_execute_original_attack_souls_dispatch_once_from_rules_two_onward(self):
        for uid, soul, mid in ((3425, 740, 31056), (3425, 1030, 31056),
                               (3577, 881, 31846), (3739, 1017, 32664)):
            for version in (1, 2, 3):
                with self.subTest(soul=soul, version=version):
                    b = Battle([dict(uid=uid, soul=soul)], [dict(uid=2724, panel={'hp': 2000})],
                               experimental=True, audit=True, rules_version=min(version, CURRENT_RULES))
                    b.rules_version = version
                    u = b.front(0)
                    u.hp = 100
                    u.give('必中', 1)
                    attack = b.execute(u, mid, True)
                    self.assertGreater(attack.damage, 0)
                    applied = [r['soul'] for r in b.ledger.report(b)['rules'] if 'soul' in r]
                    self.assertEqual(applied, [] if version == 1 else [soul])


class TrialV4Souls(unittest.TestCase):
    @staticmethod
    def battle(uid, soul, target=2724, version=4):
        b = Battle([dict(uid=uid, soul=soul, panel={'hp': 1000})],
                   [dict(uid=target, panel={'hp': 3000})], seed=1, audit=True,
                   experimental=True, rules_version=2)
        b.rules_version = version
        return b, b.front(0), b.front(1)

    def test_v4_soul_bindings_do_not_change_older_versions(self):
        self.assertEqual(set(trial_souls.partial_for(3)), {740, 1030, 881, 1017, 1810, 1930})
        for soul in (1579, 1583, 1905, 1848, 1879):
            mark = trial_souls.partial_for(4)[soul]
            self.assertEqual(references()['souls'][str(soul)], [mark.eid, list(mark.expected)])
            for version in (4, 2, 3, 1, 4):
                self.assertEqual('部分接入' in soul_note(mark.owner, soul, rules_version=version),
                                 version == 4)

    def test_jetro_uses_reverse_effectiveness_capped_at_two_for_both_marks(self):
        # 飞行超能 against 暗影 is neutral, while 暗影 against 飞行超能 is 1.5.
        for soul in (1583, 1905):
            for target, factor in ((2724, 1.5), (3940, 2), (3673, 1), (4995, 1)):
                with self.subTest(soul=soul, target=target):
                    b, u, _ = self.battle(4358, soul, target)
                    u.give('必中', 1)
                    attack = b.execute(u, 35809, True)
                    self.assertEqual(attack.multiplier, factor)
                    report = b.ledger.report(b)
                    formula, = (e['formula'] for e in report['events'] if e['kind'] == '攻击')
                    self.assertEqual(attack.raw, int(formula['base']*factor))
                    self.assertEqual(sum(r.get('soul') == soul for r in report['rules']), int(factor > 1))

    def test_1579_checks_strict_half_health_for_all_moves_without_mutation(self):
        b, u, v = self.battle(4355, 1579)
        for hp, bonus in ((500, 0), (499, 2), (501, 0)):
            u.hp = hp
            v.hp = 500
            before = b.snapshot(), b.rng.getstate(), list(b.log)
            for mid in u.skills:
                # EID 954 adds one more only on 27925 when the enemy has more HP.
                self.assertEqual(trial_souls.priority_bonus(b, u, mid), bonus)
                self.assertEqual(trial_effects.priority_bonus(b, u, mid),
                                 bonus + int(mid == 27925 and hp < v.hp))
            self.assertEqual((b.snapshot(), b.rng.getstate(), b.log), before)

    def test_1879_only_boosts_special_attacks_even_at_zero_power(self):
        b, u, _ = self.battle(4677, 1879)
        # The fifth is a status move. Zero power alone does not determine type.
        for mid, bonus in ((37555, 1), (37513, 1), (37515, 0), (37514, 0), (28810, 0)):
            self.assertEqual(trial_effects.priority_bonus(b, u, mid), bonus)

    def test_1848_critical_strike_still_respects_attack_and_critical_immunity(self):
        for immunity in (None, '免攻', '免暴'):
            b, u, v = self.battle(4648, 1848)
            u.give('必中', 1)
            if immunity:
                v.give(immunity, 1)
            attack = b.execute(u, 37383, True)
            self.assertEqual(attack.crit, immunity != '免攻')
            self.assertEqual(attack.invalid, bool(immunity))
            self.assertEqual(attack.damage > 0, not immunity)
        status = b.execute(u, 28737, True)
        self.assertFalse(status.crit)

    def test_v4_soul_effects_require_v4_and_verified_parameters(self):
        for uid, soul, mid in ((4358, 1583, 35809), (4358, 1905, 35809), (4355, 1579, 35794),
                               (4648, 1848, 37383), (4677, 1879, 37555)):
            for version in (3, 4):
                b, u, v = self.battle(uid, soul, version=version)
                if version == 4:
                    u.soul_eid = 0
                u.hp = 499
                c = Cast(u, v, u.skills[mid], True)
                self.assertEqual(trial_effects.priority_bonus(b, u, mid), 0)
                trial_effects.prepare(b, c)
                self.assertEqual((c.multiplier, c.crit), (1, False))
            b, u, v = self.battle(uid, soul)
            u.hp = 499
            rows = references()['souls']
            eid, args = rows[str(soul)]
            changed = [eid, [args[0] + 1, *args[1:]]]
            with patch.dict(rows, {str(soul): changed}), self.assertRaisesRegex(ValueError, f'魂印 {soul}'):
                trial_souls.priority_bonus(b, u, mid)
                trial_souls.prepare(b, Cast(u, v, u.skills[mid], True))


class TrialInvalidV4(unittest.TestCase):
    @staticmethod
    def cast(mid, version=4, **flags):
        owner = {35847: 4364, 38008: 3516, 38275: 4872, 37834: 4706}[mid]
        moves = (37834, 28884, 28885, 37647, 28886) if mid == 37834 else None
        b = Battle([dict(uid=owner, moves=moves, panel={'hp': 1202})], [2724],
                   experimental=True, rules_version=2)
        b.rules_version = version
        u, v = b.front(0), b.front(1)
        return b, Cast(u, v, u.skills[mid], True, **flags)

    def test_1803_samples_hp_before_healing_and_defers_after_target_acted(self):
        for mid in (35847, 38008):
            # 1202 HP distinguishes floor(2*HP/3) from twice floor(HP/3).
            for hp, healed, turns in ((300, 1101, 2), (601, 1001, 2), (602, 1002, 3)):
                for acted in (False, True):
                    with self.subTest(mid=mid, hp=hp, acted=acted):
                        b, c = self.cast(mid, invalid=True)
                        u, v = c.user, c.target
                        u.hp, v.acted = hp, acted
                        used(b, c)
                        self.assertEqual(u.hp, healed)
                        for offset in range(5):
                            self.assertEqual(bool(v.value('属性命中失效')), acted <= offset < acted + turns)
                            v.turn += 1

    def test_1803_heal_block_still_mutes_only_status_hits(self):
        b, c = self.cast(38008, invalid=True)
        c.user.hp = 300
        c.user.give('禁疗', 1)
        used(b, c)
        self.assertEqual(c.user.hp, 300)
        status = b.execute(c.target, 23977, False)
        self.assertTrue(status.hit_muted)
        self.assertFalse(status.invalid)
        self.assertFalse(b.execute(c.target, 17226, False).hit_muted)

    def test_2269_next_attack_is_blocked_even_when_purge_fails(self):
        for mid in (38275, 37834):
            for timed, locked in ((False, False), (True, False), (True, True)):
                with self.subTest(mid=mid, timed=timed, locked=locked):
                    b, c = self.cast(mid, invalid=True)
                    u, v = c.user, c.target
                    if timed:
                        v.give('先制', 2)
                    if locked:
                        v.give('锁回合', 1)
                    used(b, c)
                    self.assertEqual(bool(v.value('先制')), locked)
                    self.assertEqual(u.charges['免攻'], 1)
                    self.assertFalse(b.execute(v, 23977, False).invalid)
                    self.assertTrue(b.execute(v, 17226, False).invalid)
                    self.assertFalse(b.execute(v, 17226, False).invalid)

    def test_1803_and_2269_require_whole_move_invalidation_and_rules_four(self):
        for mid in (35847, 38008, 38275, 37834):
            for flags in ({}, dict(missed=True), dict(hit_muted=True), dict(version=3, invalid=True)):
                with self.subTest(mid=mid, flags=flags):
                    b, c = self.cast(mid, **flags)
                    c.user.hp = 300
                    c.target.give('先制', 2)
                    before = b.snapshot(), b.rng.getstate()
                    used(b, c)
                    self.assertEqual((b.snapshot(), b.rng.getstate()), before)


class TrialPool(unittest.TestCase):
    def test_standard_does_not_silently_accept_a_trial_unit(self):
        for marker in (1, 'true', None, []):
            with self.assertRaises(ValueError):
                Battle([4586], [4950], experimental=marker)
        with self.assertRaises(ValueError):
            Battle([dict(uid=4586, experimental=True)], [4950])
        with self.assertRaises(ValueError):
            Battle([4586], [4950])
        with self.assertRaises(ValueError):
            Unit(4586, 0, 0)
        self.assertEqual(len(data()), 24)
        self.assertEqual(len(data(experimental=True)), 241)
        self.assertEqual(set(data()), set(DEFAULT))
        self.assertNotIn(4586, DEFAULT)

    def test_membership_panels_and_effect_order(self):
        chart = json.loads((ROOT / 'facts.json').read_text(encoding='utf8'))
        table = trial_table()
        pool = data(experimental=True)
        self.assertEqual(list(pool)[:len(chart)], [r['id'] for r in chart])
        self.assertEqual(set(pool), set(map(int, table['pets'])))
        self.assertEqual(sum(len(p['souls']) for p in pool.values()), 301)
        self.assertFalse(set(combat()['skills']) & set(table['skills']))
        known = set()
        for uid, row in pool.items():
            source = table['pets'][str(uid)]
            self.assertEqual({s['id'] for s in row['souls']}, set(source['souls']))
            self.assertEqual(len(row['skills']), len(source['moves']))
            for sid, fifth, _, _ in source['moves']:
                m = skill(uid, sid, experimental=True)
                self.assertEqual(m.fifth, fifth)
                known.add(sid)
                self.assertNotIn(str(sid), references()['conflicts'])
                if uid in DEFAULT:
                    continue
                raw = references()['skills'][str(sid)]
                self.assertEqual(len(covered(sid)), len(raw))
                self.assertEqual(len(table['hints'].get(str(sid), [])), len(raw))
                for eid, _ in raw:
                    self.assertIn(trigger_tag(eid), ('iconHit', 'iconInherent', 'iconComp', 'unmarked'))
                self.assertEqual(bool(skill_note(uid, sid)), bool(skill_detail(uid, sid)))
        self.assertEqual(len(known), 3668)
        self.assertIn('冲突', explain('skill', 38236))
        with self.assertRaises(ValueError):
            skill(4861, 38236, experimental=True)

    def test_every_default_team_has_an_attack_and_checked_fifth(self):
        for uid, row in data(experimental=True).items():
            for s in row['souls']:
                with self.subTest(uid=uid, soul=s['id']):
                    u = Unit(uid, 0, 0, soul=s['id'], experimental=True)
                    self.assertEqual(len(u.skills), 4 if uid == 2724 else 5)
                    self.assertTrue(any(m.attack and m.power for m in u.skills.values()))
                    self.assertEqual(sum(m.fifth for m in u.skills.values()), int(uid != 2724))
                    self.assertEqual(bool(soul_note(uid, u.soul)), uid not in DEFAULT)
                    self.assertEqual(u.soul_eid, references()['souls'][str(s['id'])][0])
                    if uid in DEFAULT:
                        self.assertEqual(u.skills, Unit(uid, 0, 0, soul=s['id']).skills)

    def test_two_owners_of_same_eid_do_not_receive_another_soul(self):
        for s in (752, 1209):
            b = Battle([dict(uid=3437, soul=s)], [4586], experimental=True, audit=True)
            b.start()
            self.assertEqual((b.front(0).soul, b.front(0).soul_eid), (s, 1035))
            self.assertTrue(any(f'魂印 {s}' in line for line in b.opening))
            self.assertEqual([(x['soul'], x['hook']) for x in b.timeline
                              if x.get('side') == 0 and 'hook' in x], [(s, 'enter'), (s, 'start')])
            u, v = b.front(0), b.front(1)
            move = next(m for m in u.skills.values() if m.attack)
            cast = Cast(u, v, move, True, power=move.power)
            self.assertEqual(u.temp['增伤'], 0)
            trial_souls.prepare(b, cast)
            self.assertEqual(u.temp['增伤'], .5 if s == 752 else .6)
            from pvp.registry import move_hook
            move_hook(b, 'used', cast)
            self.assertEqual(u.temp['增伤'], 0)

    def test_explicit_skips_are_visible_in_trace_and_query(self):
        b = Battle([4586], [2724], experimental=True, audit=True, rules_version=4)
        u = b.front(0)
        detail = skill_detail(4586, 37005, rules_version=4)
        self.assertIn('2094', detail)
        self.assertIn('真实伤害', detail)
        self.assertIn('未实现', explain('skill', 37005, rules_version=4))
        self.assertIn('未实现', explain('soul', u.soul, rules_version=4))
        self.assertIn('星界圣令', explain('skill', 38525))
        self.assertTrue(b.execute(u, 37005, True))
        self.assertTrue(any('2094' in line and '跳过' in line for line in b.log))
        self.assertTrue(any('2094' in r.get('skipped', []) for r in b.ledger.report(b)['rules']))
        self.assertIn('2094', missing(4586, 37005, rules_version=4))
        self.assertFalse(missing(4586, 37005, rules_version=5))

    def test_no_fifth_and_evaluation_isolation(self):
        from pvp import blade, sand
        m = Match([2724, 4586], [4903, 4354], experimental=True)
        b = m.battle
        u, v = b.front(0), b.front(1)
        self.assertIsNone(sand.fifth_factor(u, v))
        self.assertEqual(blade.pp_gap(v, u), 0)
        snapshot = canonical([b.snapshot(), b.ledger.report(b), b.rng.draws, b.timeline])
        self.assertTrue(b.actions(0))
        self.assertEqual(snapshot, canonical([b.snapshot(), b.ledger.report(b), b.rng.draws, b.timeline]))
        with self.assertRaises(ValueError):
            loadout(2724, (*u.skills, 38567), experimental=True)
        self.assertNotIn('trial_presets', profile(4950))


class TrialIgnoreDefenseV4(unittest.TestCase):
    # Owner, default skill, integer percent. Only 38173 is an attacking fifth.
    moves = ((3550, 25899, 25), (4599, 28584, 25), (4648, 28738, 25),
             (4762, 29048, 24), (4853, 38173, 25))

    @staticmethod
    def battle(uid, version=4):
        b = Battle([uid], [dict(uid=2724, panel={'hp': 3000})], experimental=True,
                   rules_version=2, seed=1, audit=True)
        b.rules_version = version
        return b, b.front(0), b.front(1)

    def test_1304_uses_raw_percent_for_the_next_two_turns_only(self):
        self.assertEqual(trigger_tag(1304), 'iconHit')
        for uid, mid, percent in self.moves:
            for acted in (True, False):
                with self.subTest(mid=mid, acted=acted):
                    b, u, v = self.battle(uid)
                    v.acted = acted
                    c = b.execute(u, mid, not acted)
                    self.assertEqual((c.move.attack, c.move.fifth), (mid == 38173, mid == 38173))
                    self.assertFalse(c.invalid or c.missed or c.hit_muted)
                    rows = [row['args'] for r in b.ledger.report(b)['rules']
                            for row in r.get('seerapi', ()) if row['effect_id'] == 1304]
                    self.assertEqual(rows, [[2, percent]])
                    self.assertNotIn('忽略双防', v.effects)
                    self.assertFalse(u.charges['破防'])
                    for expected in (0, percent, percent, 0):
                        self.assertEqual(u.value('忽略双防'), expected)
                        u.turn += 1

    def test_1304_requires_a_hit_and_respects_status_and_attack_blocks(self):
        for uid, mid in ((4853, 38173), (4648, 28738)):
            b, u, v = self.battle(uid)
            trial_effects.hit(b, Cast(u, v, u.skills[mid], True, missed=True))
            self.assertNotIn('忽略双防', u.effects)
            if mid == 38173:
                v.give('免攻', 1)
            else:
                u.give('封属', 1)
            self.assertTrue(b.execute(u, mid, True).invalid)
            self.assertNotIn('忽略双防', u.effects)
            for bypass in (False, True):
                b, u, v = self.battle(uid)
                if mid == 38173:
                    u.charges['命中失效'] = 1
                else:
                    u.give('属性命中失效', 1)
                if bypass:
                    u.give('觉醒', 1)
                c = b.execute(u, mid, True)
                self.assertTrue(c.hit_muted and not c.invalid)
                self.assertEqual('忽略双防' in u.effects, bypass)

    def test_1304_is_a_removable_self_effect_not_a_defense_drop(self):
        b, u, v = self.battle(4648)
        v.give('免攻', 1)
        v.give('免弱化', 1)
        v.stages['def'], v.stages['spd'] = 2, 3
        self.assertFalse(b.execute(u, 28738, True).invalid)
        self.assertEqual((v.stages['def'], v.stages['spd']), (2, 3))
        u.give('锁回合', 1)
        self.assertFalse(b.purge(u))
        u.turn += 1
        self.assertEqual(u.value('忽略双防'), 25)
        self.assertTrue(b.purge(u))
        self.assertFalse(u.value('忽略双防'))

    def test_1304_is_still_skipped_in_older_match_logs(self):
        for uid, mid, percent in self.moves:
            index = references()['skills'][str(mid)].index([1304, [2, percent]])
            for version in (4, 1, 2, 3, 4):
                with self.subTest(mid=mid, version=version):
                    b, u, _ = self.battle(uid, version)
                    b.execute(u, mid, True)
                    self.assertEqual(covered(mid, rules_version=version)[index], version == 4)
                    self.assertEqual('忽略双防' in u.effects, version == 4)
                    self.assertEqual(any('1304' in line and '跳过' in line for line in b.log), version < 4)

    def test_1304_rejects_swapped_percentages_or_unreviewed_shapes(self):
        rows = {'29048': [[1304, [2, 25]], [1304, [2, 24, 1]]],
                '38173': [[1304, [2, 24]], [1304, [3, 25]]]}
        trial_effects._plan.cache_clear()
        self.addCleanup(trial_effects._plan.cache_clear)
        with patch.object(trial_effects, 'references', return_value={'skills': rows, 'conflicts': {}}):
            for mid in (29048, 38173):
                self.assertEqual(covered(mid, rules_version=4), (False, False))


class TrialV5Souls(unittest.TestCase):
    # Keep actual default skills and selected forms, including the original 环·源.
    cases = ((4808, 1999, 38053), (3512, 821, 31502), (3740, 1014, 32669),
             (3740, 1932, 37808), (4515, 1727, 36656), (4258, 1482, 35285),
             (4649, 1849, 37388), (4163, 1690, 34774))

    @staticmethod
    def battle(uid, soul, version=5):
        b = Battle([dict(uid=uid, soul=soul, panel={'hp': 1501}), 4586],
                   [dict(uid=2724, panel={'hp': 3000})], seed=1, audit=True,
                   experimental=True, rules_version=4)
        b.rules_version = version
        u, v = b.front(0), b.front(1)
        u.hp = 700
        return b, u, v

    def test_v5_bindings_match_only_reviewed_forms_and_leave_old_notes_alone(self):
        for uid, soul, mid in self.cases:
            with self.subTest(soul=soul):
                mark = trial_souls.partial_for(5)[soul]
                self.assertEqual(mark.owner, uid)
                self.assertEqual(references()['souls'][str(soul)], [mark.eid, list(mark.expected)])
                for version in (5, 4, 3, 2, 1, 5):
                    self.assertEqual('部分接入' in soul_note(uid, soul, rules_version=version), version == 5)
                b, u, v = self.battle(uid, soul, version=4)
                u.shield = 1
                u.stages['atk'] = 3
                c = Cast(u, v, u.skills[mid], True, damage=275)
                for version in (4, 5):
                    b.rules_version = version
                    if version == 5:
                        u.soul_eid = 0
                    before = b.snapshot(), b.rng.getstate(), list(b.log)
                    self.assertEqual(trial_souls.priority_bonus(b, u, mid), 0)
                    trial_souls.prepare(b, c)
                    trial_souls.after_attack(b, c)
                    self.assertFalse(c.crit)
                    self.assertEqual((b.snapshot(), b.rng.getstate(), b.log), before)

    def test_momo_priority_uses_actual_move_type_without_replacing_the_equipped_slot(self):
        for uid, soul, mid, original, converted in ((4677, 1879, 37513, 1, 0), (4808, 1999, 29127, 1, 3)):
            b, u, v = TrialV5Souls.battle(uid, soul)
            u.give('米修莉属性回气', 1)
            slot = u.skills[mid]
            self.assertEqual(trial_souls.priority_bonus(b, u, mid), original)
            with patch.object(b, 'effective_move', create=True, return_value=trial_effects.momo_move()) as query:
                self.assertEqual(trial_souls.priority_bonus(b, u, mid), converted)
                query.assert_called_once_with(u, mid)
                self.assertIs(u.skills[mid], slot)
                b.rules_version = 4
                self.assertEqual(trial_souls.priority_bonus(b, u, mid), original if uid == 4677 else 0)
                query.assert_called_once_with(u, mid)

    def test_momo_honors_souls_on_the_actual_attack_and_requires_a_real_source_slot(self):
        for case in ('转换', '无来源', '错槽', '错招', '额外', '旧版'):
            b, u, v = TrialV5Souls.battle(3740, 1014, 4 if case == '旧版' else 5)
            source = next(mid for mid, move in u.skills.items() if not move.attack)
            move = u.skills[32669] if case == '错招' else trial_effects.momo_move()
            c = Cast(u, v, move, True, bonus=case == '额外')
            if case != '无来源':
                c.original_id = -1 if case == '错槽' else source
            trial_souls.original_use(b, u, v, c)
            self.assertEqual(u.charges['沧岚在场增伤'], 25 if case == '转换' else 0)
            self.assertEqual(trial_souls.original_damage_bonus(b, u, v, c), .25 if case == '转换' else 0)
        b, u, v = TrialV5Souls.battle(3577, 881)
        c = Cast(u, v, trial_effects.momo_move(), True)
        c.original_id = 26032
        trial_souls.after_attack(b, c)
        trial_souls.original_action_end(b, u, v)
        self.assertEqual(v.hp, 2000)
        self.assertEqual(u.skills[26032].attack, False)

    def test_1999_attack_bonus_decays_per_stay_and_restarts_after_switch(self):
        b, u, v = self.battle(4808, 1999)
        for turn, bonus, drain in ((1, 3, 1500), (2, 2, 1200), (3, 1, 900), (4, 0, 600), (5, 0, 600)):
            u.stay = turn
            u.hp, v.hp = 700, 3000
            before = b.snapshot(), b.rng.getstate(), list(b.log)
            for _ in range(2):
                self.assertEqual(b.priority(0, 38053), u.skills[38053].priority + bonus)
                self.assertEqual(b.priority(0, 29127), u.skills[29127].priority)
            self.assertEqual((b.snapshot(), b.rng.getstate(), b.log), before)
            used(b, Cast(u, v, u.skills[38053], True, damage=10))
            self.assertEqual((u.hp, v.hp), (min(1501, 700 + drain), 3000 - drain))
        b.switch(0, 1)
        b.switch(0, 0)
        u.stages['atk'] = -1
        # Skill effect 881 is a separate +3, counted once by the engine.
        self.assertEqual(b.priority(0, 38053), u.skills[38053].priority + 6)
        u.give('失先', 1)
        self.assertEqual(b.priority(0, 38053), 0)

    def test_821_only_the_first_two_turns_of_the_first_entry(self):
        b, u, _ = self.battle(3512, 821)
        for turn, bonus in ((1, 2), (2, 2), (3, 0)):
            u.stay = turn
            for mid in u.skills:
                self.assertEqual(trial_souls.priority_bonus(b, u, mid), bonus)
        b.switch(0, 1)
        b.switch(0, 0)
        self.assertEqual((u.entries, u.stay), (2, 1))
        self.assertEqual(b.priority(0, 31502), u.skills[31502].priority)

    def test_both_canglan_forms_need_actual_shield_not_cover(self):
        for soul in (1014, 1932):
            b, u, _ = self.battle(3740, soul)
            b.switch(0, 1)
            b.party[0].update(后继护盾=1, 后继护罩=400)
            b.switch(0, 0)
            for mid in u.skills:
                self.assertEqual(b.priority(0, mid), u.skills[mid].priority + 1)
            b.clear_shield(u)
            self.assertEqual(u.cover, 400)
            for mid in u.skills:
                self.assertEqual(b.priority(0, mid), u.skills[mid].priority)

    def test_canglan_entry_adds_to_shield_and_finish_reflects_only_actual_recovery(self):
        for soul, ordinary, kind in ((1014, 250, '固定'), (1932, 375, '百分比')):
            for left in (0, 50, 800):
                b, u, v = self.battle(3740, soul)
                u.shield = 7
                u.hp = u.maxhp - left
                v.resist[kind] = 50
                trial_souls.enter(b, u, v)
                self.assertEqual(u.shield, 407)
                self.assertEqual(trial_souls.priority_bonus(b, u, next(iter(u.pp))), 1)
                u.temp['受到伤害'] = 1
                trial_souls.finish(b, u, v)
                gain = min(ordinary, left)
                self.assertEqual((u.hp, v.hp), (u.maxhp - left + gain, 3000 - gain//2))

    def test_canglan_attack_damage_selects_distinct_next_attack_guards(self):
        for soul in (1014, 1932):
            b, u, v = self.battle(3740, soul)
            u.temp['技能承伤'] = 1
            with patch.object(b, 'grant_attack_immunity', create=True) as grant:
                trial_souls.finish(b, u, v)
                if soul == 1014:
                    grant.assert_called_once_with(u, 1)
                    self.assertFalse(u.charges['免攻'])
                else:
                    grant.assert_not_called()
                    self.assertEqual(u.charges['免攻'], 1)
                self.assertEqual((u.hp, v.hp), (700, 3000))

    def test_821_first_entry_immunity_survives_purge_but_expires_and_never_restarts(self):
        b, u, v = self.battle(3512, 821)
        trial_souls.enter(b, u, v)
        b.purge(u)
        for turn in (1, 2, 3):
            u.turn = turn
            self.assertEqual(b.immune(u, '异常'), turn < 3)
            self.assertFalse(b.immune(u, '弱化'))
        u.entries, u.turn, u.stay = 2, 4, 1
        trial_souls.enter(b, u, v)
        self.assertFalse(b.immune(u, '异常'))

    def test_1690_entry_and_cleanse_require_no_remaining_positive_stage(self):
        b, u, v = self.battle(4163, 1690)
        trial_souls.enter(b, u, v)
        self.assertEqual({k for k, n in u.stages.items() if n}, {'def', 'spd'})
        self.assertEqual(sum(u.stages.values()), 2)
        u.status.update(石化=3, 烧伤=3)
        trial_souls.finish(b, u, v)
        self.assertEqual(set(u.status), {'石化', '烧伤'})
        b.clear_stages(u)
        u.stages['spe'] = -1
        trial_souls.finish(b, u, v)
        self.assertFalse(u.status)

    def test_1690_shield_drain_and_failed_petrification_precede_fixed_extra_damage(self):
        for immune in (False, True):
            b, u, v = self.battle(4163, 1690)
            u.shield = 101
            v.resist['百分比'] = 50
            if immune:
                v.give('免异常', 1)
            with patch.object(b, 'chance', side_effect=lambda p: p > 0) as roll:
                used(b, Cast(u, v, u.skills[34774], True, damage=1))
                roll.assert_any_call(.7)
            self.assertEqual((u.hp, u.shield), (735, 101))
            self.assertEqual('石化' in v.status, not immune)
            self.assertEqual(u.up, 6 if immune else 0)
            self.assertEqual(v.hp, 3000 - 35 - 30*u.up)

    def test_jetro_three_comparisons_control_heal_priority_purge_and_enhanced_pp_transfer(self):
        for soul in (1583, 1905):
            for failed in range(4):
                with self.subTest(soul=soul, failed=failed):
                    b, u, v = self.battle(4358, soul)
                    u.hp = v.hp = 500
                    for i, pair in enumerate((('spe', 'acc'), ('atk', 'spa'), ('def', 'spd'))):
                        u.base[pair[0]] = v.base[pair[0]] - (i >= failed)
                        if i:
                            u.base[pair[1]] = v.base[pair[1]]
                    b.pp(u, -1)
                    v.pp[next(iter(v.pp))] = 0
                    before = tuple(u.pp.values()), tuple(v.pp.values())
                    v.give('必中', 1)
                    trial_souls.start(b, u, v)
                    self.assertEqual(tuple(v.stages[k] for k in ('spe', 'acc', 'atk', 'spa', 'def', 'spd')),
                                     (0, 0)*failed + (-1, -1)*(3-failed))
                    self.assertEqual(bool(v.value('必中')), failed < 3)
                    advanced = soul == 1905
                    charge = int(advanced and failed == 3)
                    self.assertEqual(tuple(v.pp.values()), tuple(max(0, n-charge) for n in before[1]))
                    self.assertEqual(tuple(u.pp.values()), tuple(n+charge*(0 < i < 4)
                                                                 for i, n in enumerate(before[0])))
                    state = b.snapshot(), b.rng.getstate()
                    for mid in u.skills:
                        expected = (failed if advanced else 1) if failed >= 2 else 0
                        self.assertEqual(trial_souls.priority_bonus(b, u, mid), expected)
                    self.assertEqual((b.snapshot(), b.rng.getstate()), state)
                    b.purge(u)
                    trial_souls.finish(b, u, v)
                    gain = 1501*failed*20//100 if advanced else (500 if failed else 0)
                    self.assertEqual(u.hp, 500 + gain)
                    u.turn += 1
                    self.assertEqual(trial_souls.priority_bonus(b, u, next(iter(u.pp))), 0)

    def test_jetro_failed_weakening_counts_even_when_lower(self):
        b, u, v = self.battle(4358, 1905)
        for key in ('spe', 'atk', 'spa', 'def', 'spd'):
            u.base[key] = 1
        v.give('免弱化', 1)
        trial_souls.start(b, u, v)
        self.assertFalse(v.down)
        self.assertFalse(v.value('免弱化'))
        self.assertEqual(trial_souls.priority_bonus(b, u, next(iter(u.pp))), 3)

    def test_new_soul_phases_reject_old_versions_unverified_marks_dead_and_inactive_users(self):
        for uid, soul in ((3740, 1014), (3740, 1932), (3512, 821), (4163, 1690),
                          (4358, 1583), (4358, 1905)):
            for reject in ('old', 'bad', 'dead', 'bench'):
                b, u, v = self.battle(uid, soul)
                if reject == 'old':
                    b.rules_version = 4
                elif reject == 'bad':
                    u.soul_eid = 0
                elif reject == 'dead':
                    u.hp = 0
                else:
                    b.switch(0, 1)
                u.status['石化'] = 3
                before = b.snapshot(), b.rng.getstate(), list(b.log)
                for callback in (trial_souls.enter, trial_souls.start, trial_souls.finish):
                    callback(b, u, v)
                self.assertEqual((b.snapshot(), b.rng.getstate(), b.log), before)

    def test_1727_both_weapon_forms_guarantee_critical_attacks_but_do_not_pierce_immunity(self):
        for mid in (36656, 36654):
            for immunity in (False, True):
                b, u, v = self.battle(4515, 1727)
                u.give('必中', 1)
                if immunity:
                    v.give('免暴', 1)
                attack = b.execute(u, mid, True)
                self.assertTrue(attack.crit)
                self.assertEqual(attack.invalid, immunity)
                self.assertEqual(attack.damage > 0, not immunity)
        self.assertFalse(b.execute(u, 28335, True).crit)

    def test_1482_seals_strictly_around_300_and_heals_independently_of_resistance(self):
        for amount in (299, 300, 301):
            b, u, v = self.battle(4258, 1482)
            v.resist['百分比'] = 50
            used(b, Cast(u, v, u.skills[35285], True, damage=amount))
            gain = amount*80//100
            self.assertEqual((u.hp, v.hp), (700 + gain, 3000 - gain//2))
            for _ in range(3):
                self.assertEqual(bool(v.value('封属')), v.turn == 2 and amount < 300)
                self.assertEqual(bool(v.value('封攻')), v.turn == 2 and amount > 300)
                v.turn += 1
        b, u, v = self.battle(4258, 2139)
        self.assertNotEqual(u.soul, 1482)
        used(b, Cast(u, v, next(m for m in u.skills.values() if m.attack), True, damage=299))
        self.assertEqual((u.hp, v.hp), (700, 3000))

    def test_1849_selects_heal_or_extra_damage_by_attack_category_once(self):
        for mid, physical in ((37388, True), (37391, False)):
            b, u, v = self.battle(4649, 1849)
            u.give('必中', 1)
            attack = b.execute(u, mid, True)
            self.assertGreater(attack.damage, 0)
            self.assertEqual(u.hp, 1200 if physical else 700)
            self.assertEqual(3000 - v.hp - attack.damage, 0 if physical else 500)
            self.assertEqual(sum(r.get('soul') == 1849 and 'attack_damage' in r
                                 for r in b.ledger.report(b)['rules']), 1)

    def test_1690_counts_positive_levels_only_and_uses_fixed_damage(self):
        b, u, v = self.battle(4163, 1690)
        c = Cast(u, v, u.skills[34774], True, damage=100)
        u.stages['def'] = -2
        used(b, c)
        self.assertEqual(v.hp, 3000)
        u.stages.update(atk=3, spe=2)
        v.resist['固定'] = 20
        used(b, c)
        self.assertEqual(v.hp, 3000 - 5*30*80//100)

    def test_v5_after_attack_requires_successful_positive_damage(self):
        for uid, soul, mid in self.cases:
            b, u, v = self.battle(uid, soul)
            u.stages['atk'] = 2
            before = b.snapshot(), b.rng.getstate()
            for options in (dict(damage=0), dict(damage=100, missed=True), dict(damage=100, invalid=True)):
                used(b, Cast(u, v, u.skills[mid], True, **options))
            status = next(m for m in u.skills.values() if not m.attack)
            used(b, Cast(u, v, status, True, damage=100))
            self.assertEqual((b.snapshot(), b.rng.getstate()), before)

    def test_entry_priority_counts_the_switch_turn_for_either_order_and_resets_only_1999(self):
        for uid, soul, mid in ((4808, 1999, 38053), (3512, 821, 31502)):
            for host in (0, 1):
                with self.subTest(uid=uid, host=host):
                    b = Battle([4586, dict(uid=uid, soul=soul)],
                               [dict(uid=2724, panel={'hp': 6000}), 3577],
                               host=host, experimental=True, rules_version=4)
                    b.rules_version = 5
                    b.step('switch:1', 'switch:1')
                    u = b.front(0)
                    self.assertEqual(b.initiative, (1-host, host))
                    self.assertEqual((u.entries, u.stay), (1, 2))
                    self.assertEqual(b.priority(0, mid), u.skills[mid].priority + 2)
                    b.step(mid, 'switch:0')
                    self.assertEqual(u.stay, 3)
                    self.assertEqual(trial_souls.priority_bonus(b, u, mid), int(uid == 4808))
                    b.step('switch:0', 23977)
                    b.step('switch:1', 23977)
                    self.assertEqual((u.entries, u.stay), (2, 2))
                    self.assertEqual(trial_souls.priority_bonus(b, u, mid), 2 if uid == 4808 else 0)

    def test_ko_replacement_keeps_the_first_turn_bonus_when_it_can_choose(self):
        for uid, soul, mid, first in ((4808, 1999, 38053, 3), (3512, 821, 31502, 2)):
            for manual in (False, True):
                left = [dict(uid=3432, panel={'hp': 1}), dict(uid=uid, soul=soul)]
                if manual:
                    left.append(4358)
                # Isolate first-entry priority from 1999's additional +1
                # attack priority when its turn-start HP exceeds the foe's.
                b = Battle(left, [dict(uid=2724, panel={'hp': 6000})], seed=1,
                           experimental=True, rules_version=4)
                b.rules_version = 5
                b.step(25652, 17226)
                if manual:
                    self.assertEqual(b.pending, (0,))
                    b.step('switch:1', 'wait')
                u = b.front(0)
                self.assertEqual((b.turn, u.entries, u.stay), (2, 1, 1))
                self.assertEqual(b.priority(0, mid), u.skills[mid].priority + first)

    def test_1482_uses_total_attack_damage_once_after_two_segments(self):
        b = Battle([dict(uid=4258, soul=1482, moves=(35285, 27680, 27681, 35286, 35288),
                         panel={'hp': 1501})], [dict(uid=2724, panel={'hp': 3000})],
                   seed=5, audit=True, experimental=True, rules_version=4)
        b.rules_version = 5
        u, v = b.front(0), b.front(1)
        u.hp = 500
        u.give('必中', 1)
        c = b.execute(u, 35286, True)
        self.assertEqual(c.hits, 2)
        amount = c.damage*80//100
        self.assertEqual((u.hp, v.hp), (500 + amount, 3000 - c.damage - amount))
        self.assertEqual(sum(r.get('soul') == 1482 for r in b.ledger.report(b)['rules']), 1)

    def test_new_after_attack_notes_mark_zero_damage_and_timing_pending(self):
        for uid, soul in ((4808, 1999), (4258, 1482), (4649, 1849), (4163, 1690)):
            b, _, _ = self.battle(uid, soul)
            b.switch(0, 1)
            b.switch(0, 0)
            note = soul_note(uid, soul, rules_version=5)
            self.assertIn('零攻击伤害', note)
            self.assertIn('结算顺序暂定', note)
            self.assertTrue(any(note in message for message in b.log))
            self.assertNotIn('零攻击伤害', soul_note(uid, soul, rules_version=4))


class TrialStarMarksV5(unittest.TestCase):
    rows = ((4648, 1848, '星海之浸', '火', '草', 37383), (4649, 1849, '星火之灼', '草', '水', 37388))

    def test_1849_initialization_uses_the_larger_raw_offense_even_off_field(self):
        for atk, spa, version in ((700, 250, 5), (190, 750, 5), (550, 550, 5), (400, 600, 4)):
            row = dict(uid=4649, panel={'atk': atk, 'spa': spa})
            b = Battle([4586, row], [2724], experimental=True, rules_version=4)
            b.rules_version = version
            u, v = b.teams[0][1], b.front(1)
            b.phase = '开局'
            u.stages['spa'] = -2
            original = u.base.copy()
            trial_souls.original_initialize(b, u, v)
            trial_souls.original_initialize(b, u, v)
            expected = (max(atk, spa),)*2 if version == 5 else (atk, spa)
            self.assertEqual((u.base['atk'], u.base['spa']), expected)
            self.assertEqual(u.stages['spa'], -2)
            self.assertEqual((original['atk'], original['spa']), (atk, spa))
            self.assertEqual((row['panel']['atk'], row['panel']['spa']), (atk, spa))

    def test_only_elementally_favored_entries_apply_an_unclearable_three_turn_mark(self):
        for uid, soul, key, weak, counter, mid in self.rows:
            for element, version in ((weak, 5), (counter, 5), (weak, 4)):
                with self.subTest(uid=uid, element=element, version=version):
                    b, u, v = TrialV5Souls.battle(uid, soul, version)
                    v.element = element
                    trial_souls.original_enter(b, u, v)
                    b.purge(v)
                    expected = element == weak and version == 5
                    for i in range(4):
                        self.assertEqual(bool(v.value(key)), expected and i < 3)
                        v.turn += 1

    def test_use_marks_at_zero_damage_even_on_invalid_or_miss_but_not_status_or_bonus(self):
        for uid, soul, key, weak, counter, mid in self.rows:
            for case in ('普通', '无效', '未中', '失效', '属性', '额外', '重上', '旧规则'):
                with self.subTest(uid=uid, case=case):
                    b, u, v = TrialV5Souls.battle(uid, soul, 4 if case == '旧规则' else 5)
                    move = u.skills[mid] if case != '属性' else next(m for m in u.skills.values() if not m.attack)
                    c = Cast(u, v, move, True, invalid=case == '无效', missed=case == '未中',
                             hit_muted=case == '失效', bonus=case == '额外')
                    u.entries += int(case == '重上')
                    trial_souls.original_used(b, c)
                    valid = case in ('普通', '无效', '未中', '失效')
                    self.assertEqual(bool(v.value(key)), valid)
                    self.assertEqual(u.hp, 1200 if uid == 4649 and valid else 700)

    def test_special_and_physical_riders_never_double_with_the_existing_attack_hook(self):
        for sid in (37388, 37391):
            for loss in (0, 400):
                b, u, v = TrialV5Souls.battle(4649, 1849)
                c = Cast(u, v, u.skills[sid], True, damage=loss, hits=3)
                trial_souls.after_attack(b, c)
                trial_souls.original_used(b, c)
                self.assertEqual((u.hp, v.hp), (1200, 3000) if sid == 37388 else (700, 2500))
                self.assertTrue(v.value('星火之灼'))

    def test_three_hits_count_once_and_a_fresh_mark_is_not_retroactive(self):
        for uid, soul, key, weak, counter, mid in self.rows:
            b, u, v = TrialV5Souls.battle(uid, soul)
            c = Cast(u, v, u.skills[mid], True, damage=151, hits=3)
            trial_souls.original_star_hit(b, v, u, c)
            trial_souls.original_used(b, c)
            trial_souls.original_star_hit(b, v, u, c)
            self.assertEqual(v.hp, 3000)
            self.assertTrue(v.value(key))
            other = Cast(u, v, u.skills[mid], True, damage=151, hits=3)
            for _ in range(2):
                trial_souls.original_star_hit(b, v, u, other)
            self.assertEqual(v.hp, 3000-75)
            self.assertTrue(v.value(key))

    def test_the_owners_teammate_can_break_a_mark_on_a_standard_target(self):
        for uid, soul, key, weak, counter, mid in self.rows:
            for case in ('纯系', '复合系', '无效', '未中', '零伤', '额外', '无来源', '出场改变', '旧规则'):
                with self.subTest(uid=uid, case=case):
                    b = Battle([uid, 4422], [dict(uid=4422, panel={'hp': 1600})],
                               experimental=True, audit=True, rules_version=4)
                    b.rules_version = 4 if case == '旧规则' else 5
                    owner, v = b.front(0), b.front(1)
                    v.give(key, 3, removable=False)
                    b.switch(0, 1)
                    u = b.front(0)
                    u.element = counter if case != '复合系' else counter+'龙'
                    if case == '无来源':
                        owner.soul_eid = 0
                    attack = next(s for s in u.skills.values() if s.attack)
                    c = Cast(u, v, attack, True, damage=0 if case == '零伤' else 201,
                             invalid=case == '无效', missed=case == '未中', bonus=case == '额外')
                    u.entries += int(case == '出场改变')
                    trial_souls.original_star_hit(b, v, u, c)
                    extra = {'纯系': 301, '复合系': 100}.get(case, 0)
                    self.assertEqual(v.hp, 1600-extra)
                    self.assertEqual(bool(v.value(key)), case != '纯系')

    def test_1848_first_lethal_roll_is_after_shield_and_adds_actual_hp_to_both_guards(self):
        for version in (4, 5):
            for kind in ('攻击', '固定', '百分比', '真实'):
                b, u, v = TrialV5Souls.battle(4648, 1848, version)
                b.pp(u, -2)
                u.shield, u.cover = 20, 30
                v.give('先制', 2)
                v.stages['spe'] = 1
                trigger = trial_souls.original_lethal_damage
                self.assertIsNone(trigger(b, u, v, kind, 699, None))
                self.assertEqual((u.hp, u.shield, u.cover), (700, 20, 30))
                if version == 4:
                    self.assertIsNone(trigger(b, u, v, kind, 700, None))
                    self.assertTrue(v.value('先制') and v.up)
                    continue
                self.assertEqual(trigger(b, u, v, kind, 700, None), 0)
                self.assertEqual((u.hp, u.shield, u.cover), (1501, 1521, 1531))
                self.assertEqual(u.pp, {k: s.pp for k, s in u.skills.items()})
                self.assertFalse(v.value('先制') or v.up)
                b.switch(0, 1)
                b.switch(0, 0)
                self.assertIsNone(trigger(b, u, v, kind, u.hp, None))

    def test_1848_uses_heal_channel_and_does_not_reenter_during_purge(self):
        b, u, v = TrialV5Souls.battle(4648, 1848)
        v.give('先制', 1)
        trigger = trial_souls.original_lethal_damage
        purge = b.purge

        def nested(target):
            self.assertIsNone(trigger(b, u, v, '固定', u.hp, None))
            return purge(target)

        with patch.object(b, 'purge', side_effect=nested), patch.object(b, 'heal', return_value=0):
            self.assertEqual(trigger(b, u, v, '攻击', 9999, None), 0)
        self.assertEqual((u.hp, u.shield, u.cover), (700, 700, 700))


class TrialCanglanSoulsV5(unittest.TestCase):
    @staticmethod
    def cast(soul=1932, version=5):
        b, u, v = TrialV5Souls.battle(3740, soul, version)
        attack = next(s for s in u.skills.values() if s.attack)
        return b, u, v, Cast(u, v, attack, True)

    def test_1014_current_attack_and_later_attacks_gain_one_step_per_real_use(self):
        b, u, v, c = self.cast(1014)
        for i in range(1, 7):
            move = Cast(u, v, c.move, True)
            trial_souls.original_use(b, u, v, move)
            before = b.snapshot(), b.rng.getstate()
            for _ in range(2):
                self.assertEqual(trial_souls.original_damage_bonus(b, u, v, move), min(1, i*.25))
            self.assertEqual((b.snapshot(), b.rng.getstate()), before)
        trial_souls.original_leave(b, u, v, '主动')
        self.assertFalse(trial_souls.original_damage_bonus(b, u, v, c))

    def test_1932_shielded_attack_at_use_and_unshielded_at_completion_are_distinct(self):
        for initial, final, water, tears in ((1, 1, 1, 0), (1, 0, 1, 1), (0, 1, 0, 0), (0, 0, 0, 1)):
            b, u, v, c = self.cast()
            u.shield = initial
            trial_souls.original_use(b, u, v, c)
            self.assertEqual(u.memory['永恒之水'], water)
            self.assertEqual(trial_souls.original_damage_bonus(b, u, v, c), water*.25)
            c.invalid = True
            u.shield = final
            trial_souls.original_used(b, c)
            self.assertEqual(v.memory['蚀砚之泪'], tears)

    def test_1932_status_bonus_and_prior_entries_cannot_build_resources(self):
        for case in ('属性', '额外', '重上', '旧版', '错映射'):
            for shield in (0, 1):
                b, u, v, c = self.cast(version=4 if case == '旧版' else 5)
                u.shield = shield
                if case == '属性':
                    c.move = next(s for s in u.skills.values() if not s.attack)
                if case == '错映射':
                    u.soul_eid = 0
                c.bonus = case == '额外'
                u.entries += int(case == '重上')
                trial_souls.original_use(b, u, v, c)
                trial_souls.original_used(b, c)
                self.assertFalse(u.memory['永恒之水'] or v.memory['蚀砚之泪'])
                self.assertFalse(trial_souls.original_damage_bonus(b, u, v, c))

    def test_water_is_retained_only_after_eight_and_capped_there(self):
        for reason in ('主动', '驱逐'):
            for start in (6, 7, 8):
                b, u, v, c = self.cast()
                u.memory['永恒之水'] = start
                u.shield = 9
                trial_souls.original_use(b, u, v, c)
                self.assertEqual(u.memory['永恒之水'], min(8, start+1))
                trial_souls.original_leave(b, u, v, reason)
                self.assertEqual(u.memory['永恒之水'], 8 if start >= 7 else 0)

    def test_all_enemy_slots_lose_tears_only_when_canglan_falls(self):
        for reason in ('主动', '驱逐', '献祭', '阵亡'):
            b = Battle([3740, 4586], [2724, 4422], experimental=True, rules_version=4)
            b.rules_version = 5
            u, v = b.front(0), b.front(1)
            for p in b.teams[1]:
                p.memory['蚀砚之泪'] = 4
            u.memory['蚀砚之泪'] = 1
            if reason in ('阵亡', '献祭'):
                u.hp = 0
            trial_souls.original_leave(b, u, v, reason)
            self.assertEqual([p.memory['蚀砚之泪'] for p in b.teams[1]], [0 if reason == '阵亡' else 4]*2)
            self.assertEqual(u.memory['蚀砚之泪'], 1)

    def test_entry_shield_caps_only_extra_fixed_and_percentage_until_broken(self):
        for kind in ('固定', '百分比', '攻击', '真实', '属性'):
            b, u, v, c = self.cast()
            trial_souls.original_enter(b, u, v)
            adjust = trial_souls.original_before_extra_damage
            eligible = kind in ('固定', '百分比')
            self.assertEqual(adjust(b, u, v, kind, 650), 400 if eligible else 650)
            u.shield = 135
            trial_souls.original_shield_broken(b, u, v, '罩')
            self.assertEqual(adjust(b, u, v, kind, 650), 135 if eligible else 650)
            self.assertEqual(adjust(b, u, v, kind, 120), 120)
            u.shield = 0
            trial_souls.original_shield_broken(b, u, v, '盾')
            u.shield = 70
            self.assertEqual(adjust(b, u, v, kind, 650), 650)
            self.assertEqual(trial_souls.priority_bonus(b, u, c.id), 1)

    def test_three_tears_disable_shield_benefits_while_preserving_its_actual_value(self):
        for tears in (2, 3, 4):
            b, u, v, c = self.cast()
            trial_souls.original_enter(b, u, v)
            u.memory['蚀砚之泪'] = tears
            trial_souls.original_use(b, u, v, c)
            trial_souls.original_used(b, c)
            self.assertEqual((u.shield, u.memory['永恒之水'], v.memory['蚀砚之泪']),
                             (400, int(tears < 3), int(tears >= 3)))
            self.assertEqual(trial_souls.priority_bonus(b, u, c.id), int(tears < 3))
            self.assertEqual(trial_souls.original_before_extra_damage(b, u, v, '固定', 500),
                             400 if tears < 3 else 500)
            trial_effects.hit(b, Cast(u, v, u.skills[26428], True))
            self.assertEqual(set(u.stages.values()), {2 if tears < 3 else 1})

    def test_skip_pp_cost_is_a_pure_query_only_for_1932_without_an_effective_shield(self):
        for soul, version in ((1014, 5), (1932, 5), (1932, 4)):
            b, u, v, c = self.cast(soul, version)
            for shield, tears in ((0, 0), (1, 0), (400, 3)):
                u.shield = shield
                u.memory['蚀砚之泪'] = tears
                before = b.snapshot(), b.rng.getstate(), list(b.log)
                for sid in u.skills:
                    expected = soul == 1932 and version == 5 and (not shield or tears >= 3)
                    self.assertEqual(trial_souls.original_skip_pp_cost(b, u, v, sid), expected)
                self.assertFalse(trial_souls.original_skip_pp_cost(b, u, v, 0))
                self.assertEqual((b.snapshot(), b.rng.getstate(), b.log), before)

    def test_water_and_tears_on_active_pair_lock_weakness_for_two_future_turns(self):
        for water, tears in ((0, 1), (1, 0), (1, 1)):
            b, u, v, c = self.cast()
            u.memory['永恒之水'], v.memory['蚀砚之泪'] = water, tears
            trial_souls.original_finish(b, u, v)
            self.assertFalse(v.value('锁弱化'))
            for i in range(1, 4):
                v.turn += 1
                self.assertEqual(bool(v.value('锁弱化')), bool(water and tears and i <= 2))


class TrialEmperorV5(unittest.TestCase):
    def test_only_lethal_damage_in_the_first_two_turns_of_first_entry_is_retained(self):
        for entry, stay, hp, amount, expected in ((1, 1, 100, 99, None), (1, 1, 100, 100, 99),
                                                 (1, 2, 100, 222, 99), (1, 2, 1, 10, 0),
                                                 (1, 3, 100, 100, None), (2, 1, 100, 100, None)):
            for kind in ('攻击', '固定', '百分比', '真实', '属性'):
                with self.subTest(entry=entry, stay=stay, hp=hp, kind=kind):
                    b, u, v = TrialV5Souls.battle(3512, 821)
                    u.entries, u.stay, u.hp = entry, stay, hp
                    retained = trial_souls.original_lethal_damage(b, u, v, kind, amount, None)
                    self.assertEqual(retained, expected)
                    self.assertEqual(v.hp, 3000-(amount if kind == '攻击' and expected is not None else 0))
                    self.assertEqual(u.hp, hp)

    def test_lethal_attack_reflects_before_retention_as_fixed_and_never_bounces(self):
        b, u, v = TrialV5Souls.battle(3512, 821)
        v.give('弹粉', 1)
        v.resist['固定'], v.cover = 20, 40
        u.hp = 100
        # 弹粉 also grants immunity. Its immunity still applies to a reflected
        # packet, but a second reflection would damage the original defender.
        self.assertEqual(trial_souls.original_lethal_damage(b, u, v, '攻击', 500, None), 99)
        self.assertEqual((u.hp, v.hp, v.cover), (100, 3000, 40))
        v.effects.pop('弹粉')
        for _ in range(2):
            self.assertEqual(trial_souls.original_lethal_damage(b, u, v, '攻击', 500, None), 99)
        self.assertEqual((u.hp, v.hp, v.cover), (100, 2240, 0))
        events = b.ledger.report(b)['events']
        self.assertEqual([e['kind'] for e in events], ['固定']*3)
        self.assertEqual([e['loss'] for e in events], [0, 360, 400])

    def test_successor_guard_requires_a_real_defeat_of_a_valid_soul_in_rule_five(self):
        for case in ('被击败', '献祭', '不触发遗愿', '消逝', '旧版', '仍生存', '错映射', '非当前'):
            b, u, v = TrialV5Souls.battle(3512, 821, 4 if case == '旧版' else 5)
            if case == '非当前':
                b.switch(0, 1)
            if case == '错映射':
                u.soul_eid = 0
            if case != '仍生存':
                u.hp = 0
            u.temp['主动退场'] = int(case == '献祭')
            u.temp['不触发遗愿'] = int(case == '不触发遗愿')
            u.memory['消逝'] = int(case == '消逝')
            trial_souls.original_defeated(b, u, v)
            self.assertEqual(b.party[0].get('后继攻击固定减伤', 0), 2 if case == '被击败' else 0)
            self.assertNotIn('后继攻击固定减伤', b.party[1])

    def test_stale_expected_args_and_wrong_play_modes_never_claim_a_lethal_hit(self):
        for case in ('错映射', '旧版', '已阵亡', '非当前'):
            b, u, v = TrialV5Souls.battle(3512, 821, 4 if case == '旧版' else 5)
            if case == '非当前':
                b.switch(0, 1)
            if case == '错映射':
                u.soul_eid = 0
            if case == '已阵亡':
                u.hp = 0
            self.assertIsNone(trial_souls.original_lethal_damage(b, u, v, '攻击', 900, None))
            self.assertEqual(v.hp, 3000)


class TrialRingV6(unittest.TestCase):
    @staticmethod
    def setup_pair(version=6, soul=1482, *, attack=True, **flags):
        b, u, v = TrialV5Souls.battle(4258, soul, version)
        own = Cast(u, v, u.skills[27680], True)
        enemy = Cast(v, u, next(m for m in v.skills.values() if m.attack == attack), False, **flags)
        return b, u, v, own, enemy

    def test_assault_zero_loss_needs_a_hit_but_not_a_valid_hit_clause(self):
        for case in ('零伤', '命中失效', '免攻', '未中', '中断', '额外', '旧版'):
            b, u, v, _, _ = self.setup_pair(5 if case == '旧版' else 6)
            c = Cast(u, v, u.skills[35285], True, missed=case == '未中', invalid=case == '免攻',
                     bonus=case == '额外', hit_muted=case == '命中失效')
            c.interrupted = case == '中断'
            trial_effects.used(b, c)
            self.assertEqual((u.hp, v.hp), (700, 3000))
            self.assertFalse(v.value('封属'))
            v.turn += 1
            self.assertEqual(bool(v.value('封属')), case in ('零伤', '命中失效'))
            if v.value('封属'):
                seal = v.effects['封属']
                self.assertEqual((seal.start, seal.stop), (2, 3))

    def test_mine_waits_for_an_actual_skill_use_then_hits_only_at_turn_end(self):
        for attack in (False, True):
            for failure in ('正常', '我方无效', '对方无效', '对方未中'):
                b, u, v, own, c = self.setup_pair(attack=attack, invalid=failure == '对方无效', missed=failure == '对方未中')
                own.invalid = failure == '我方无效'
                v.resist['固定'] = 25
                v.cover = 35
                trial_souls.original_used(b, own)
                trial_souls.original_turn_end(b, u, v)
                self.assertEqual((v.hp, u.charges['归零诡雷']), (3000, 1))
                u.reset_turn()
                v.reset_turn()
                trial_souls.original_opponent_use(b, u, v, c)
                trial_souls.original_finish(b, u, v)
                self.assertEqual((v.hp, u.charges['归零诡雷']), (3000, 0))
                trial_souls.original_turn_end(b, u, v)
                trial_souls.original_turn_end(b, u, v)
                self.assertEqual((v.hp, v.cover), (2810, 0))
                event, = [e for e in b.ledger.report(b)['events'] if e['kind'] == '固定']
                self.assertEqual(event['raw'], 300)

    def test_barrier_only_responds_to_actual_combined_attack_loss(self):
        for damage in (0, 1, 299, 300, 301):
            b, u, v, _, c = self.setup_pair(hits=2, damage=damage, raw=999, hit_muted=True)
            v.give('降先制', 2, 2)
            b.pp(u, -2)
            old_u, old_v = dict(u.pp), dict(v.pp)
            trial_souls.original_on_attack(b, u, v, c)
            trial_souls.original_finish(b, u, v)
            self.assertEqual((u.pp, v.pp), (old_u, old_v))
            self.assertFalse(v.value('归零屏障降先制'))
            trial_souls.original_turn_end(b, u, v)
            trial_souls.original_turn_end(b, u, v)
            affected = int(0 < damage < 300)
            self.assertEqual(u.pp, {k: val+affected for k, val in old_u.items()})
            self.assertEqual(v.pp, {k: val-affected for k, val in old_v.items()})
            v.turn += 1
            self.assertEqual((v.value('归零屏障降先制'), v.value('降先制')), (int(damage > 300), 2))
            v.turn += 1
            self.assertFalse(v.value('归零屏障降先制'))

    def test_mine_and_barrier_coexist_but_do_not_follow_a_replacement(self):
        for case in ('同次出场', '自身再入场', '对方再入场', '自身离场', '替代魂印', '旧版', '额外'):
            b, u, v, own, c = self.setup_pair(5 if case == '旧版' else 6,
                                                2139 if case == '替代魂印' else 1482,
                                                damage=111, bonus=case == '额外')
            b.pp(u, -1)
            prior = dict(u.pp)
            trial_souls.original_used(b, own)
            trial_souls.original_opponent_use(b, u, v, c)
            trial_souls.original_on_attack(b, u, v, c)
            if case == '自身再入场':
                u.entries += 1
            elif case == '对方再入场':
                v.entries += 1
            elif case == '自身离场':
                b.switch(0, 1)
            trial_souls.original_turn_end(b, u, v)
            self.assertEqual(v.hp, 2700 if case == '同次出场' else 3000)
            self.assertEqual(sum(u.pp.values())-sum(prior.values()), len(prior) if case == '同次出场' else 0)
            self.assertEqual(u.charges['归零诡雷'], int(case == '额外'))

    def test_no_barrier_on_status_miss_or_without_using_the_soul(self):
        for case in ('属性', '无效', '未中', '额外', '错误映射'):
            b, u, v, own, c = self.setup_pair(attack=case != '属性', damage=155, missed=case == '未中',
                                                invalid=case == '无效', bonus=case == '额外')
            if case == '错误映射':
                u.soul_eid = 0
            old = dict(v.pp)
            trial_souls.original_on_attack(b, u, v, c)
            trial_souls.original_turn_end(b, u, v)
            self.assertEqual(v.pp, old)


class TrialAngelV5(unittest.TestCase):
    @staticmethod
    def setup_cast(version=5, *, attack=True, **flags):
        b, u, v = TrialV5Souls.battle(4355, 1579, version)
        mid = next(mid for mid, move in v.skills.items() if move.attack == attack)
        return b, u, v, Cast(v, u, v.skills[mid], False, **flags)

    @staticmethod
    def repeat(b, u, v):
        for unit in (u, v):
            unit.turn += 1
            unit.reset_turn()
        b.turn += 1

    def test_punishment_samples_unboosted_state_at_each_attack_and_spends_just_once(self):
        b, u, v, c = self.setup_cast()
        u.hp = 1501
        u.give('闪避攻击', 3, .25)
        u.shield, u.cover, v.shield, v.cover = 11, 22, 123, 234
        v.stages['atk'] = 1
        trial_souls.original_opponent_use(b, u, v, c)
        self.assertTrue(c.soul_evasion)
        self.assertFalse(c.missed)
        self.assertEqual(u.value('闪避攻击'), .25)
        self.assertEqual((u.shield, u.cover, v.shield, v.cover), (134, 256, 0, 0))
        self.assertEqual((v.stages['def'], v.stages['spd'], v.stages['atk']), (-2, -2, 1))
        v.shield = 65
        for stage in (1, -1, 0):
            u.stages['spe'] = stage
            again = Cast(v, u, c.move, False)
            trial_souls.original_opponent_use(b, u, v, again)
            self.assertEqual(bool(getattr(again, 'soul_evasion', False)), stage <= 0)
        trial_souls.original_finish(b, u, v)
        self.assertEqual((u.shield, v.shield, v.stages['def']), (134, 65, -2))
        self.repeat(b, u, v)
        trial_souls.original_finish(b, u, v)
        self.assertEqual((u.shield, v.shield, v.stages['def']), (199, 0, -4))

    def test_punishment_only_sets_zero_if_immune_and_an_actual_boost_was_removed(self):
        for case in ('先于行动', '行动后', '锁强化', '无提升', '双防已达下限'):
            b, u, v, c = self.setup_cast()
            v.stages.update(atk=int(case != '无提升'), spa=-1)
            if case == '双防已达下限':
                v.stages.update({'def': -6, 'spd': -6})
            else:
                v.give('免弱化', 3)
            if case == '锁强化':
                v.give('锁强化', 3)
            v.acted = case == '行动后'
            if v.acted:
                trial_souls.original_finish(b, u, v)
            else:
                trial_souls.original_opponent_use(b, u, v, c)
            self.assertEqual((v.stages['atk'], v.stages['spa']), (int(case in ('锁强化', '双防已达下限')), -1))
            self.assertEqual(v.value('诫罚双攻归零'), int(case == '先于行动'))
            self.repeat(b, u, v)
            self.assertEqual(v.value('诫罚双攻归零'), int(case == '行动后'))

    def test_forgiveness_once_on_hit_even_when_zero_and_cures_only_fatigue_and_fear(self):
        for case in ('命中', '零伤', '未中', '无效', '额外', '属性', '命中效果失效'):
            b, u, v, c = self.setup_cast(attack=case != '属性', invalid=case == '无效', missed=case == '未中',
                                         bonus=case == '额外', hit_muted=case == '命中效果失效',
                                         damage=0 if case == '零伤' else 20)
            u.hp = 200
            u.status.update(疲惫=3, 害怕=3, 烧伤=4)
            u.give('禁疗', 3)
            trial_souls.original_on_attack(b, u, v, c)
            early = case in ('命中', '零伤', '命中效果失效')
            self.assertEqual(u.hp, 1200 if early else 200)
            self.assertEqual(len(u.status), 1 if early else 3)
            trial_souls.original_finish(b, u, v)
            self.assertEqual((u.hp, u.status), (1200, {'烧伤': 4}))
            u.hp = 1
            trial_souls.original_on_attack(b, u, v, c)
            trial_souls.original_finish(b, u, v)
            self.assertEqual(u.hp, 1)

    def test_angel_strict_half_independent_clocks_and_wrong_owners(self):
        for case in ('恰好一半', '低半血', '低半血有强化', '低半血对手已死', '旧版', '错映射', '已退场'):
            b, u, v, c = self.setup_cast(4 if case == '旧版' else 5)
            u.limit_hp(1500)
            u.hp = 750 if case == '恰好一半' else 749
            v.shield = 160
            if case == '低半血有强化':
                u.stages['atk'] = 1
            if case == '错映射':
                u.soul_eid = 0
            if case == '已退场':
                b.switch(0, 1)
            if case == '低半血对手已死':
                v.hp = 0
            trial_souls.original_finish(b, u, v)
            self.assertEqual(u.shield, 160 if case in ('恰好一半', '低半血') else 0)
            self.assertEqual(u.hp, 750 if case == '恰好一半' else 1249 if case.startswith('低半血') else 749)

    def test_punishment_does_not_reenter_during_barrier_removal(self):
        b, u, v, c = self.setup_cast()
        v.shield = 99
        clear = b.clear_shield

        def react(target):
            trial_souls.original_finish(b, u, v)
            return clear(target)

        with patch.object(b, 'clear_shield', side_effect=react) as remove:
            trial_souls.original_opponent_use(b, u, v, c)
            remove.assert_called_once_with(v)
        self.assertEqual((u.shield, v.shield), (99, 0))


class TrialLightV5(unittest.TestCase):
    @staticmethod
    def battle(version=5):
        return TrialV5Souls.battle(3577, 881, version)

    def test_light_weakening_immunity_is_specific_and_query_only(self):
        for case in ('正式', '场下', '错映射', '旧版'):
            b, u, v = self.battle(4 if case == '旧版' else 5)
            if case == '场下':
                b.switch(0, 1)
            if case == '错映射':
                u.soul_eid = 0
            before = b.snapshot(), b.rng.getstate(), list(b.log)
            for kind in ('弱化', '攻击', '属性', '异常', '弱化'):
                self.assertEqual(trial_souls.original_immune(b, u, v, kind), case == '正式' and kind == '弱化')
            self.assertEqual((b.snapshot(), b.rng.getstate(), b.log), before)

    def test_light_blessing_grants_one_hp_for_each_lethal_packet_that_turn_only(self):
        for kind in ('攻击', '固定', '百分比', '真实', '属性'):
            with self.subTest(kind=kind):
                b, u, v = self.battle()
                self.assertIsNone(trial_souls.original_lethal_damage(b, u, v, kind, 699, None))
                self.assertEqual(trial_souls.original_lethal_damage(b, u, v, kind, 700, None), 699)
                u.hp = 1
                self.assertEqual(trial_souls.original_lethal_damage(b, u, v, kind, 1234, None), 0)
                u.status.update(疲惫=3, 流血=4)
                self.assertFalse(u.charges['圣光祝福增伤'])
                trial_souls.original_finish(b, u, v)
                self.assertEqual((u.status, u.charges['圣光祝福增伤']), ({}, 3))
                u.status['害怕'] = 3
                trial_souls.original_finish(b, u, v)
                self.assertIn('害怕', u.status)
                self.assertEqual(trial_souls.original_lethal_damage(b, u, v, kind, 11, None), 0)
                b.turn += 1
                self.assertIsNone(trial_souls.original_lethal_damage(b, u, v, kind, 11, None))
                b.switch(0, 1)
                b.switch(0, 0)
                self.assertIsNone(trial_souls.original_lethal_damage(b, u, v, kind, 11, None))

    def test_interrupted_battle_does_not_settle_last_turn_blessing(self):
        b, u, v = self.battle()
        trial_souls.original_lethal_damage(b, u, v, '攻击', 700, None)
        b.turn += 1
        u.turn = b.turn
        u.reset_turn()
        u.status['烧伤'] = 5
        trial_souls.original_finish(b, u, v)
        self.assertEqual((u.status['烧伤'], u.charges['圣光祝福增伤']), (5, 0))

    def test_three_attack_uses_spend_once_each_including_miss_and_multiple_segments(self):
        b, u, v = self.battle()
        trial_souls.original_lethal_damage(b, u, v, '固定', 711, None)
        trial_souls.original_finish(b, u, v)
        for mid, bonus in ((31846, True), (26032, False)):
            c = Cast(u, v, u.skills[mid], True, bonus=bonus)
            trial_souls.after_attack(b, c)
            self.assertFalse(trial_souls.original_damage_bonus(b, u, v, c))
            self.assertEqual(u.charges['圣光祝福增伤'], 3)
        for i in range(4):
            c = Cast(u, v, u.skills[31846], True, hits=4, damage=280, hit_muted=True, missed=i == 1)
            before = b.snapshot(), b.rng.getstate(), list(b.log)
            for _ in range(4):
                self.assertEqual(trial_souls.original_damage_bonus(b, u, v, c), 1.5 if i in (0, 2) else 0)
            self.assertEqual((b.snapshot(), b.rng.getstate(), b.log), before)
            trial_souls.after_attack(b, c)
            trial_souls.after_attack(b, c)
            self.assertEqual(u.charges['圣光祝福增伤'], max(0, 2-i))
            trial_souls.original_action_end(b, u, v)

    def test_attack_end_defers_threshold_and_zero_damage_includes_failed_attacks(self):
        for damage, flags in ((0, {}), (0, {'invalid': True}), (0, {'missed': True}),
                              (279, {}), (280, {}), (281, {'hit_muted': True})):
            with self.subTest(damage=damage, flags=flags):
                b, u, v = self.battle()
                v.resist['百分比'] = 25
                c = Cast(u, v, u.skills[31846], True, damage=damage, **flags)
                trial_effects.used(b, c)
                self.assertEqual((u.hp, v.hp), (700, 3000))
                self.assertNotIn('必暴', u.effects)
                self.assertNotIn('封属', v.effects)
                for _ in range(2):
                    trial_souls.original_action_end(b, u, v)
                self.assertEqual((u.hp, v.hp), (700+750*(damage < 280), 3000-750*(damage != 280)))
                self.assertFalse(v.value('封属') or u.value('必暴'))
                u.turn = v.turn = 2
                self.assertEqual((bool(v.value('封属')), bool(u.value('必暴'))), (damage > 280, damage < 280))

    def test_attack_end_requires_same_entries_and_a_real_ordinary_attack(self):
        for case in ('未用', '属性', '额外', '离场', '对手返场', '错映射'):
            b, u, v = self.battle()
            mid = 26032 if case == '属性' else 31846
            c = Cast(u, v, u.skills[mid], True, damage=170, bonus=case == '额外')
            if case != '未用':
                trial_souls.after_attack(b, c)
            if case == '错映射':
                u.soul_eid = 0
            if case == '离场':
                u.entries += 1
            if case == '对手返场':
                v.entries += 1
            trial_souls.original_action_end(b, u, v)
            self.assertEqual((u.hp, v.hp), (700, 3000))
            self.assertNotIn('必暴', u.effects)

    def test_marodis_zero_attack_grants_next_critical_but_not_when_unable_to_act(self):
        for case in ('零伤', '未中', '无效', '属性', '额外', '未动', '旧版'):
            b, u, v = TrialV5Souls.battle(3739, 1017, 4 if case == '旧版' else 5)
            mid = 26426 if case == '属性' else 32664
            c = Cast(u, v, u.skills[mid], True, invalid=case == '无效', missed=case == '未中', bonus=case == '额外')
            if case != '未动':
                trial_souls.after_attack(b, c)
            self.assertFalse(u.value('必暴'))
            u.turn += 1
            self.assertEqual(bool(u.value('必暴')), case in ('零伤', '未中', '无效'))


class TrialRebirthV5(unittest.TestCase):
    def test_rebirth_once_per_battle_uses_full_hp_and_does_not_reset_pp_or_status(self):
        b, u, v = TrialV5Souls.battle(3739, 1017)
        u.hp = 0
        u.pp[32664] = 0
        u.status['烧伤'] = 5
        u.give('禁疗', 3)
        v.stages.update(atk=2, acc=-3)
        v.give('减伤', 2)
        v.give('免异常', 3, removable=False)
        with patch.object(b, 'chance', return_value=True) as roll:
            trial_souls.original_survive_damage(b, u, v, '攻击', 700, None)
            self.assertEqual((u.hp, u.pp[32664], u.status), (1501, 0, {'烧伤': 5}))
            self.assertEqual((v.stages['atk'], v.stages['acc']), (0, -3))
            self.assertFalse(v.value('减伤') or v.value('封属'))
            self.assertTrue(v.value('免异常'))
            b.switch(0, 1)
            b.switch(0, 0)
            u.hp = 0
            trial_souls.original_survive_damage(b, u, v, '固定', 700, None)
            roll.assert_called_once_with(.5)
            self.assertEqual(u.hp, 0)
            self.assertFalse(v.value('封属'))

    def test_failed_rebirth_blocks_three_available_attribute_turns_without_dispelling(self):
        for case in ('未动', '本招', '行动开始', '使用技能', '已动'):
            with self.subTest(case=case):
                b, u, v = TrialV5Souls.battle(3739, 1017)
                u.hp = 0
                v.stages['atk'] = 2
                v.give('减伤', 6)
                v.acted = case == '已动'
                v.temp[case] = 1
                c = Cast(v, u, next(iter(v.skills.values())), False) if case == '本招' else None
                with patch.object(b, 'chance', return_value=False) as roll:
                    trial_souls.original_survive_damage(b, u, v, '固定', 700, c)
                    trial_souls.original_survive_damage(b, u, v, '固定', 700, c)
                    roll.assert_called_once_with(.5)
                self.assertEqual((u.hp, v.stages['atk'], v.value('减伤')), (0, 2, 1))
                first = 1 if case == '未动' else 2
                for turn in range(1, 6):
                    v.turn = turn
                    self.assertEqual(bool(v.value('封属')), first <= turn < first+3)

    def test_rebirth_mark_precedes_reentrant_purge_and_respects_both_locks(self):
        b, u, v = TrialV5Souls.battle(3739, 1017)
        u.hp = 0
        v.stages['atk'] = 1
        v.give('锁强化', 1)
        v.give('锁回合', 1)
        with patch.object(b, 'chance', return_value=True):
            trial_souls.original_survive_damage(b, u, v, '归零', 700, None)
        self.assertEqual((u.hp, v.stages['atk'], v.value('锁回合')), (1501, 1, 1))
        b, u, v = TrialV5Souls.battle(3739, 1017)
        u.hp = 0
        def reaction(_):
            u.hp = 0
            trial_souls.original_survive_damage(b, u, v, '真实', 1501, None)
        with patch.object(b, 'chance', return_value=True) as roll, patch.object(b, 'purge', reaction):
            trial_souls.original_survive_damage(b, u, v, '攻击', 700, None)
            roll.assert_called_once_with(.5)
            self.assertEqual(u.hp, 0)

    def test_only_own_live_battle_death_can_roll_and_a_dead_enemy_is_not_affected(self):
        for case in ('旧版', '献祭', '消逝', '不触发遗愿', '仍有体力', '错映射', '场下', '零损失', '错目标', '对手已死'):
            with self.subTest(case=case):
                b, u, v = TrialV5Souls.battle(3739, 1017, 4 if case == '旧版' else 5)
                if case == '场下':
                    b.switch(0, 1)
                if case == '错映射':
                    u.soul_eid = 0
                if case != '仍有体力':
                    u.hp = 0
                u.temp['主动退场'] = int(case == '献祭')
                u.temp['不触发遗愿'] = int(case == '不触发遗愿')
                u.memory['消逝'] = int(case == '消逝')
                if case == '对手已死':
                    v.hp = 0
                loss = 0 if case == '零损失' else 700
                with patch.object(b, 'chance', return_value=False) as roll:
                    trial_souls.original_survive_damage(b, u, u if case == '错目标' else v, '真实', loss, None)
                    self.assertEqual(roll.call_count, int(case == '对手已死'))
                self.assertNotIn('封属', v.effects)


class TrialSoulReactionsV5(unittest.TestCase):
    def test_jetro_uses_bearer_vs_attacker_types_and_only_reduces_attack_damage(self):
        for soul in (1583, 1905):
            for kind in ('攻击', '固定', '百分比', '真实', '属性'):
                for factor in (.5, 1., 1.5, 2., 4.):
                    with self.subTest(soul=soul, kind=kind, factor=factor):
                        b, u, v = TrialV5Souls.battle(4358, soul)
                        c = Cast(v, u, v.skills[17226], True)
                        with patch.object(trial_souls, 'effectiveness', return_value=factor) as matchup:
                            amount = trial_souls.original_incoming_damage(b, u, v, kind, 307, c)
                            expected = int(307/min(factor, 2)) if kind == '攻击' and factor > 1 else 307
                            self.assertEqual(amount, expected)
                            if kind == '攻击':
                                matchup.assert_called_once_with(u.element, v.element)
                        b.rules_version = 4
                        self.assertEqual(trial_souls.original_incoming_damage(b, u, v, kind, 307, c), 307)

    def test_jetro_leaves_other_stays_bonus_and_wrong_bindings_untouched(self):
        for case in ('退场', '额外', '错映射'):
            b, u, v = TrialV5Souls.battle(4358, 1905)
            c = Cast(v, u, v.skills[17226], True, bonus=case == '额外')
            if case == '退场':
                b.switch(0, 1)
            if case == '错映射':
                u.soul_eid = 0
            with patch.object(trial_souls, 'effectiveness', return_value=2):
                self.assertEqual(trial_souls.original_incoming_damage(b, u, v, '攻击', 300, c), 300)

    def test_1810_samples_hp_and_weakness_at_start_only_for_fixed_or_percentage(self):
        for hp, stage, version, less, more in ((699, 0, 5, 60, 0), (701, 1, 5, 0, 30),
                                               (700, 0, 5, 0, 0), (699, -1, 5, 0, 0),
                                               (701, -1, 5, 0, 0), (701, 0, 4, 0, 0)):
            b, u, v = TrialV5Souls.battle(4605, 1810, version)
            u.hp, v.hp = hp, 700
            u.stages['spe'] = stage
            trial_souls.original_start(b, u, v)
            u.hp, v.hp = v.hp, u.hp
            u.stages['spe'] = -stage
            self.assertEqual(u.value('固定百分比承伤降低'), less)
            before = b.snapshot(), list(b.log), b.rng.getstate()
            for kind in ('固定', '百分比', '攻击', '真实', '属性'):
                eligible = kind in ('固定', '百分比')
                for _ in range(2):
                    # The engine adds the ordinary rate to other reductions.
                    # A second cap-stage reduction here would double-count.
                    self.assertEqual(trial_souls.original_before_extra_damage(b, u, v, kind, 107), 107)
                    self.assertEqual(trial_souls.original_extra_damage_bonus(b, u, v, kind),
                                     more/100 if eligible else 0)
            self.assertEqual((b.snapshot(), b.log, b.rng.getstate()), before)
            u.turn += 1
            self.assertFalse(u.value('固定百分比承伤降低'))
            self.assertEqual(trial_souls.original_extra_damage_bonus(b, u, v, '百分比'), 0)

    def test_1690_one_attempt_per_clear_and_failed_petrification_grants_shield_after_purge(self):
        for case in ('生效', '免疫', '反弹', '转换', '锁回合', '无消除', '旧版'):
            with self.subTest(case=case):
                b, u, v = TrialV5Souls.battle(4163, 1690, 4 if case == '旧版' else 5)
                v.give('先制', 1)
                u.shield = 20
                if case in ('免疫', '锁回合'):
                    v.give('免异常', 1)
                if case == '锁回合':
                    v.give('锁回合', 1)
                if case == '反弹':
                    v.give('弹控', 1)
                removed = {} if case == '无消除' else {'atk': 2, 'spa': 3}
                # A status conversion can return success without petrifying.
                inflict = b.inflict

                def convert(src, dst, name, *args, **kwargs):
                    if case == '转换':
                        dst.status['星赐'] = dst.turn+2
                        return True
                    return inflict(src, dst, name, *args, **kwargs)

                with patch.object(b, 'inflict', side_effect=convert) as apply:
                    trial_souls.original_boosts_cleared(b, u, v, removed)
                    self.assertEqual(apply.call_count, 2 if case == '反弹' else int(case not in ('无消除', '旧版')))
                failed = case in ('免疫', '锁回合', '反弹', '转换')
                self.assertEqual(u.shield, 20+500*failed)
                self.assertEqual(bool(v.value('先制')), not failed or case == '锁回合')
                self.assertEqual('石化' in v.status, case == '生效')
                self.assertEqual('石化' in u.status, case == '反弹')

class TrialFeathersV5(unittest.TestCase):
    @staticmethod
    def battle(side=0, version=5, ally=4950):
        allies = [dict(uid=ally, panel={'hp': 1400}), dict(uid=4732, panel={'hp': 1500})]
        other = [dict(uid=2724, panel={'hp': 3000})]
        b = Battle(*((allies, other) if not side else (other, allies)), seed=1, audit=True,
                   experimental=True, rules_version=4)
        b.rules_version = version
        u, p = b.teams[side]
        v = b.enemy(u)
        b.phase = '开局'
        trial_souls.original_initialize(b, p, v)
        b.phase = '回合结束后'
        return b, u, p, v

    def test_opening_on_bench_does_not_refresh_an_exhausted_stack(self):
        for side in (0, 1):
            b, u, p, v = self.battle(side)
            self.assertFalse(u.trial_only)
            self.assertEqual(p.memory['神羽'], 7)
            for count in (6, 0):
                p.memory['神羽'] = count
                b.phase = '开局'
                trial_souls.original_initialize(b, p, v)
                self.assertEqual(p.memory['神羽'], count)
            p.memory.pop('神羽')
            b.phase = '回合开始'
            trial_souls.original_initialize(b, p, v)
            self.assertNotIn('神羽', p.memory)
            b, u, p, v = self.battle(side, 4)
            self.assertNotIn('神羽', p.memory)

    def test_team_adjustment_uses_two_strict_comparisons_and_direct_hp(self):
        for ally in (4950, 4586):
            for hp, source, expected in ((700, 1500, 700), (699, 1500, 1400), (699, 699, 699),
                                         (699, 698, 699), (699, 700, 700), (0, 700, 0), (1, 0, 1)):
                with self.subTest(ally=ally, hp=hp, source=source):
                    b, u, p, v = self.battle(ally=ally)
                    b.set_hp(u, hp, '准备')
                    b.set_hp(p, source, '准备')
                    u.give('禁疗', 1)
                    v.give('抑疗', 1)
                    trial_souls.original_team_after_turn(b, u, v)
                    self.assertEqual((u.hp, p.hp, p.memory['神羽']), (expected, source, 7-(expected > hp)))
                    report = b.ledger.report(b)
                    self.assertFalse(any(item['residual'] for item in report['net']))
                    rows = [e for e in report['events'] if e['reason'] == '神羽']
                    self.assertEqual(len(rows), int(expected > hp))
                    if rows:
                        self.assertEqual((rows[0]['kind'], rows[0]['recovered']), ('增加体力', expected-hp))

    def test_bench_support_requires_matching_living_owner_and_active_other_member(self):
        for case in ('消逝', '错配', '旧版', '无羽', '切换', '己方阵亡'):
            b, u, p, v = self.battle()
            u.hp = 50
            if case == '消逝':
                p.memory['消逝'] = 1
            if case == '错配':
                p.soul_eid = 0
            if case == '旧版':
                b.rules_version = 4
            if case == '无羽':
                p.memory['神羽'] = 0
            if case == '切换':
                b.switch(u.side, p.slot)
            if case == '己方阵亡':
                u.hp = 0
            before = u.hp, p.memory.copy()
            trial_souls.original_team_after_turn(b, u, v)
            self.assertEqual((u.hp, p.memory), before)

    def test_switch_preserves_feathers_and_current_owner_heals_once_per_turn_end(self):
        b, u, p, v = self.battle()
        u.hp, p.hp = 100, 700
        trial_souls.original_team_after_turn(b, u, v)
        self.assertEqual((u.hp, p.memory['神羽']), (700, 6))
        b.switch(u.side, p.slot)
        trial_souls.original_team_after_turn(b, p, v)
        self.assertEqual((p.hp, p.memory['神羽']), (700, 6))
        trial_souls.original_turn_end(b, p, v)
        self.assertEqual(p.hp, 1000)
        v.give('抑疗', 1)
        trial_souls.original_turn_end(b, p, v)
        self.assertEqual(p.hp, 1150)
        b.switch(u.side, u.slot)
        trial_souls.original_turn_end(b, p, v)
        self.assertEqual((p.hp, p.memory['神羽']), (1150, 6))

    def test_only_used_attacks_after_last_feather_put_the_target_to_sleep(self):
        b, u, p, v = self.battle()
        for count in range(7):
            u.hp = 100
            trial_souls.original_team_after_turn(b, u, v)
            self.assertEqual(p.memory['神羽'], 6-count)
        u.hp = 100
        trial_souls.original_team_after_turn(b, u, v)
        self.assertEqual(u.hp, 100)
        b.switch(u.side, p.slot)
        for case in ('攻击', '未中', '无效', '额外', '属性', '尚有', '未初始化', '旧版'):
            v.status.clear()
            b.rules_version = 4 if case == '旧版' else 5
            mid = 28976 if case == '属性' else 37813
            c = Cast(p, v, p.skills[mid], True, missed=case == '未中', invalid=case == '无效', bonus=case == '额外')
            if case == '未初始化':
                p.memory.pop('神羽')
            else:
                p.memory['神羽'] = int(case == '尚有')
            trial_souls.original_used(b, c)
            self.assertEqual('睡眠' in v.status, case in ('攻击', '未中', '无效'))

    def test_extra_reduction_is_a_pure_rate_over_other_living_slots(self):
        b = Battle([4732, 4950, 4586, 4163, 4605, 4808], [2724], audit=True,
                   experimental=True, rules_version=4)
        u, pair, dead, absent, *_ = b.teams[0]
        v = b.enemy(u)
        c = Cast(v, u, v.skills[17226], True)
        self.assertEqual(trial_souls.original_extra_attack_reduction(b, u, v, c), 0)
        b.rules_version = 5
        self.assertEqual(trial_souls.original_extra_attack_reduction(b, u, v, c), .25)
        dead.hp, absent.memory['消逝'] = 0, 1
        pair.hp = 0
        self.assertGreater(pair.reserve.hp, 0)
        before = b.snapshot(), list(b.log), b.rng.getstate()
        for _ in range(3):
            self.assertEqual(trial_souls.original_extra_attack_reduction(b, u, v, c), .15)
        self.assertEqual((b.snapshot(), b.log, b.rng.getstate()), before)
        pair.reserve.hp = 0
        self.assertEqual(trial_souls.original_extra_attack_reduction(b, u, v, c), .1)
        u.soul_eid = 0
        self.assertEqual(trial_souls.original_extra_attack_reduction(b, u, v, c), 0)

class TrialOscarV5(unittest.TestCase):
    @staticmethod
    def battle(soul, fifth=31057, version=5):
        owner = dict(uid=3425, soul=soul, moves=(38525, 25636, 25635, 31056, fifth))
        b = Battle([owner, 4586], [2724], experimental=True, rules_version=4, audit=True)
        b.rules_version = version
        return b, b.front(0), b.front(1)

    @staticmethod
    def react(b, u, v, mid=23977, **kwargs):
        c = Cast(v, u, v.skills[mid], True, **kwargs)
        trial_souls.original_opponent_use(b, u, v, c)
        return c.invalid

    def test_only_reviewed_37198_enables_2125_even_if_its_pp_is_zero(self):
        self.assertEqual(trigger_tag(2125), 'iconInherent')
        for version in (1, 2, 3, 4, 5):
            self.assertEqual(trial_effects.has(37198, 2125, rules_version=version), version == 5)
        for soul in (740, 1030):
            b, u, v = self.battle(soul, 37198)
            u.pp[37198] = 0
            state = b.rng.getstate()
            for _ in range(3):
                self.assertTrue(self.react(b, u, v))
            self.assertEqual(b.rng.getstate(), state)
            self.assertFalse(self.react(b, u, v, 17226))
            rows = [row for event in b.ledger.report(b)['rules'] for row in event.get('seerapi', ())
                    if row['effect_id'] == 2125]
            self.assertEqual([row['args'] for row in rows], [[], [], []])

    def test_failure_arms_next_round_or_next_attribute_use_only(self):
        for soul in (740, 1030):
            for gap in (0, 1, 2):
                with self.subTest(soul=soul, gap=gap):
                    b, u, v = self.battle(soul)
                    with patch.object(b, 'chance', return_value=False) as chance:
                        self.assertFalse(self.react(b, u, v))
                        chance.assert_called_once_with(.5)
                        b.purge(u)
                        self.assertFalse(self.react(b, u, v, 17226))
                        b.turn += gap
                        u.turn = v.turn = b.turn
                        guaranteed = soul == 1030 or gap == 1
                        self.assertEqual(self.react(b, u, v), guaranteed)
                        self.assertEqual(chance.call_count, 1 if guaranteed else 2)
                        if guaranteed:
                            self.assertEqual(self.react(b, u, v), soul == 740)

    def test_no_retry_on_success_or_unrelated_actions_and_no_carry_after_switch(self):
        for soul in (740, 1030):
            b, u, v = self.battle(soul)
            with patch.object(b, 'chance', side_effect=[True, False, False]) as chance:
                self.assertTrue(self.react(b, u, v))
                self.assertFalse(self.react(b, u, v, bonus=True))
                self.assertFalse(self.react(b, u, v, 17226))
                b.turn += 1
                u.turn = v.turn = b.turn
                c = Cast(v, u, v.skills[23977], True)
                trial_souls.original_opponent_use(b, u, v, c)
                trial_souls.original_opponent_use(b, u, v, c)
                self.assertFalse(c.invalid)
                self.assertEqual(chance.call_count, 2)
                b.switch(0, 1)
                b.switch(0, 0)
                b.turn += 1
                u.turn = v.turn = b.turn
                self.assertFalse(self.react(b, u, v))
                self.assertEqual(chance.call_count, 3)

    def test_wrong_tag_args_sid_owner_and_legacy_do_not_assume_a_guarantee(self):
        refs = references()['skills']
        for sid, args, tag in ((37198, [1], 'iconInherent'), (37198, [], 'iconHit'),
                               (31057, [], 'iconInherent')):
            try:
                trial_effects._plan.cache_clear()
                with patch.dict(refs, {str(sid): [[2125, args]]}), \
                        patch.object(trial_effects, 'trigger_tag', return_value=tag):
                    self.assertFalse(trial_effects.has(sid, 2125, rules_version=5))
                    b, u, v = self.battle(1030, sid)
                    with patch.object(b, 'chance', return_value=False):
                        self.assertFalse(self.react(b, u, v))
            finally:
                trial_effects._plan.cache_clear()
        b, u, v = self.battle(1030, 37198, version=4)
        self.assertFalse(self.react(b, u, v))
        b.rules_version = 5
        u.soul_eid = 1024
        self.assertFalse(self.react(b, u, v))


class TrialBladesV5(unittest.TestCase):
    @staticmethod
    def battle(version=5):
        owner = dict(uid=4515, moves=(36655, 36656, 28334, 28335, 36657), panel={'hp': 3000})
        b = Battle([owner, 4586], [dict(uid=2724, panel={'hp': 5000}), 4358],
                   experimental=True, rules_version=4, audit=True)
        b.rules_version = version
        u, v = b.front(0), b.front(1)
        return b, u, v

    def test_strike_form_critical_bonus_and_empowered_skill_damage_are_separate(self):
        for form in (0, 1, 2):
            for upgraded in (False, True):
                for mid in (36655, 36656, 36657):
                    b, u, v = self.battle()
                    u.memory['霍光形态'] = form
                    u.memory['北冥狂刃截止'] = b.turn if upgraded else b.turn-1
                    c = Cast(u, v, u.skills[mid], True, crit=True)
                    expected = (1 if upgraded else .5) if form == 0 else 0
                    before = b.snapshot(), b.rng.getstate(), list(b.log)
                    for _ in range(2):
                        self.assertEqual(trial_souls.original_damage_bonus(b, u, v, c), expected)
                        self.assertEqual(trial_effects.damage_bonus(b, c), int(upgraded and mid != 36657))
                        c.hit_muted = True
                        self.assertEqual(trial_souls.original_damage_bonus(b, u, v, c), expected)
                        self.assertFalse(trial_effects.damage_bonus(b, c))
                        c.hit_muted = False
                    self.assertEqual((b.snapshot(), b.rng.getstate(), b.log), before)
                    c.crit = False
                    self.assertFalse(trial_souls.original_damage_bonus(b, u, v, c))

    def test_final_ko_records_lost_attack_hp_and_three_following_turns(self):
        b, u, v = self.battle()
        c = Cast(u, v, u.skills[36656], True, raw=1000, damage=247, hit_muted=True)
        trial_souls.original_used(b, c)
        self.assertEqual(v.hp, 5000)
        v.hp = 0
        trial_souls.original_verdict(b, c, True)
        self.assertEqual((u.memory['北冥狂刃截止'], u.memory['北冥狂刃伤害']), (4, 247))
        b.switch(0, 1)
        b.switch(0, 0)
        v.hp, v.shield, v.cover = 5000, 500, 600
        for turn, hp in ((2, 4753), (3, 4506), (4, 4259), (5, 4259)):
            u.turn = v.turn = b.turn = turn
            attack = Cast(u, v, u.skills[36656], False, damage=177)
            trial_souls.original_used(b, attack)
            trial_souls.original_used(b, attack)
            self.assertEqual((v.hp, v.shield, v.cover), (hp, 500, 600))
        items = [e for e in b.ledger.report(b)['events'] if e['kind'] == '真实']
        self.assertEqual([e['raw'] for e in items], [247]*3)

    def test_blade_snapshot_uses_current_turn_attack_loss_including_zero_and_ignores_other_damage(self):
        for mid in (36655, 28334):
            for loss in (0, 870):
                with self.subTest(mid=mid, loss=loss):
                    b, u, v = self.battle()
                    c = Cast(u, v, u.skills[mid], False, raw=530, damage=247)
                    u.temp['造成攻击伤害'] = loss
                    u.temp['造成伤害'] = 3500
                    v.hp = 0
                    trial_souls.original_verdict(b, c, True)
                    self.assertEqual(u.memory['北冥狂刃伤害'], loss)
                    u.temp['造成攻击伤害'] += 10
                    self.assertEqual(u.memory['北冥狂刃伤害'], loss)

    def test_renewal_uses_prior_damage_then_replaces_even_with_zero_actual_damage(self):
        b, u, v = self.battle()
        u.memory.update({'北冥狂刃截止': 2, '北冥狂刃伤害': 100})
        v.hp = 70
        c = Cast(u, v, u.skills[36655], True)
        trial_souls.original_used(b, c)
        self.assertFalse(v.hp)
        trial_souls.original_verdict(b, c, True)
        self.assertEqual((u.memory['北冥狂刃截止'], u.memory['北冥狂刃伤害']), (4, 0))
        v.hp = 200
        trial_souls.original_used(b, Cast(u, v, u.skills[36656], True))
        self.assertEqual(v.hp, 200)

    def test_verdict_does_not_upgrade_a_non_ko_sacrifice_bonus_or_wrong_stay(self):
        for case in ('无击败', '仍有体力', '献祭', '额外', '退场', '无效', '未中', '错配', '旧版'):
            b, u, v = self.battle(4 if case == '旧版' else 5)
            c = Cast(u, v, u.skills[36655], False, damage=123, invalid=case == '无效',
                     missed=case == '未中', bonus=case == '额外')
            if case != '仍有体力':
                v.hp = 0
            if case == '献祭':
                v.temp['主动退场'] = 1
            if case == '退场':
                u.entries += 1
            if case == '错配':
                u.soul_eid = 0
            trial_souls.original_verdict(b, c, case != '无击败')
            self.assertNotIn('北冥狂刃截止', u.memory)

    def test_form_switches_are_exclusive_and_persist_on_reentry(self):
        for version in (4, 5):
            b, u, v = self.battle(version)
            for mid, expected in ((28334, 1), (28335, 2), (28335, 0), (28334, 1), (28334, 0), (28335, 2)):
                c = Cast(u, v, u.skills[mid], True, hit_muted=True)
                old = u.memory['霍光形态']
                trial_effects.hit(b, c)
                self.assertEqual(u.memory['霍光形态'], old)
                c.hit_muted = False
                trial_effects.hit(b, c)
                self.assertEqual(u.memory['霍光形态'], expected if version == 5 else 0)
            b.switch(0, 1)
            b.switch(0, 0)
            self.assertEqual(u.memory['霍光形态'], 2 if version == 5 else 0)

    def test_threat_form_applies_only_to_a_chosen_switch_and_only_once(self):
        for form in (0, 1, 2):
            for reason in ('主动', '补位', '驱逐', '旧出场'):
                for upgraded in (False, True):
                    b, u, v = self.battle()
                    u.memory['霍光形态'] = form
                    u.memory['北冥狂刃截止'] = 4*upgraded
                    # Isolate the direct callback from a fully wired registry.
                    b.rules_version = 4
                    b.switch(1, 1, entering=reason == '驱逐', replacement=reason == '补位')
                    b.rules_version = 5
                    new = b.enemy(u)
                    if reason == '旧出场':
                        new.stay = 2
                    with patch.object(b, 'inflict', wraps=b.inflict) as apply:
                        for _ in range(2):
                            trial_souls.original_enemy_entry(b, u, new)
                    active = form == 2 and reason == '主动'
                    self.assertEqual(apply.call_count, int(active))
                    if active:
                        self.assertEqual(new.status['害怕' if upgraded else '束缚'], new.turn+2)
                    self.assertFalse(v.status)

    def test_2012_and_2013_only_seal_the_exact_round_following_a_valid_ko(self):
        for uid, mid, kind in ((4515, 36655, '攻击'), (4515, 36656, '属性'), (4995, 38550, '攻击')):
            for case in ('击败', '未击败', '未中', '命中失效', '额外', '献祭', '旧版'):
                if uid == 4515:
                    b, u, v = self.battle()
                else:
                    b = Battle([uid], [2724, 4586], experimental=True, rules_version=4)
                    u, v = b.front(0), b.front(1)
                b.rules_version = 4 if case == '旧版' else 5
                b.turn = 8
                c = Cast(u, v, u.skills[mid], False, missed=case == '未中', hit_muted=case == '命中失效',
                         bonus=case == '额外')
                v.hp = 0
                v.temp['主动退场'] = int(case == '献祭')
                trial_effects.verdict(b, c, case != '未击败')
                self.assertEqual(b.party[1].get(kind+'失效回合'), 9 if case == '击败' else None)
                self.assertNotIn('下一'+kind+'无效', b.party[1])

    def test_2016_valid_source_uses_control_pool_and_is_removable(self):
        from pvp.state import CONTROL
        for later in (False, True):
            b, u, v = self.battle()
            v.acted = later
            grant = Cast(u, v, u.skills[36657], True)
            trial_effects.hit(b, grant)
            effect = u.effects['北冥附控']
            self.assertEqual((effect.start, effect.stop, effect.value), (1+later, 6+later, 36657))
            u.turn = effect.start
            for i, mid in enumerate((36656, 28335)):
                c = Cast(u, v, u.skills[mid], True)
                with patch.object(b.rng, 'choice', return_value=CONTROL[i]) as choose:
                    trial_effects.on_use(b, c)
                    choose.assert_called_once_with(CONTROL)
                self.assertIn(CONTROL[i], v.status)
            b.purge(u)
            self.assertNotIn('北冥附控', u.effects)
            with patch.object(b.rng, 'choice') as choose:
                trial_effects.on_use(b, Cast(u, v, u.skills[36656], True))
                u.give('北冥附控', 5, 36655)
                trial_effects.on_use(b, Cast(u, v, u.skills[36656], True))
                choose.assert_not_called()

    def test_only_exact_hit_rows_for_verified_users_enter_the_plan(self):
        tuples = ((36655, 2011, [100]), (36656, 2011, [100]), (36655, 2012, []), (38550, 2012, []),
                  (36656, 2013, []), (28334, 2014, []), (28335, 2015, []), (36657, 2016, [5, 100, 1]))
        self.addCleanup(trial_effects._plan.cache_clear)
        for sid, eid, args in tuples:
            index = references()['skills'][str(sid)].index([eid, args])
            self.assertEqual(trigger_tag(eid), 'iconHit')
            for version in (5, 4, 3, 2, 1, 5):
                self.assertEqual(covered(sid, rules_version=version)[index], version == 5)
            wrong = [1] if not args else [*args[:-1], args[-1]+1]
            with patch.dict(references()['skills'], {str(sid): [[eid, wrong]], '36654': [[eid, args]]}):
                trial_effects._plan.cache_clear()
                for source in (sid, 36654):
                    self.assertFalse(covered(source, rules_version=5)[0])
            with patch.object(trial_effects, 'trigger_tag', return_value='iconInherent'):
                trial_effects._plan.cache_clear()
                self.assertFalse(covered(sid, rules_version=5)[index])
            trial_effects._plan.cache_clear()


class TrialMishuliSoulV5(unittest.TestCase):
    @staticmethod
    def battle(version=5):
        b = Battle([dict(uid=4808, panel={'hp': 3000}), 4586],
                   [dict(uid=4515, panel={'hp': 3000}), 4605],
                   seed=3, experimental=True, rules_version=4, audit=True)
        b.rules_version = version
        return b, b.front(0), b.front(1)

    def test_turn_start_uses_original_skill_categories_then_freezes_gain_until_expiry(self):
        for hp, version in ((1499, 5), (1500, 5), (1501, 5), (1501, 4)):
            b, u, v = self.battle(version)
            u.hp, v.hp = hp, 1500
            b.pp(u, -4)
            before = u.pp.copy()
            n = sum(m.attack for m in v.skills.values())
            amount = 1+len(v.skills)-n if hp < 1500 and version == 5 else 0
            trial_souls.original_start(b, u, v)
            b.switch(1, 1)
            v = b.enemy(u)
            v.hp = 1 if hp < 1500 else v.maxhp
            high = hp > 1500 and version == 5
            self.assertEqual(trial_souls.priority_bonus(b, u, 29128), int(amount > 0))
            self.assertEqual(trial_souls.priority_bonus(b, u, 38053), (3+high) if version == 5 else 0)
            c = Cast(u, v, u.skills[38053], True)
            for _ in range(2):
                self.assertAlmostEqual(trial_souls.original_damage_bonus(b, u, v, c),
                                       (1+n)*.2 if high else 0)
            trial_souls.original_after_turn(b, u, v)
            self.assertEqual(u.hp, hp+240*int(version == 5))
            for mid in u.pp:
                self.assertEqual(u.pp[mid], min(u.skills[mid].pp, before[mid]+amount))
            u.turn += 1
            self.assertFalse(trial_souls.original_damage_bonus(b, u, v, c))

    def test_first_three_turns_purge_before_hit_and_restore_fixed_amount_after_turn(self):
        for stay in (1, 2, 3, 4, 6):
            for case in ('回合', '无回合', '锁回合', '免疫', '属性', '额外'):
                b, u, v = self.battle()
                u.hp = 1200
                u.stay = stay
                if case != '无回合':
                    v.give('先制', 1)
                if case == '锁回合':
                    v.give('锁回合', 1)
                if case == '免疫':
                    v.give('固有免控', 1, removable=False)
                mid = 29127 if case == '属性' else 38054
                c = Cast(u, v, u.skills[mid], True, bonus=case == '额外')
                trial_souls.original_use(b, u, v, c)
                success = stay <= 3 and case in ('回合', '免疫')
                self.assertEqual('先制' in v.effects, case != '无回合' and not success)
                self.assertEqual('流血' in v.status, success and case != '免疫')
                trial_souls.original_after_turn(b, u, v)
                self.assertEqual(u.hp, 1200+240*(stay <= 3))

    def test_a_single_drain_follows_the_whole_attack_regardless_of_hit(self):
        for case in ('正常', '未中', '免攻', '命中失效', '额外', '属性', '旧版'):
            b, u, v = self.battle(4 if case == '旧版' else 5)
            u.hp, u.stay = 100, 3
            c = Cast(u, v, u.skills[29128 if case == '属性' else 38054], True,
                     damage=17 if case in ('正常', '命中失效') else 0, missed=case == '未中',
                     invalid=case == '免攻', hit_muted=case == '命中失效', bonus=case == '额外')
            trial_souls.after_attack(b, c)
            for _ in range(2):
                trial_souls.original_used(b, c)
            expected = 900*int(case not in ('额外', '属性', '旧版'))
            self.assertEqual((u.hp, v.hp), (100+expected, 3000-expected))

    def test_non_ko_and_ko_issue_different_targets_without_overwriting_existing_charm(self):
        for case in ('流血', '未流血', '已入魅', '击败', '命中受限', '未中', '献祭', '错配', '旧版'):
            b, u, v = self.battle(4 if case == '旧版' else 5)
            c = Cast(u, v, u.skills[38055], True, hit_muted=case == '命中受限', missed=case == '未中')
            if case != '未流血':
                v.status['流血'] = v.turn+2
            if case == '已入魅':
                v.memory['入魅'] = 1
            ko = case in ('击败', '命中受限', '献祭')
            if ko:
                v.hp = 0
            if case == '献祭':
                v.temp['主动退场'] = 1
            if case == '错配':
                u.soul_eid = 0
            trial_effects.verdict(b, c, ko)
            trial_souls.original_verdict(b, c, ko)
            self.assertEqual(v.memory['入魅'], int(case in ('流血', '已入魅')))
            self.assertEqual(b.party[1].get('后继入魅', 0), int(case == '击败'))
            self.assertFalse(u.value('必中'))
            u.turn += 1
            self.assertEqual(bool(u.value('必中')), case == '未流血')
            u.turn += 1
            self.assertFalse(u.value('必中'))

    def test_2326_is_valid_only_on_38055_with_zero_arguments(self):
        self.addCleanup(trial_effects._plan.cache_clear)
        i = references()['skills']['38055'].index([2326, []])
        self.assertTrue(covered(38055, rules_version=5)[i])
        for version in (1, 2, 3, 4):
            self.assertFalse(covered(38055, rules_version=version)[i])
        with patch.dict(references()['skills'], {'38055': [[2326, [1]]], '38054': [[2326, []]]}):
            trial_effects._plan.cache_clear()
            for mid in (38054, 38055):
                self.assertFalse(covered(mid, rules_version=5)[0])
