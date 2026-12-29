"""Partial, opt-in interpretation of ordinary SeerAPI clauses for trial pets.

The snapshot is data, not an implementation of the server. Each row needs an
explicit handler, timing and validated arguments. Keep the original row order
and duplicate IDs. Unsupported clauses have no gameplay or RNG side effects.
"""
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import lru_cache

from .oracle import draw as draw_statuses
from .soul_fire import matches_status
from . import primitives as fx, skill_terms as shared, trial_owner_terms as owners, trial_souls
from . import ember, entry_fields, poluo, resonator, soul_arrivals, trial_bindings
from .trial_hooks import dispatch as events
from .trial_signatures import SIGNATURES as _ADDED_11
from . import (trial_extra_a, trial_extra_b, trial_extra_c, trial_extra_d,
               trial_extra_e, trial_extra_f, trial_extra_g, trial_extra_h,
               trial_extra_i, trial_extra_j, trial_extra_k, trial_extra_l, trial_extra_timing)
from . import (
    trial_actions, trial_formulas, trial_kings, trial_rituals, trial_history, trial_hunts,
    trial_responses, trial_returns, trial_swords, trial_domains, trial_glyphs, trial_inscriptions,
    trial_corona, trial_reactions, trial_spans, trial_classic, trial_oaths, trial_forms,
    trial_intervals,
)
from .catalog import DEFAULT, STAGES, effectiveness, parts, skill
from .peak_terms import stage_change
from .state import CONTROL, CURRENT_RULES
from .terms import combat, references, status_name, trial_table, trigger_tag


# Supported ordinary effects at v2026.12.27-1620. Reuse the same handlers,
# but never grant newly implemented clauses to a saved rules-v1 battle.
_V1_EFFECTS = frozenset({
    1, 2, 3, 4, 5, 10, 11, 12, 14, 15, 16, 29, 30, 31, 33, 37, 39, 40, 42, 43, 46, 47, 48,
    52, 54, 57, 58, 77, 85, 87, 88, 93, 99, 101, 125, 143, 180, 191, 408, 417, 426, 438, 440,
    444, 447, 450, 475, 478, 486, 499, 511, 514, 521, 532, 567, 570, 572, 583, 585, 597, 599,
    619, 620, 636, 645, 677, 679, 681, 683, 693, 699, 700, 707, 733, 749, 756, 760, 776, 781,
    792, 794, 795, 797, 805, 821, 835, 843, 847, 849, 852, 867, 868, 877, 881, 885, 889, 893,
    911, 913, 928, 936, 937, 942, 946, 959, 962, 971, 993, 1001, 1005, 1014, 1048, 1052, 1054,
    1055, 1056, 1065, 1082, 1115, 1121, 1129, 1164, 1167, 1179, 1187, 1208, 1221, 1232, 1233,
    1239, 1241, 1257, 1258, 1283, 1284, 1297, 1326, 1355, 1399, 1440, 1441, 1475, 1482, 1568,
    1605, 1647, 1683, 1684, 1926, 1930, 1955, 1974, 2218,
})

_INHERENT = {881, 699, 760}  # priority, pierce and effectiveness live in Battle
# These clauses require the separate trial dispatch points introduced after
# rules 2. Keep even the removable marker out of earlier battles.
_PRIORITY = {779: (), 1002: (1,), 2302: ()}
_VERDICT = {
    820: ((1, 2), (2, 1), (2, 2)), 984: ((2,), (3,)), 1128: ((1,),),
    1156: ((),), 1218: ((2, 1), (2, 2)), 1821: ((2,), (5,)), 1960: ((2,), (3,)),
    2105: ((),),  # 38009 [1] and 38541 / 1156 [3] remain unresolved.
}
PHASE_EFFECTS = {'击败判定': tuple(_VERDICT), '回合结束': (433,), '先制计算': tuple(_PRIORITY)}
_V3_EFFECTS = frozenset(eid for group in PHASE_EFFECTS.values() for eid in group)

# Keep the published rules-3 plans and coverage stable. Only the observed
# signatures qualify, in particular 38275 / 1963 [1] remains unreviewed.
_PRIORITY_4 = {747: (1,), 836: (1,), 954: (), 1484: (), 2020: (), 2247: (), 2349: ()}
# Only verified trial attacks. 29371 is a status move and 36391 has an
# unexplained [3, 37] on 1767, but its separate no-argument 1874 is valid.
_ATTACK_4 = {
    697: {19103, 31270, 31350, 31504, 37512, 38101, 38247, 38540},
    1767: {37872, 38422, 38451},
    1874: {36391, 37302, 37809, 37813, 38418, 38451},
}
_IGNORE_DEFENSE_4 = {
    25899: (2, 25), 28584: (2, 25), 28738: (2, 25), 29048: (2, 24), 38173: (2, 25),
}
_PURGE_4 = {
    26430: (3, 100, 7), 26921: (3, 100, 6), 28668: (3, 100, 6),
    28700: (4, 100, 27), 28725: (3, 100, 0),
}
_VERDICT_4 = {833: ((3,),), 1040: ((80, 7, 1),), 1962: ((),), 1963: ((),),
              2075: ((1,), (2,)), 2351: ((1, 2),)}
_INVALID_4 = {1803: (), 2269: ()}
# 28886 begins as a status move. Only a battle-local form change can make
# it reach attack preparation. Earlier replays did not dispatch [100].
_POWER_4 = {1953: ((50,), (60,)), 2237: ((65,),), 2328: ((60,),)}
_CAST_4 = {
    200: ((70, 19), (100, 2)), 547: ((35, 4), (27, 2)), 553: ((100, 8),),
    857: ((50, 1, 100, 1),), 894: ((200,),), 935: ((28,),), 989: ((300, 300),),
    1211: ((300,),), 1447: ((3, 100, 28), (2, 100, 8)), 1773: ((70,), (50,)),
    1852: ((1,),), 1878: ((3,), (4,)), 1880: ((1, 100, 2, 1),),
    2117: ((5, 15),), 2627: ((5, 50),),
}
_CHAINS_4 = {
    907: ((2,),), 973: ((100, 22), (100, 30)), 976: ((1,),), 1087: ((1,),),
    1111: ((100, 39, 2, 100), (100, 6, 3, 100)),
    1138: ((100, 7, 100, 10), (50, 22, 100, 2), (50, 6, 100, 7)),
    1199: ((2,),), 1279: ((1,),), 1338: ((1,),),
    1398: ((100, 10, 50, 0), (100, 0, 100, 7)), 1477: ((3,),),
    1747: ((1,),), 1756: ((100, 8, 1),), 1922: ((1,), (2,)),
    2557: ((22, 15, 0),), 2558: ((2, 5, 10),),
}
_RECURRING_4 = {
    470: ((3, 100, 6), (5, 50, 8), (3, 50, 22)),
    1255: ((3, 100, 20, 3), (4, 70, 22, 3)), 2076: ((4, 3, 2, 170),),
    2320: ((4, 0, -1, 0, 0, -1, 0, 1), (3, 0, 0, 0, 0, -2, 0, 1)),
}
_MARKERS_4 = {470: '攻击命中附异常', 1255: '随招异常或附伤',
              2076: '随招吸取或场下回复', 2320: '随招弱化或封攻'}

# Rules 5. Bind one-shot engine grants to the observed source as well as
# its parameters. The 35% and [10, 40] versions belong to standard kits.
_GRANTS_5 = {
    886: {28530: (30,), 27497: (45,), 29188: (50,), 27755: (45,), 24717: (45,)},
    # 37742 [20, 100] is deliberately skipped. No rule for zero max HP.
    883: {34898: (10, 30), 35441: (20, 40), 19230: (13, 52)},
    816: {29463: (1,), 37134: (1,), 27496: (1,), 25848: (1,), 26919: (1,), 29135: (2,)},
    972: {29149: (1,), 31405: (1,)},
    2255: {28937: (15,)},
}
_HIT_PENALTIES_5 = {
    1776: {35842: (2,), 38161: (2,), 38541: (2,)},
    2145: {29253: (2,), 37556: (2,), 38492: (2,), 38539: (1,)},
    2228: {29539: (3, 60), 38420: (2, 80)},
    2348: {29149: ()},
}
_OWNER_HITS_5 = {
    **owners.SIGIL_HITS,
    **owners.PAGE_HITS,
    **owners.SONG_HITS,
    **owners.BLADE_HITS,
    **owners.WATER_HITS,
    2316: {38053: (3,)},
    2327: {38055: (3, 16)},
    2355: {29211: (4, 10, 3), 38228: (3, 23, 2)},
    2059: {28441: (2, 200), 28659: (2, 200), 29269: (2, 99)},
    2391: {38225: (1, 5), 38226: (0, 4), 38227: (0, 3), 38228: (0, 2)},
    2392: {29242: ()},
}
# Parameter tables 30 and 31. Bit zero is unused.
_CURTAINS = ('', '白幕', '红幕', '蓝幕', '黄幕', '黑幕')
_PRIMARY = (1 << 2) | (1 << 3) | (1 << 4)
_OPPONENT_USE_5 = {
    1165: {25584: (3, 2), 28534: (3, 2), 38225: (2, 1)},
    716: {27639: (3, 1), 27681: (3, 1), 29043: (3, 1)},
    663: {26950: (3, 100, 2), 28935: (3, 100, 23), 37906: (1, 100, 0)},
    2060: {29043: (3, 100, 0, 3), 37135: (3, 100, 8, 3)},
    1717: {27681: (3, 2, 300), 27933: (3, 2, 300)},
}
_USE_KEYS = {1165: '对手攻击封属性命中', 716: '对手攻击清PP', 663: '对手攻击附异常',
             2060: '对手用属性附异常或回血', 1717: '对手用属性降低攻击伤害'}
_DAMAGE_5 = {
    **owners.PAGE_DAMAGE,
    2011: {36655: (100,), 36656: (100,)},
    2178: {37382: (75,), 37391: (75,)},
    2179: {37381: (75,)},
    2180: {37380: (75,)},
    1808: {36998: (100,), 38452: (100,)},
    2073: {38228: (50,), 38390: (50,)},
    1686: {37083: (100, 50), 38054: (60, 40)},
}
_RECEIVE_5 = {
    164: {22586: (3, 30, 8), 23686: (2, 60, 7), 24299: (3, 100, 6), 25035: (3, 100, 15),
          25255: (3, 100, 8), 27680: (4, 100, 2), 28658: (4, 100, 2)},
    1188: {26031: (3, 7, 3), 26194: (3, 7, 3), 26922: (3, 23, 3),
           27047: (3, 0, 3), 27066: (3, 0, 3)},
    1322: {26810: (3, 100, 19, 1), 27900: (3, 100, 2, 1)},
}
_RECEIVE_KEYS = {164: '受击附异常', 1188: '受击异常或吸取', 1322: '受击异常或弱化'}
_BEFORE_5 = {
    1481: {37388: (50,)},
    1949: {36696: (2,)},
    1959: {36696: (100, 8), 38524: (100, 15)},
    2498: {38420: (2, 5, 1, 1), 38494: (28, 31, 1, 1)},
}
_PURGE_5 = {28439: (5, 2, 50), 28976: (3, 2, 50), 29502: (3, 1, 100)}
_RETIRE_5 = {574: {28297: (), 28384: ()}, 753: {23975: (5,), 25861: (5,)}, 754: {23976: (2,)}}
_CONVERT_5 = {24639: (1,), 35913: (1,), 37392: (1,)}
_AFTER_TURN_5 = {
    1655: {28834: (3, 0, 2), 29197: (3, 1, 1), 29345: (4, 1, 1), 36657: (5, 1, 1)},
    1909: {28334: (100, 50), 28335: (100, 50), 28586: (100, 50)},
    2068: {28441: (100, 6), 29211: (100, 8), 38228: (100, 16)},
}
_AFTER_KEYS = {1655: '回合后恢复PP', 1909: '回合后重设体力', 2068: '回合后消回合'}
_PRIORITY_5 = {1117: (), 2192: (), 2242: ()}
_ATTACK_5 = {
    195: {13178, 33950, 37883},
    494: {35288, 36130, 36696, 37917, 38676},
    1508: {34590, 35796, 37881},
    1750: {35664, 38677},
    2125: {37198},
    2382: {38171},
    2554: {38492, 38493, 38494},
}
_HEAL_REDUCTION_5 = {33206: (3, 50), 36386: (1, 100), 37094: (3, 100), 37557: (3, 30)}
_ENTRY_5 = {
    2012: {36655: (), 38550: ()},
    2013: {36656: ()},
    2326: {38055: ()},
    67: {10778: (3,), 30791: (2,), 34598: (3,), 36389: (3,)},
    840: {30955: (3,), 33208: (3,), 34900: (3,), 37295: (2,)},
}
_VERDICT_5 = {66: ((3,), (5,)), 582: ((2,),), 709: ((),), 920: ((65,), (100,)),
              964: ((),), 1709: ((3,),)}
_POWER_5 = {
    842: ((75,), (100,), (150,)), 986: ((30,), (50,)), 1021: ((50,), (100,)),
    1439: ((50,), (100,)), 1395: ((),),
    882: ((10,), (30,)), 921: ((20, 2, 2), (25, 2, 2)), 1103: ((75,), (100,)),
    2100: ((),), 2377: ((10,), (30,)),
}
_CAST_5 = {
    456: ((260,), (280,)),
    22: ((35, 2), (30, 2), (100, 2)), 405: ((75,), (150,), (300,)),
    626: ((3, 1), (4, 1)), 723: ((1, 2), (1, 3)), 963: ((3,),),
    1066: ((300, 300, 150),), 1209: ((35,), (50,)), 1305: ((100, 100), (120, 80)),
    1327: ((100, 3), (200, 3), (300, 3)), 1450: ((250, 2), (300, 2), (320, 3)),
    1414: ((14,), (30,)), 1451: ((300, 2), (400, 2)),
    1490: ((50, 6, 1), (100, 6, 2), (100, 30, 2)), 1530: ((100,), (200,)),
    1669: ((1, 10), (1, 20), (1, 35)), 1688: ((3, 100, 2), (3, 100, 11)),
    1799: ((100, 6, 1), (100, 10, 1)), 2096: ((100, 22, 2, 2),),
    2098: ((2, 2, 0, 3),), 2245: ((65, 65), (80, 80), (100, 100)), 2274: ((40,),),
}
_CHAINS_5 = {
    60: ((3, 150), (5, 30), (5, 20), (3, 50), (3, 100), (3, 240)),
    453: ((2,), (7,), (8,)), 481: ((2, 1), (1, 1), (2, 2)), 485: ((),),
    901: ((2, 0, 0, 0, 0, 0), (0, 1, 2, 1, 2, 1), (0, 2, 0, 2, 0, 0)),
    803: ((100, 23, 2, 3, 200), (100, 31, 3, 2, 300)),
    906: ((15, 10, 45), (20, 10, 40)), 945: ((),), 955: ((300,),), 995: ((3,),),
    1010: ((1, 150), (2, 100)), 1012: ((300,),), 1034: ((1,),), 1044: ((2,),),
    1114: ((2,),), 1207: ((1, 3),), 1219: ((),), 1347: ((2,), (8,)), 1771: ((2,), (3,)),
    2034: ((100, 2, 2, 50), (100, 28, 2, 50)),
}
_RECURRING_5 = {1067: ((4, 3, 2, 3), (4, 2, 2, 3)), 1154: ((3, 200, 0), (4, 20, 1)),
                2093: ((4, 3, 2, 2, 100),)}
_MARKERS = {**_MARKERS_4, 1067: '随招回复或吸取', 1154: '随招低血双倍附伤', 2093: '随招吸取或减疗'}
_TURN_END_5 = {448: tuple((n,) + (-1,)*6 for n in (1, 2, 4)), 762: ((2, 50), (3, 50), (3, 65))}
_END_MARKERS = {433: '逐回合强化', 165: '逐回合双防', 448: '逐回合弱化对手', 762: '逐回合回复已损体力'}
_INVALID = {1794: (2, 1, 50), 2086: (), 2280: (), 2593: ()}
_SHARED = {3, 10, 11, 14, 15, 29, 33, 42, 43, 46, 48, 54, 58, 191, 417, 570, 749}
_PREPARE = {2: 0, 30: 0, 31: 2, 37: 2, 40: 0, 88: 2, 447: 1, 511: 3, 567: 0,
            645: 2, 769: 1, 795: 2, 925: 1, 1048: 1, 1129: 2, 1568: 0, 1930: 3}
_ON_HIT = {1: 0, 52: 1, 101: 1, 475: 2, 499: 1, 700: 1, 792: 0, 821: 1, 877: 1,
           1082: 2, 1083: 0, 1106: 3, 1120: 2, 1214: 1, 1249: 1, 1258: 2, 1283: 1,
           1284: 1, 1355: 1, 1613: 2, 2619: 1}
_STATUS = {12: '烧伤', 16: '睡眠', 99: '混乱'}
_TIMED = {47: ('免弱化', fx.ON_ACTION, False), 478: ('封属', fx.ON_ACTION, True),
          486: ('无视强化', fx.NEXT, False), 679: ('禁疗', fx.ON_ACTION, True),
          922: ('反馈', fx.NOW, False), 1478: ('禁换', fx.NEXT, True),
          1683: ('锁强化', fx.ON_ACTION, False), 1684: ('锁弱化', fx.ON_ACTION, True)}
_CHARGES = {1314: '攻击转化', 1440: '免异常', 1926: '穿免攻'}
_PAIRED = {77: ('用招回复', fx.NOW, False), 125: ('承伤上限', fx.ON_ACTION, False),
           408: ('抵减', fx.ON_ACTION, False), 440: ('耗竭', fx.ON_ACTION, True),
           619: ('降先制', fx.NEXT, True), 741: ('免大伤', fx.ON_ACTION, False),
           843: ('先制', fx.NEXT, False)}
_BOOSTS = {885, 893, 911, 946, 962, 993, 1001, 1014, 1326}
_PULSES = {57: ('随招恢复', 2), 532: ('随招恢复附伤', 2), 597: ('随招吸取', 2),
           677: ('随招吸强', 1), 707: ('低血恢复', 3), 717: ('吸取低血加疗', 3),
           924: ('攻击吸取', 2), 1065: ('低血恢复附伤', 3), 1531: ('随招固伤或真伤', 3),
           1647: ('随招吸取或真伤', 4), 1674: ('随招吸取未伤追加', 3),
           1695: ('随招满血改附伤', 3), 1892: ('随招定额吸取', 4)}


@fx.primitive('反转自身弱化')
def _reverse(b, u, v, transfer=False):
    changes = b.reverse_down(u)
    if transfer:
        for key, amount in changes.items():
            b.change(v, -amount, (key,))
    return changes


@fx.primitive('反转对手强化')
def _reverse_foe(b, u, v):
    return b.reverse_up(v)


@fx.primitive('双倍吸取对手强化')
def _double_steal(b, u, v):
    return b.steal(u, v, times=2)


@fx.primitive('固定吸取')
def _fixed_drain(b, u, v, amount):
    return b.drain(u, v, amount, '固定')


@fx.primitive('恢复场下精灵体力')
def _bench_heal(b, u, v, amount):
    return sum(b.heal(p, amount) for p in b.teams[u.side] if p is not u)


@fx.primitive('技能 PP 变化')
def _pp(b, u, v, loss, gain, stop):
    paid = b.pp(v, -loss)
    restored = b.pp(u, gain) if gain else 0
    sid = v.temp['选择编号']
    if stop and sid and not v.pp.get(sid, 0) and not v.acted:
        v.give('停动', 1, removable=False)
    return paid or restored


@fx.primitive('概率判定')
def _chance(b, u, v, percent):
    return b.chance(percent/100)


@fx.primitive('对手异常判定')
def _has_status(b, u, v, status):
    return matches_status(b, v, status)


@fx.primitive('自身未免疫')
def _not_immune(b, u, v, kind):
    return not b.immune(u, kind)


@fx.primitive('按对手体力上限附伤')
def _foe_damage(b, u, v, percent):
    return b.damage(u, v, v.maxhp*percent//100, '百分比')


@fx.primitive('附加自身状态或强化')
def _stars(b, u, v, duration, status, boost):
    if status in u.status:
        return b.change(u, boost)
    return b.inflict(u, u, status, duration)


@fx.primitive('条件强化')
def _boost(b, u, v, eid, step, condition):
    if eid == 885:
        double = u.hp > v.hp
    elif eid == 946:
        double = u.hp < v.hp
    elif eid == 893:
        double = u.hp == u.maxhp
    elif eid == 911:
        double = u.up
    elif eid == 962:
        double = not u.up
    elif eid == 993:
        double = matches_status(b, v, status_name(condition))
    elif eid == 1001:
        double = bool(v.status)
    elif eid == 1326:
        double = bool(owners.effective_shield(b, u))
    elif eid == 1338:
        double = v.down
    else:  # 1014
        double = u.hp*condition > u.maxhp
    return b.change(u, step*(2 if double else 1))


@fx.primitive('区间取值')
def _random_amount(b, u, v, recovery, minimum, maximum):
    n = b.rng.randint(minimum, maximum)
    result = b.heal(u, n) if recovery else b.damage(u, v, n, '固定')
    return fx.Outcome(bool(result), dict(rolled=n)) if b.ledger is not None else result


@fx.primitive('按比例结算')
def _hp(b, u, v, eid, base, threshold):
    if eid == 514:
        return b.damage(u, v, (v.maxhp-v.hp)*base//100, '百分比')
    if eid == 1257:
        return not v.status and b.drain(u, v, v.maxhp//base)
    low = u.hp*threshold < u.maxhp
    if eid == 1241:
        return b.drain(u, v, base*(2 if low else 1), '固定')
    n = u.maxhp*base*(2 if low else 1)//100 if eid == 852 else u.maxhp//base
    if b.rules_version >= 12 and eid in (1005, 1239):
        return b.heal_with_damage(u, v, n, attach=eid == 1005 or low)
    damage = b.damage(u, v, n, '百分比') if eid != 1239 or low else 0
    return b.heal(u, n) or damage


def _percent(u, sid, base, step, limit):
    return min(limit, base+step*max(0, u.uses[sid]-1))


@fx.primitive('累计百分比附伤')
def _rising_damage(b, u, v, sid, eid, base, step, limit):
    basis = u.stat('spa')+u.stat('spe') if eid == 1163 else v.maxhp if eid == 906 else u.maxhp
    return b.damage(u, v, basis*_percent(u, sid, base, step, limit)//100, '百分比')


@fx.primitive('累计吸取')
def _drain(b, u, v, sid, base, step, limit):
    return b.drain(u, v, v.maxhp*_percent(u, sid, base, step, limit)//100)


def _shared_effect(sid, eid, a):
    # shared._single looks up a unique EID for the whole move. Trial rows may
    # repeat, so validate this occurrence before using the same hit primitive.
    if sid == 21741 and eid == 58:
        if len(a) != 2 or a[0] != a[1]:
            return None
    elif len(a) != shared._ARITY[eid]:
        return None
    if eid in shared._STATUS:
        valid = 0 <= a[0] <= 100
    elif eid == 42:
        valid = a[0] > 0 and a[1] == 1
    elif eid == 417:
        valid = 0 <= a[0] < 6 and 0 <= a[1] <= 100
    elif eid == 749:
        valid = 0 <= a[0] <= 100 and 1 <= a[1] <= 6
    else:
        valid = all(n > 0 for n in a)
    return shared._hit(eid, a) if valid else None


def _applied(b, u, v, status, chance, later=False):
    # Glossary 319: conversion is a failed trigger. inflict also returns True
    # when soulmark 1844 grants 星赐 instead. Do not roll or apply it twice.
    before = v.status.get('星赐')
    return b.inflict(u, v, status, chance=chance, later=later) and v.status.get('星赐') == before


_try_status = fx.primitive('对手异常')(_applied)


def _chain_v5(sid, eid, a):
    if eid == 60:
        return fx.give('圣甲气魄', *a)
    if eid == 453:
        return fx.clear().then(fx.inflict(status_name(a[0])))
    if eid == 481:
        return fx.give('攻击先制', *a, start=fx.NEXT)
    if eid == 485:
        return fx.clear().then(fx.heal())
    if eid == 803:
        return _try_status(status_name(a[1]), a[0]/100).otherwise(
            fx.heal(a[2]), fx.give('承伤上限', *a[3:], start=fx.ON_ACTION))
    if eid == 901:
        groups = (fx.change(n, tuple(k for k, amount in zip(STAGES, a) if amount == n))
                  for n in sorted(set(a) - {0}))
        return fx.purge().then(*groups)
    if eid == 906:
        return _rising_damage(sid, eid, *a)
    if eid == 945:
        return fx.purge().then(fx.heal())
    if eid == 955:
        return _reverse().then(_fixed_drain(a[0]))
    if eid == 995:
        return fx.clear().then(fx.drain(a[0]))
    if eid == 1010:
        return fx.clear().then(fx.give('增伤', a[0], a[1]/100, start=fx.NEXT))
    if eid == 1012:
        return fx.steal().then(fx.shield(a[0]))
    if eid == 1034:
        return fx.purge().then(fx.give('免攻击', a[0], start=fx.NEXT))
    if eid == 1044:
        return fx.steal().then(fx.give('额外增伤', a[0], start=fx.NEXT))
    if eid == 1114:
        return fx.purge().then(fx.drain_pp(a[0]))
    if eid == 1207:
        return _double_steal().then(fx.give('降先制', *a, start=fx.NEXT, foe=True))
    if eid == 1219:
        return fx.purge().then(fx.give('转化', 1, start=fx.NEXT))
    if eid == 1347:
        return _reverse_foe().then(fx.inflict(status_name(a[0]))).otherwise(fx.clear())
    if eid == 1771:
        return _reverse_foe().then(fx.give('锁弱化', a[0], start=fx.ON_ACTION, foe=True))
    if eid == 2034:
        fallback = fx.give('减伤', a[2], a[3]/100, start=fx.ON_ACTION)
        attempt = _try_status(status_name(a[1]), a[0]/100)
        return fx.purge().then(attempt.otherwise(fallback)).otherwise(fallback)
    raise ValueError(f'未实现的试验技能组合 {eid}')


def _chain(eid, a):
    """Validated rules-4 chains. Keep nested failure distinct from a failed prerequisite."""
    if eid == 907:
        return _reverse().then(fx.drain_pp(a[0]))
    if eid == 973:
        return fx.purge().then(fx.inflict(status_name(a[1]), a[0]/100))
    if eid == 976:
        return fx.purge().then(fx.charges('封属', a[0], foe=True))
    if eid == 1087:
        return _reverse().then(fx.give('技能无效', a[0], start=fx.NEXT, foe=True))
    if eid == 1111:
        return _try_status(status_name(a[1]), a[0]/100).otherwise(
            fx.give('额外增伤', a[2], a[3]/100, start=fx.NEXT))
    if eid in (1138, 1398):
        prerequisite = fx.purge() if eid == 1138 else fx.clear()
        return prerequisite.then(_try_status(status_name(a[1]), a[0]/100).otherwise(
            fx.inflict(status_name(a[3]), a[2]/100)))
    if eid == 1199:
        return fx.steal().then(fx.give('禁疗', a[0], start=fx.ON_ACTION, foe=True))
    if eid == 1279:
        return _reverse().then(fx.charges('技能无效', a[0], foe=True))
    if eid == 1338:
        return _boost(eid, a[0], None)
    if eid == 1477:
        return fx.clear_both().then(fx.drain(a[0]))
    if eid == 1747:
        return fx.purge().then(fx.charges('免异常', a[0]))
    if eid == 1756:
        fallback = fx.charges('封属', a[2], foe=True)
        return fx.purge().then(_try_status(status_name(a[1]), a[0]/100).otherwise(fallback)).otherwise(fallback)
    if eid == 1922:
        return fx.purge().then(fx.give('属性命中失效', a[0], start=fx.ON_ACTION, foe=True))
    if eid in (2557, 2558):
        prerequisite = fx.purge() if eid == 2557 else fx.clear()
        return prerequisite.then(*(fx.inflict(status_name(code)) for code in a))
    raise ValueError(f'未实现的试验技能组合 {eid}')


def _effect(sid, eid, a, *, rules_version=CURRENT_RULES):
    """Compile one clearly scoped hit clause. Unknown shapes deliberately fall through."""
    if eid in _SHARED:
        return _shared_effect(sid, eid, a)
    if eid in _STATUS and len(a) == 1 and 0 <= a[0] <= 100:
        return fx.inflict(_STATUS[eid], a[0]/100)
    if eid == 585 and len(a) == len(STAGES):
        nonzero = set(a) - {0}
        if len(nonzero) == 1 and 1 <= max(nonzero) <= 6:
            return fx.change(max(nonzero), tuple(k for k, n in zip(STAGES, a) if n))
    if eid in _TIMED and len(a) == 1 and a[0] > 0:
        key, start, foe = _TIMED[eid]
        return fx.give(key, a[0], start=start, foe=foe)
    if eid in _CHARGES and len(a) == 1 and a[0] > 0:
        return fx.charges(_CHARGES[eid], a[0])
    if eid in _PAIRED and len(a) == 2 and min(a) > 0:
        key, start, foe = _PAIRED[eid]
        return fx.give(key, *a, start=start, foe=foe)
    if eid in _PULSES:
        key, arity = _PULSES[eid]
        if len(a) != arity:
            return None
        # 1531 mode 1 (29188) has a different, unverified HP basis.
        if eid == 1531:
            if a[2] != 0 or min(a[:2]) <= 0:
                return None
        elif min(a) <= 0:
            return None
        # Record the source skill on the removable marker. used() reads its
        # own validated parameters, never the opponent's or another loadout's.
        return fx.give(key, a[0], sid, start=fx.NEXT if eid == 924 else fx.NOW)
    if eid in _BOOSTS and len(a) == (2 if eid in (993, 1014) else 1) and 1 <= a[0] <= 6:
        if eid == 993:
            status_name(a[1])
        if eid != 1014 or a[1] > 0:
            return _boost(eid, a[0], a[1] if len(a) == 2 else None)
    if eid in (450, 683) and len(a) == 2 and 0 <= a[0] <= a[1]:
        return _random_amount(eid == 450, *a)
    if eid in (426, 693, 1475) and len(a) == 2 and a[0] > 0 and 0 < a[1] <= (200 if eid == 693 else 100):
        key = {426: '闪避攻击', 693: '额外增伤', 1475: '减粉'}[eid]
        return fx.give(key, a[0], a[1]/100, start=fx.NEXT if eid == 693 else fx.ON_ACTION)
    if eid == 971 and len(a) == 3 and a[2] == 2 and min(a) > 0:
        return fx.give('吸取', *a[:2])  # shared after_use handles the half-HP check
    if eid == 849 and len(a) == 2 and a[0] > 0 and 1 <= a[1] <= len(STAGES):
        return fx.give('青萝', *a)  # engine invokes forest.before before damage
    if eid == 599 and len(a) == 3 and a[0] > 0 and a[1] == 2 and 1 <= a[2] <= 100:
        return fx.give('减伤', a[0], a[2]/100, start=fx.ON_ACTION)
    if eid == 620 and len(a) == 2 and a[0] > 0 and 1 <= a[1] <= 16:
        return fx.give('暴击率', a[0], a[1]/16, start=fx.NEXT)
    if eid == 776 and len(a) == 1 and a[0] > 0:
        return fx.give('攻击伤害翻倍', a[0], start=fx.NEXT)
    if eid == 1179 and len(a) == 2 and a[0] > 0 and a[1] == 100:
        return fx.purge().then(fx.charges('翻倍', a[0]))
    if eid == 1121 and len(a) == 2 and a[0] > 0 and a[1] == 50:
        return fx.charges('粉减半', a[0])
    if eid == 583 and len(a) == 1 and 1 <= a[0] <= 5:
        return fx.drain_pp(a[0])
    if eid == 681 and len(a) == 1 and a[0] > 0:
        sure = '攻击必中' if rules_version >= 14 else '必中'
        return fx.give(sure, a[0], start=fx.NEXT).then(fx.give('必暴', a[0], start=fx.NEXT))
    if eid in (514, 1005, 1257) and len(a) == 1 and a[0] > 0:
        return _hp(eid, a[0], 1)
    if eid in (852, 1239, 1241) and len(a) == 2 and min(a) > 0:
        return _hp(eid, *a)
    if eid in (1163, 1206, 1233) and len(a) == 3 and 0 < a[0] <= a[2] <= 100 and a[1] > 0:
        return _drain(sid, *a) if eid == 1233 else _rising_damage(sid, eid, *a)
    # 神念净世斩: skill_effect_param 4/35, 0 = 自身, 1 = 不处于.
    if len(a) == 3 and a[:2] == (0, 1):
        if eid == 2606:
            return _not_immune('异常').then(fx.inflict(status_name(a[2])))
        if eid == 2607 and 1 <= a[2] <= 6:
            return _not_immune('弱化').then(fx.change(-a[2]))
        if eid == 2608 and a[2] > 0:
            return _not_immune('固定').then(fx.fixed(a[2]))
        if eid == 2609 and 0 < a[2] <= 100:
            return _not_immune('百分比').then(_foe_damage(a[2]))
    if eid in (756, 1187, 1482, 1605) and len(a) == 2 and 0 < a[0] <= 100:
        status = fx.inflict(status_name(a[1]), a[0]/100)
        if eid == 1187:
            return status.otherwise(fx.purge())
        if eid == 1482:
            return status.otherwise(fx.steal())
        return status
    if eid == 2218 and len(a) == 3 and a[0] > 0 and a[1] in (33, 34) and 1 <= a[2] <= 6:
        return _stars(a[0], status_name(a[1]), a[2])
    if eid in (39, 93, 438) and len(a) == 2 and 0 < a[0] <= 100 and a[1] > 0:
        action = {39: _pp(a[1], 0, True), 93: fx.fixed(a[1]), 438: fx.heal(a[1])}
        return _chance(a[0]).then(action[eid])
    if eid == 572 and len(a) == 3 and 0 < a[1] <= 100:
        return _has_status(status_name(a[0])).then(fx.inflict(status_name(a[2]), a[1]/100))
    if eid in (937, 2095) and len(a) == 4 and 0 < a[0] <= 100 and min(a[2:]) > 0:
        attempt = fx.inflict(status_name(a[1]), a[0]/100).otherwise(
            fx.give('降先制', *a[2:], start=fx.NEXT, foe=True))
        return fx.full().then(attempt) if eid == 2095 else attempt
    if eid in (936, 966, 1058, 1471, 2533) and len(a) == 3 and 0 < a[0] <= 100 and a[2] > 0:
        attempt = fx.inflict(status_name(a[1]), a[0]/100)
        if eid == 1471:
            fallback = fx.heal(a[2])
            return fx.clear().then(attempt.otherwise(fallback)).otherwise(fallback)
        if eid == 2533:
            return attempt.otherwise(fx.pp(a[2]))
        if eid == 966:
            return attempt.otherwise(fx.change(a[2])) if a[2] <= 6 else None
        key = '封攻' if eid == 1058 else '封属'
        return attempt.otherwise(fx.give(key, a[2], start=fx.ON_ACTION, foe=True))
    if eid == 1122 and len(a) == 2 and 1 <= a[0] <= 6:
        return fx.change(-a[0]).otherwise(fx.inflict(status_name(a[1])))
    if eid == 1119 and len(a) == 2 and min(a) > 0:
        return fx.clear_both().then(fx.give('先制', *a, start=fx.NEXT))
    if eid == 766 and len(a) == 2 and min(a) > 0:
        return fx.clear().then(fx.give('输出上限', *a, start=fx.ON_ACTION, foe=True))
    if eid == 2158 and len(a) == 1:
        return fx.cleanse().then(fx.inflict(status_name(a[0])))
    if eid == 636 and len(a) == 2 and a[0] == 0:
        return fx.clear().then(fx.inflict(status_name(a[1])))
    if eid in (1297, 1399) and len(a) == 2 and a[1] > 0:
        fallback = fx.drain(a[1]) if eid == 1297 else fx.charges('免异常', a[1])
        return fx.purge().then(fx.inflict(status_name(a[0])).otherwise(fallback)).otherwise(fallback)
    if len(a) == 1 and a[0] >= 0 and eid in (733, 889, 1054):
        return (fx.purge() if eid == 889 else _reverse()).then(fx.inflict(status_name(a[0])))
    if len(a) == 1 and a[0] > 0:
        if eid == 856:
            return fx.purge().then(fx.heal(a[0]))
        if eid == 872:
            return fx.steal().then(fx.give('封属', a[0], start=fx.ON_ACTION, foe=True))
        if eid == 905:
            return fx.clear().then(fx.give('禁疗', a[0], start=fx.ON_ACTION, foe=True))
        if eid == 1099:
            return fx.clear().then(fx.charges('免异常', a[0]))
        if eid == 2097:
            return fx.full().otherwise(fx.give('封属', a[0], start=fx.ON_ACTION, foe=True))
        if eid == 847:
            return fx.shield(a[0])
        if eid == 1955:
            return _bench_heal(a[0])
        if eid in (959, 1052) and a[0] <= 6:
            return (fx.clear() if eid == 1052 else fx.purge()).then(fx.change(a[0]))
        if eid in (805, 1441) and a[0] <= 5:
            return (fx.clear() if eid == 805 else fx.undebuff()).then(fx.drain_pp(a[0]))
        if eid in (867, 868):
            action = fx.purge() if eid == 867 else fx.clear()
            return action.then(fx.give('降先制', 1, a[0], start=fx.NEXT, foe=True))
        if eid in (1115, 1208):
            action = fx.undebuff() if eid == 1115 else _reverse()
            return action.then(fx.charges('封攻', a[0], foe=True))
        if eid == 794:
            return fx.clear().then(fx.give('免攻击', a[0], start=fx.ON_ACTION))
        if eid == 928:
            return fx.purge().then(fx.guard_team(a[0]))
        if eid == 942:
            return fx.purge().then(fx.drain(a[0]))
        if eid == 913:
            return fx.purge().then(fx.give('额外增伤', 1, a[0]/100, start=fx.NEXT))
        if eid == 1055:
            return fx.clear().then(fx.give('封攻', a[0], start=fx.NEXT, foe=True))
        if eid in (781, 797, 1056):
            action = _reverse() if eid == 1056 else fx.purge()
            return action.then(fx.give('禁疗' if eid == 797 else '封属', a[0], start=fx.ON_ACTION, foe=True))
        if eid == 1221:
            return _reverse().then(fx.charges('免异常', a[0]))
    if not a:
        if eid == 85:
            return fx.steal()
        if eid == 87:
            return fx.pp(99)
        if eid == 143:
            return _reverse_foe()
        if eid == 180:
            return fx.purge()
        if eid == 444:
            return _pp(1, 1, False)
        if eid == 521:
            return _reverse()
        if eid == 835:
            return _reverse().then(fx.heal())
        if eid == 1164:
            return _reverse_foe().otherwise(fx.clear(), fx.purge())
        if eid == 1167:
            return fx.undebuff().then(fx.heal())
        if eid == 1232:
            return _reverse(True)
        if eid == 1974:
            return fx.clear().then(fx.pp(99))


# The release integrator explicitly registers reviewed modules. Never discover
# handlers from the file system or trust an EID alone as evidence of coverage.
_RULE11_PROVIDERS = (
    trial_actions, trial_formulas, trial_kings, trial_rituals, trial_history, trial_hunts,
    trial_responses, trial_returns, trial_swords, trial_domains, trial_glyphs, trial_inscriptions,
    trial_corona, trial_reactions, trial_spans, trial_classic, trial_oaths, trial_forms,
    trial_intervals,
)
EXTRAS = (trial_extra_a, trial_extra_b, trial_extra_c, trial_extra_d,
          trial_extra_e, trial_extra_f, trial_extra_g, trial_extra_h,
          trial_extra_i, trial_extra_j, trial_extra_k, trial_extra_l, trial_extra_timing,
          *_RULE11_PROVIDERS)
EXTRA_EVENTS = frozenset({
    'before_opponent_damage', 'after_damage', 'reflect_status', 'after_ko', 'allow_zero_pp', 'use',
    'enemy_heal', 'segment_hit', 'status_removed',
    'before_damage', 'before_guard', 'lethal_damage',
    'enter', 'start', 'finish', 'turn_end', 'after_turn', 'leave', 'action_end', 'defeated',
    'enemy_entry', 'used', 'missed', 'after_attack', 'on_attack', 'opponent_use', 'opponent_used',
    'damage_bonus', 'incoming_damage', 'shield_broken', 'boosts_cleared', 'purged', 'status_immunity',
})
_HIT_PHASES = frozenset({'hit', 'prepare', 'verdict', 'before_damage'})
_EXTRA_PHASES = {
    'iconHit': _HIT_PHASES | EXTRA_EVENTS | {'priority'},
    'iconInherent': {'priority', 'invalid', 'prepare', 'used', 'missed', 'damage_bonus', 'enter'},
    'unmarked': {'hit'},
}


@dataclass(frozen=True)
class _Extra:
    eid: int
    args: tuple
    callback: Callable

    def run(self, b, c, label, *tail):
        echo = False
        if getattr(c, 'echo_slot', None) is not None:
            from .trial_echo import verified
            echo = verified(b, c)
        if c.user.trial_only and (c.id in c.user.skills or soul_arrivals.converted(b, c) or echo):
            result = self.callback(b, c, self.eid, self.args, *tail)
            _record(b, c, label, self.eid, self.args, result)


# These inherent mechanics require every listed clock. Do not relax the
# whitelist for other skills that use the same equipment icon.
_INHERENT_SEQUENCES = {
    (37431, 2197, ()): ('sure_hit',),
    (38296, 2424, ()): ('start',),
    (37684, 1860, ()): ('priority', 'sure_hit'),
    (37218, 2000, ()): ('priority', 'sure_hit'),
    (36744, 2028, ()): ('sure_hit',),
    (38492, 2028, ()): ('sure_hit',),
    (37087, 2006, ()): ('invalid', 'opponent_use', 'opponent_used'),
    (38086, 2345, ()): ('allow_zero_pp', 'priority'),
    (29149, 2346, ()): ('allow_zero_pp', 'use'),
    (29150, 2347, ()): ('allow_zero_pp', 'use'),
}


def _extra(sid, index, eid, args, tag, rules_version):
    """A provider certifies the entire (skill, effect, arguments) or returns None."""
    signed = trial_forms.PHASES.get((sid, eid, args)) if rules_version >= 11 else None
    if (tag not in _EXTRA_PHASES and not signed) or (sid, eid) == (37742, 883):
        return None
    owners = [m for m in EXTRAS if isinstance(getattr(m, 'TAGS', None), dict) and eid in m.TAGS]
    if len(owners) != 1 or owners[0].TAGS[eid] != tag:
        return None
    if rules_version < 11 and owners[0] in _RULE11_PROVIDERS:
        return None
    if _plan(sid, rules_version, native_only=True).flags[index]:
        return None
    compile_clause = getattr(owners[0], 'compile_clause', None)
    if not callable(compile_clause):
        return None
    phases = trial_bindings.resolve(compile_clause, owners[0].TAGS, rules_version, sid, eid, args)
    if isinstance(phases, str):
        phases = (phases,)
    sequence = signed or (_INHERENT_SEQUENCES.get((sid, eid, args)) if tag == 'iconInherent' else None)
    if sequence is None and rules_version >= 11 and tag == 'iconInherent' and args == ():
        sequence = {2000: ('priority', 'sure_hit'), 2028: ('sure_hit',),
                    2006: ('invalid', 'opponent_use', 'opponent_used')}.get(eid)
    if (not isinstance(phases, tuple) or not phases or any(type(p) is not str for p in phases)
            or len(set(phases)) != len(phases)
            or (phases != sequence if sequence else not set(phases) <= _EXTRA_PHASES[tag])):
        return None
    if not signed and tag == 'iconHit' and (_HIT_PHASES.isdisjoint(phases)
                             or ('priority' in phases and 'hit' not in phases)):
        return None
    if {'prepare', 'verdict', 'before_damage'}.intersection(phases):
        panel = trial_table()['skills'].get(str(sid))
        category = panel[1] if panel else combat()['skills'][str(sid)][0]
        if category not in (1, 2):
            return None
    # A partial declaration must neither run its first stage nor count as covered.
    handlers = []
    for phase in phases:
        callback = getattr(owners[0], phase, None)
        if not callable(callback):
            return None
        handlers.append((phase, _Extra(eid, args, callback)))
    return handlers


@dataclass(frozen=True)
class _Plan:
    flags: tuple
    inherent: frozenset
    prepare: tuple
    hits: tuple
    pulses: tuple
    invalid: tuple = ()
    verdict: tuple = ()
    per_turn: tuple = ()
    on_purge: tuple = ()
    priority: tuple = ()
    after_turn: tuple = ()
    receive: tuple = ()
    before_damage: tuple = ()
    events: tuple = ()
    opponent_use: tuple = ()
    damage: tuple = ()
    sure_hit: tuple = ()


def _valid(eid, a, schema):
    if len(a) != schema[eid] or any(n <= 0 for n in a):
        return False
    if eid == 31:
        return a[0] <= a[1] <= 10
    if eid in (88, 1129):
        return a[0] <= 100
    if eid == 511:
        return a[0]+a[2] <= 100
    if eid == 1106:
        status_name(a[2])
        return a[1] <= 100
    if eid == 1930:
        return a[2] <= 10
    if eid in (877, 1283):
        return a[0] <= 6
    return True


@lru_cache(None)
def _trial_moves():
    # Some attacks are shared with the standard roster and are not stored
    # in the trial-only panel table. Check the actual trial learnsets.
    return frozenset(sid for uid, pet in trial_table()['pets'].items() if int(uid) not in DEFAULT
                     for sid, *_ in pet['moves'])


@lru_cache(None)
def _plan(sid, rules_version=CURRENT_RULES, *, native_only=False):
    refs = references()
    rows = refs['skills'].get(str(sid), [])
    flags = [False] * len(rows)
    if str(sid) in refs['conflicts']:
        return _Plan(tuple(flags), frozenset(), (), (), ())
    rules5 = rules_version >= 5 and sid in _trial_moves()
    inherent, prep, hits, pulses, invalid = set(), [], [], [], []
    verdicts, per_turn, priority, deferred = [], [], [], []
    receive, before, events = [], [], []
    opponent_use, damage, sure_hit = [], [], []
    on_purge = ()
    stage_rows, indices = [], set()

    def flush():
        if stage_rows:
            hits.extend(shared._stages(sid, stage_rows[0][0], stage_rows))
            stage_rows.clear()
            indices.clear()

    for i, row in enumerate(rows):
        if (not isinstance(row, list) or len(row) != 2 or type(row[0]) is not int
                or not isinstance(row[1], list) or any(type(n) is not int for n in row[1])):
            flush()
            continue
        eid, a = row[0], tuple(row[1])
        added = rules_version >= 11 and a == _ADDED_11.get(eid, {}).get(sid)
        # A verdict purge on 38625 would also undo its own 478, even before
        # the seal becomes active. Keep this interaction pending confirmation.
        if sid == 38625 and eid == 1962:
            flush()
            continue
        if ((rules_version == 1 and eid not in _V1_EFFECTS)
                or (rules_version < 3 and eid in _V3_EFFECTS)):
            flush()
            continue
        expected = ('iconInherent' if eid in _INHERENT or eid in _INVALID or eid in _PRIORITY
                    or eid in _INVALID_4 or eid in _PRIORITY_4 or eid in _ATTACK_4
                    or eid in _ATTACK_5 or eid in _PRIORITY_5 or eid in owners.SONGS
                    or eid == 1395 else
                    'unmarked' if eid in (31, 42) else 'iconHit')
        try:
            tag = trigger_tag(eid)
        except KeyError:
            tag = None
        if rules_version >= 11:
            # Glossary 544/545 and the twin blades are carried, never on-hit.
            if (tag == 'iconInherent' and ((sid, eid, a) in (
                        (29484, 1619, ()), (28767, 1619, ()), (36303, 1894, ()),
                        (29402, 2545, ()), (28810, 2210, ()), (38272, 2417, ()), (38526, 2561, ()),
                        (38418, 2142, ()), (38325, 2142, ()),
                        (37882, 2220, ()), (37665, 2220, ()),
                        (37462, 1616, ()), (37463, 1616, ()), (37210, 1616, ()), (38424, 1616, ()),
                        (38549, 2157, ()), (38549, 2422, ()), (38437, 2422, ())) or
                    (eid == 2190 and a == soul_arrivals.PASSIVE.get(sid)))
                    and sum(1 for r in rows if isinstance(r, list) and r and r[0] == eid) == 1):
                flush()
                inherent.add(eid)
                flags[i] = True
                continue
            if (tag=='iconHit' and (sid,eid,a)==(29484,1673,(10,255))
                    and sum(1 for r in rows if isinstance(r,list) and r and r[0]==eid)==1):
                # Attribute source. The echo owns attack floor and hit routing.
                flush()
                inherent.add(eid)
                flags[i] = True
                continue
            if tag == 'iconHit' and not a and (
                    (eid == 2389 and sid in (38462, 38463)) or (eid == 2503 and sid == 38418)):
                flush()
                inherent.add(eid)  # attack_rules checks hit suppression at use time
                flags[i] = True
                continue
        # 2190[11] is a carried-move effect. It is dispatched at 355,
        # never at the point where the move is selected or used.
        if (rules_version >= 10 and sid == 29211 and eid == 2190 and a == (11,)
                and tag == 'iconInherent' and entry_fields.tree_sources(refs)
                and sum(1 for r in rows if isinstance(r, list) and r and r[0] == 2190) == 1):
            flush()
            inherent.add(eid)
            flags[i] = True
            continue
        if rules5 and EXTRAS and not native_only:
            extra = _extra(sid, i, eid, a, tag, rules_version)
            if extra is not None:
                flush()
                for phase, handler in extra:
                    if phase in EXTRA_EVENTS:
                        events.append((phase, handler))
                    else:
                        {'prepare': prep, 'hit': hits, 'invalid': invalid,
                         'priority': priority, 'verdict': verdicts, 'sure_hit': sure_hit}[phase].append(handler)
                if tag == 'iconInherent':
                    inherent.add(eid)
                flags[i] = True
                continue
        if tag != expected:
            flush()
            continue
        if (eid in (4, 5) and len(a) == 3 and 0 <= a[0] < len(STAGES)
                and 0 <= a[1] <= 100 and 1 <= (a[2] if eid == 4 else -a[2]) <= 6):
            if stage_rows and (stage_rows[0][0] != eid or a[0] in indices):
                flush()
            indices.add(a[0])
            stage_rows.append((eid, a))
            flags[i] = True
            continue
        flush()
        try:
            if not a and (eid in _INHERENT or (added and (eid in _ATTACK_4 or eid in _ATTACK_5))
                          or (rules_version >= 4 and sid in _ATTACK_4.get(eid, ()))
                          or (rules5 and (sid in _ATTACK_5.get(eid, ()) or owners.SONGS.get(eid) == sid))):
                inherent.add(eid)
            elif (_PRIORITY.get(eid) == a or
                  (rules_version >= 11 and (sid, eid, a) == (30127, 954, (1,))) or
                  (rules_version >= 4 and _PRIORITY_4.get(eid) == a) or
                  (rules5 and _PRIORITY_5.get(eid) == a)):
                inherent.add(eid)
            elif (added and (eid in _VERDICT or eid in _VERDICT_4 or eid in _VERDICT_5 or eid in _ENTRY_5)
                  or a in _VERDICT.get(eid, ()) or
                  (rules_version >= 6 and (sid, eid, a) == (38084, 2341, ())) or
                  (rules_version >= 4 and a in _VERDICT_4.get(eid, ())) or
                  (rules5 and (a in _VERDICT_5.get(eid, ()) or a == _ENTRY_5.get(eid, {}).get(sid)))):
                if eid == 1709:
                    hits.append((eid, a))
                verdicts.append((eid, a))
            elif eid == 433 and (added or (len(a) == 1+len(STAGES) and a[0] in (2, 3)
                                          and any(a[1:]) and set(a[1:]) <= {-1, 0, 1})):
                marker = fx.give(_END_MARKERS[eid], a[0], sid)
                hits.append(replace(marker, terms=((eid, a),)))
                per_turn.append((eid, a))
            elif ((_INVALID.get(eid) == a and (not rules5 or eid != 2086 or sid == owners.POEMS[eid]))
                  or (rules_version >= 4 and _INVALID_4.get(eid) == a)):
                inherent.add(eid)
                invalid.append((eid, a))
            elif (rules_version >= 11 and sid in (28886, 37763) and eid == 2237 and a == (100,)
                  or added and (eid in _POWER_4 or eid in _POWER_5)
                  or rules_version >= 4 and a in _POWER_4.get(eid, ()) or
                  rules5 and a in _POWER_5.get(eid, ())):
                if eid == 1395:
                    inherent.add(eid)
                if eid == 921:
                    hits.append((eid, a))
                prep.append((eid, a))
            elif rules5 and eid in _OPPONENT_USE_5 and (added or a == _OPPONENT_USE_5[eid].get(sid)):
                if eid in (663, 2060):
                    status_name(a[2])
                marker = fx.give(_USE_KEYS[eid], a[0], sid, start=fx.ON_ACTION)
                hits.append(replace(marker, terms=((eid, a),)))
                opponent_use.append((eid, a))
            elif rules5 and eid in _DAMAGE_5 and (added or a == _DAMAGE_5[eid].get(sid)):
                if eid in (1808, 2094):
                    hits.append((eid, a))
                elif eid == 1686:
                    prep.append((eid, a))
                damage.append((eid, a))
            elif rules5 and eid in _RECEIVE_5 and (added or a == _RECEIVE_5[eid].get(sid)):
                status_name(a[1 if eid == 1188 else 2])
                marker = fx.give(_RECEIVE_KEYS[eid], a[0], sid, start=fx.ON_ACTION)
                hits.append(replace(marker, terms=((eid, a),)))
                receive.append((eid, a))
            elif rules5 and eid in _BEFORE_5 and (added or a == _BEFORE_5[eid].get(sid)):
                if eid == 1959:
                    status_name(a[1])
                elif eid == 2498:
                    for code in a[:2]:
                        status_name(code)
                elif (eid == 1481 and i == 1 and hits and isinstance(hits[-1], fx.Effect)
                      and hits[-1].terms == ((867, (3,)),)):
                    # 37388. Preserve the preceding purge's position, and
                    # leave it in hit() in older rules or if 1481 is invalid.
                    hits.pop()
                    before.append((0, 867, (3,)))
                before.append((i, eid, a))
            elif rules_version >= 6 and (sid, eid, a) in (
                    (29485, 2600, ()), (38426, 2506, ()), (29539, 2637, (1, 2))):
                hits.append((eid, a))
            elif rules5 and eid == 128 and (added or a == _CONVERT_5.get(sid)):
                marker = fx.give('攻击转化', a[0], start=fx.ON_ACTION)
                hits.append(replace(marker, terms=((eid, a),)))
            elif rules5 and (added and (eid in _OWNER_HITS_5 or eid in _HIT_PENALTIES_5)
                             or a == _RETIRE_5.get(eid, {}).get(sid)
                             or a == _OWNER_HITS_5.get(eid, {}).get(sid)
                             or a == _HIT_PENALTIES_5.get(eid, {}).get(sid)):
                if eid in (2327, 2355):
                    status_name(a[1])
                elif eid == 2383:
                    prep.append((eid, a))
                hits.append((eid, a))
            elif rules5 and eid in _AFTER_TURN_5 and (added or a == _AFTER_TURN_5[eid].get(sid)):
                if eid == 2068:
                    status_name(a[1])
                hits.append((eid, a))
                deferred.append((eid, a))
            elif rules5 and eid == 761 and (added or a == _HEAL_REDUCTION_5.get(sid)):
                marker = fx.give('受疗降低', *a, start=fx.ON_ACTION, foe=True)
                hits.append(replace(marker, terms=((eid, a),)))
            elif rules_version >= 4 and eid == 1304 and (added or a == _IGNORE_DEFENSE_4.get(sid)):
                marker = fx.give('忽略双防', *a, start=fx.NEXT)
                hits.append(replace(marker, terms=((eid, a),)))
            elif (rules_version >= 4 and eid == 1400 and (added or a == _PURGE_4.get(sid)) or
                  rules5 and eid == 1886 and (added or a == _PURGE_5.get(sid))):
                if eid == 1400:
                    status_name(a[2])
                marker = fx.give('消回合反制', a[0], sid, start=fx.ON_ACTION)
                hits.append(replace(marker, terms=((eid, a),)))
                on_purge = (eid, a)
            elif (added and (eid in _CAST_4 or eid in _CAST_5 or eid in _GRANTS_5)
                  or rules_version >= 4 and a in _CAST_4.get(eid, ()) or
                  rules5 and (a in _CAST_5.get(eid, ()) or a == _GRANTS_5.get(eid, {}).get(sid))):
                hits.append((eid, a))
            elif rules5 and (added and eid in _CHAINS_5 or a in _CHAINS_5.get(eid, ())):
                hits.append(replace(_chain_v5(sid, eid, a), terms=((eid, a),)))
            elif rules_version >= 4 and (added and eid in _CHAINS_4 or a in _CHAINS_4.get(eid, ())):
                hits.append(replace(_chain(eid, a), terms=((eid, a),)))
            elif (added and (eid in _RECURRING_4 or eid in _RECURRING_5)
                  or rules_version >= 4 and a in _RECURRING_4.get(eid, ()) or
                  rules5 and a in _RECURRING_5.get(eid, ())):
                # 470 uses skill_effect_param/18, zero-based indices into 1..6.
                duration = a[0]+1 if eid == 470 else a[0]
                marker = fx.give(_MARKERS[eid], duration, sid)
                hits.append(replace(marker, terms=((eid, a),)))
                pulses.append((eid, a))
            elif (rules_version >= 4 and eid == 165 and a in ((2, 2), (3, 2)) or
                  rules5 and (added and eid in _TURN_END_5 or a in _TURN_END_5.get(eid, ()))):
                if eid == 448:
                    hits.append((eid, a))
                else:
                    marker = fx.give(_END_MARKERS[eid], a[0], sid)
                    hits.append(replace(marker, terms=((eid, a),)))
                per_turn.append((eid, a))
            elif eid in _PREPARE and (added or _valid(eid, a, _PREPARE)):
                prep.append((eid, a))
            elif eid in _ON_HIT and (added or _valid(eid, a, _ON_HIT)):
                hits.append((eid, a))
            else:
                effect = _effect(sid, eid, a, rules_version=rules_version)
                if effect is None:
                    continue
                hits.append(replace(effect, terms=((eid, a),)))
                if eid in _PULSES:
                    pulses.append((eid, a))
        except (KeyError, ValueError):
            continue  # an unknown status or invalid shared shape affects just this clause
        flags[i] = True
    flush()
    # 1949 shares 1959's engine dispatch, and must not claim coverage without it.
    if before and not any(eid == 1959 for _, eid, _ in before):
        for index, eid, _ in before:
            if eid == 1949:
                flags[index] = False
        before = [row for row in before if row[1] != 1949]
    return _Plan(tuple(flags), frozenset(inherent), tuple(prep), tuple(hits), tuple(pulses),
                 tuple(invalid), tuple(verdicts), tuple(per_turn), on_purge, tuple(priority),
                 tuple(deferred), tuple(receive), tuple((eid, a) for _, eid, a in before), tuple(events),
                 tuple(opponent_use), tuple(damage), tuple(sure_hit))


def listeners(u, phase, rules_version):
    """Yield equipped clauses in slot and row order. The caller checks event liveness."""
    if (rules_version < 5 or not u.trial_only or not EXTRAS
            or type(phase) is not str or phase not in EXTRA_EVENTS):
        return
    for sid in u.skills:
        for event, handler in _plan(sid, rules_version).events:
            if event == phase:
                yield sid, handler


def covered(sid, *, rules_version=CURRENT_RULES):
    return _plan(sid, rules_version).flags if type(sid) is int else ()


def has(sid, eid, *, rules_version=CURRENT_RULES):
    if type(sid) is not int or type(eid) is not int:
        return False
    plan = _plan(sid, rules_version)
    if rules_version >= 14 and eid in (2273, 2313):
        # The engine checks these before accuracy. Their other half is an
        # on-hit clause, so neither appears in plan.inherent.
        args = trial_corona.RULES[eid][2].get(sid)
        return any(isinstance(row, _Extra) and row.eid == eid and row.args == args for row in plan.hits)
    if eid == 2327:
        args = _ADDED_11[2327].get(sid, (3, 16)) if rules_version >= 11 else (3, 16)
        return (eid, args) in plan.hits
    return eid in plan.inherent or (eid in (1481, 1959, 2498)
                                     and any(code == eid for code, _ in plan.before_damage))


_HIDDEN = {10367: 1, 10369: 3, 11955: 9}


def hidden_covered(sid, *, rules_version=CURRENT_RULES):
    if type(sid) is not int or sid not in _HIDDEN or (sid == 11955 and rules_version < 11):
        return False
    refs = references()
    hidden = refs['hidden'].get(str(sid))
    return (str(sid) not in refs['conflicts'] and refs['skills'].get(str(sid)) == []
            and type(hidden) is int and hidden == _HIDDEN[sid])


def _record(b, c, label, eid, args, triggered):
    if b.rules_version >= 5 and eid in owners.POEMS and triggered:
        # Enqueuing a verse doesn't mean the owner will have a page or even
        # meet its condition. Only the action boundary may report a success.
        return
    if b.ledger is not None:
        b.ledger.rule(b, c.user, label, bool(triggered),
                      seerapi=[dict(effect_id=eid, args=list(args))])


def sure_hit(b, u, mid):
    """Re-evaluate inherent guarantees at accuracy time on the actual move."""
    if b.rules_version < 5 or mid not in u.skills:
        return False
    return any(extra.callback(b, u, mid, extra.eid, extra.args)
               for extra in _plan(mid, b.rules_version).sure_hit)


def priority_bonus(b, u, mid):
    """A pure delta. The engine handles loss of priority and the older 881."""
    if (b.rules_version < 3 or not u.trial_only or not u.hp
            or b.front(u.side) is not u or mid not in u.skills):
        return 0
    v = b.enemy(u)
    plan = _plan(mid, b.rules_version)
    inherent = plan.inherent
    bonus = trial_souls.priority_bonus(b, u, mid)
    if b.rules_version >= 11 and u.uid == 3488 and u.charges['黄泉妖偈'] == mid:
        bonus += 1
    if 2302 in inherent:
        bonus += sum(pp < 3 for pp in v.pp.values())
    if 1002 in inherent and v.status:
        bonus += 1
    if 779 in inherent and v.up:
        bonus += 2
    if 747 in inherent and u.down:
        bonus += 1
    if 836 in inherent and u.hp > v.hp:
        bonus += 1
    if 954 in inherent and u.hp < v.hp:
        bonus += 1
    if 1117 in inherent and u.low:
        bonus += 2
    if 2192 in inherent and not u.up:
        bonus += 1
    if 2242 in inherent and u.pp[mid] < u.skills[mid].pp:
        bonus += 1
    if 1484 in inherent and u.low:
        bonus += 1
    if 2020 in inherent and u.status:
        bonus += 3
    if 2247 in inherent and _living(b, u.side) == 1:
        bonus += 1
    if 2349 in inherent and v.down:
        bonus += 3
    if 2382 in inherent and owners.singer(u) and v.memory['曝']:
        bonus += 1
    for extra in plan.priority:
        amount = extra.callback(b, u, mid, extra.eid, extra.args)
        if type(amount) is int:
            bonus += amount
    return bonus


def _living(b, side):
    # A paired unit is one slot, also while waiting for its reserve to take over.
    return sum(1 for p in b.teams[side] if not p.memory['消逝'] and
               (p.hp or (p.reserve and p.reserve.hp)))


def _vanish_first(b, side):
    for p in b.teams[side]:
        if p is b.front(side) or p.hp or p.reserve or not p.out or p.memory['消逝']:
            continue
        p.memory['消逝'] = 1
        p.maxhp = 0
        b.note(p, '消逝')
        return True
    return False


def verdict(b, c, ko):
    """Use the engine verdict after defeat responses, never infer KO at hit."""
    u, v = c.user, c.target
    if (b.rules_version < 3 or not u.trial_only or not u.hp or b.front(u.side) is not u
            or ((c.invalid or c.missed) and not c.bypass)):
        return
    restricted = u.temp['试验判定攻效受限'] == c.id
    for entry in _plan(c.id, b.rules_version).verdict:
        if isinstance(entry, _Extra):
            if c.allows(entry.eid):
                entry.run(b, c, '试验·击败判定', ko)
            continue
        eid, args = entry
        if not c.allows(eid):
            continue
        result = False
        if eid == 1821 and not ko:
            result = b.pp(u, args[0])
        elif eid == 1156 and ko:
            restored = b.pp(u, 99)
            result = b.heal(u, u.maxhp) or restored
        elif eid in (820, 984, 1218) and not ko:
            turns, amount = (1, args[0]) if eid == 984 else args
            u.give('先制', turns, amount, later=True)
            result = True
        elif eid == 1128 and ko:
            b.party[c.target.side]['下一攻击无效'] = args[0]
            result = True
        elif (eid in (2012, 2013, 2326) and ko and not v.hp and not v.reserve and not v.temp['主动退场']
              and not c.bonus and c.id in u.skills and u.entries == c.user_entry
              and v is b.enemy(u) and v.entries == getattr(c, 'target_entry', v.entries)):
            if eid == 2326:
                b.party[v.side]['后继入魅'] = 1
            else:
                # 38550 belongs to 4995. Both owners seal a single calendar
                # turn, never an unlimited next attack or attribute use.
                key = '攻击失效回合' if eid == 2012 else '属性失效回合'
                b.party[v.side][key] = b.turn+1
            result = True
        elif eid == 1960 and ko:
            u.give('锁强化', args[0], later=True)
            result = True
        elif eid == 2341 and not ko and b.rules_version >= 6:
            result = resonator.activate(b, u)
        elif eid == 2105 and not ko:
            result = _vanish_first(b, c.target.side)
        elif not ko and eid == 1962:
            result = b.purge(v)
        elif not ko and eid == 1963:
            result = b.clear_stages(v)
        elif not ko and eid == 1040 and v.hp:
            applied = not restricted and _applied(b, u, v, status_name(args[1]), args[0]/100, later=True)
            result = applied or b.change(u, args[2])
        elif not ko and eid == 833:
            result = b.drain(u, v, v.maxhp//args[0])
        elif not ko and eid == 2075:
            v.give('锁弱化', args[0], later=True)
            result = True
        elif not ko and eid == 2351:
            if restricted or not b.change(v, -args[0]):
                v.give('禁换', args[1], later=True)
            result = True
        elif eid == 66 and ko:
            result = b.heal(u, u.maxhp//args[0])
        elif eid == 67 and ko and not v.hp:
            result = b.reduce_next_entry_hp_fraction(v, args[0])
        elif eid == 840 and ko and not v.hp:
            result = b.drain_next_entry(v, args[0])
        elif eid == 582 and not ko:
            u.give('必暴', args[0], later=True)
            result = True
        elif eid == 920 and not ko:
            u.give('增伤', 1, args[0]/100, later=True)
            result = True
        elif (eid == 964 and not ko) or (eid == 709 and ko):
            for key, amount in u.stages.items():
                if amount > 0:
                    result |= b.change(u, amount, (key,))
        elif eid == 1709:
            loss = c.__dict__.pop('_trial_1709_loss', 0)
            if not ko and loss:
                result = b.heal(u, loss)
        _record(b, c, '试验·击败判定', eid, args, result)


def _equipped_song(b, u, v, eid):
    """Run only the copy granted by an equipped skill, never the soul's copies."""
    sid = owners.SONGS[eid]
    if (b.rules_version < 5 or not owners.singer(u) or not u.hp or not v.hp
            or b.front(u.side) is not u or b.enemy(u) is not v
            or sid not in u.skills or not has(sid, eid, rules_version=b.rules_version)):
        return
    if eid == 2372 and v.status:
        changed = b.change(u, 1)
    elif eid == 2373 and u.temp.get('欢歌原判', u.hp < v.hp):
        # The soul can already have restored HP via a linked 2375.
        changed = b.pp(u, 1)
    elif eid == 2374 and v.up:
        v.give('装备降先制', 1, later=True)
        changed = True
    elif eid == 2375 and any(e.removable and e.start <= v.turn < e.stop for e in v.effects.values()):
        changed = b.heal(u, u.maxhp//6)
    else:
        return
    _source_record(b, u, '装备唱词', sid, eid, (), changed)


def finish(b, u, v):
    """Glossary 317. The engine omits this phase when the battle is interrupted."""
    if u.uid == 4853:
        _equipped_song(b, u, v, 2373)


def on_purge(b, u, v, removed):
    """The engine supplies the pre-purge values of active, removed markers."""
    if (b.rules_version < 4 or not u.trial_only or not u.hp or not v.hp
            or b.front(u.side) is not u or b.enemy(u) is not v):
        return
    if removed and u.uid == 4853:
        _equipped_song(b, u, v, 2375)
    sid = removed.get('消回合反制')
    if type(sid) is not int or sid not in u.skills:
        return
    reaction = _plan(sid, b.rules_version).on_purge
    if not reaction:
        return
    eid, args = reaction
    # One attempt per removal, regardless of how many other markers were lost.
    if eid == 1886:
        v.give('输出降低', args[1], args[2]/100, later=True)
        triggered = True
    else:
        triggered = b.inflict(u, v, status_name(args[2]), chance=args[1]/100)
    if b.ledger is not None:
        b.ledger.rule(b, u, '试验·消回合反制', triggered, source_skill=sid,
                      seerapi=[dict(effect_id=eid, args=list(args))])


def turn_end(b, u, v):
    """Read surviving markers after purges. The casting turn counts."""
    if b.rules_version < 3 or not u.trial_only or not u.hp or b.front(u.side) is not u:
        return
    for eid, key in _END_MARKERS.items():
        sid = u.value(key)
        if sid not in u.skills:
            continue
        for code, args in _plan(sid, b.rules_version).per_turn:
            if eid != code:
                continue
            if eid == 165:
                changed = b.change(u, args[1], ('def', 'spd'))
            elif eid == 448:
                changed = bool(v.hp and b.change(v, *stage_change(args[1:])))
            elif eid == 762:
                changed = bool(b.heal(u, (u.maxhp-u.hp)*args[1]//100))
            else:
                changed = False
                # 28701 lowers the user's speed. Weakness immunity must not
                # prevent the other positive stages.
                for amount in (1, 2, -1):
                    keys = tuple(k for k, n in zip(STAGES, args[1:]) if n == amount)
                    if keys:
                        changed |= b.change(u, amount, keys)
            if b.ledger is not None:
                b.ledger.rule(b, u, '试验·回合结束', changed, source_skill=sid,
                              seerapi=[dict(effect_id=eid, args=list(args))])


def _landed(b, c):
    return (b.rules_version >= 5 and c.move.attack and not c.invalid and not c.missed and not c.bonus
            and c.user.hp and c.target.hp and b.front(c.user.side) is c.user and b.enemy(c.user) is c.target
            and c.user.entries == c.user_entry and c.target.entries == getattr(c, 'target_entry', c.target.entries))


def on_attack(b, c):
    """Glossary 466. The receiver reacts once per landed attack, including zero loss."""
    u, v = c.target, c.user
    if not u.trial_only or not _landed(b, c):
        return
    if u.uid == 4853 and c.damage > 0:
        _equipped_song(b, u, v, 2374)
    for eid, key in _RECEIVE_KEYS.items():
        sid = u.value(key)
        if type(sid) is not int or sid not in u.skills:
            continue
        args = next((a for code, a in _plan(sid, b.rules_version).receive if code == eid), None)
        if args is None:
            continue
        chance, status = (100, args[1]) if eid == 1188 else args[1:3]
        changed = _applied(b, u, v, status_name(status), chance/100, later=True)
        if not changed and eid == 1188:
            changed = bool(b.drain(u, v, v.maxhp//args[2]))
        elif not changed and eid == 1322:
            changed = b.change(v, -args[3])
        if b.ledger is not None:
            b.ledger.rule(b, u, '试验·受到攻击后', changed, source_skill=sid,
                          seerapi=[dict(effect_id=eid, args=list(args))])


def _source_hit(b, u, sid, eid):
    if type(sid) is int and sid in u.skills:
        for entry in _plan(sid, b.rules_version).hits:
            if isinstance(entry, tuple) and entry[0] == eid:
                return entry[1]


def _source_record(b, u, label, sid, eid, args, triggered):
    if b.ledger is not None:
        b.ledger.rule(b, u, '试验·'+label, bool(triggered), source_skill=sid,
                      seerapi=[dict(effect_id=eid, args=list(args))])


def spend_status_guard(b, u, v, status):
    """2059 only spends when other immunity and reflection did not block the status."""
    if (b.rules_version < 5 or not u.trial_only or not u.hp or not v.hp
            or b.front(u.side) is not u or b.enemy(u) is not v):
        return False
    sid = u.charges['免异常吸取来源']
    args = _source_hit(b, u, sid, 2059)
    if not args or not u.spend('免异常吸取'):
        return False
    if not u.charges['免异常吸取']:
        u.charges.pop('免异常吸取来源')
    b.drain(u, v, args[1], '固定')
    _source_record(b, u, f'免疫{status}并吸取', sid, 2059, args, True)
    return True


def on_use(b, c):
    """Glossary 476. Actual use precedes accuracy and hit, including a failed cast."""
    u, v = c.user, c.target
    if (b.rules_version < 5 or not u.trial_only or c.bonus or not u.hp or not v.hp
            or b.front(u.side) is not u or b.enemy(u) is not v or c.id not in u.skills
            or c.user_entry != u.entries or getattr(c, 'target_entry', v.entries) != v.entries):
        return
    if u.uid == 4554:
        sid = u.value('圣邪吸取')
        if args := _source_hit(b, u, sid, 2077):
            changed = owners.sigil_use(b, u, v, args)
            _source_record(b, u, '圣邪吸取', sid, 2077, args, changed)
    elif owners.general(u):
        sid = u.value('北冥附控')
        if args := _source_hit(b, u, sid, 2016):
            # 36657 carries [5, 100, 1]. Use the engine's ordered random
            # control pool so previews never roll and replays remain stable.
            changed = any([b.inflict(u, v, s, chance=args[1]/100) for s in draw_statuses(b, u, CONTROL)])
            _source_record(b, u, '北冥附控', sid, 2016, args, changed)


def on_opponent_purge(b, u, v, removed):
    """2355. One attempt per enemy purge, regardless of removed marker count."""
    if (b.rules_version < 5 or not removed or not u.trial_only or not u.hp or not v.hp
            or b.front(u.side) is not u or b.enemy(u) is not v):
        return
    sid = u.value('对手消回合附异常')
    if args := _source_hit(b, u, sid, 2355):
        changed = b.inflict(u, v, status_name(args[1]), turns=args[2])
        _source_record(b, u, '对手消回合附异常', sid, 2355, args, changed)


def _react_to_use(b, u, v, eid, args):
    if eid == 1165:
        v.give('属性命中失效', args[1], later=True)
    elif eid == 1717:
        v.give('攻击伤害减少', args[1], args[2], later=True)
    elif eid == 716:
        # Reuse the common random-slot rule, including a draw of an empty slot.
        effect = fx.drain_pp(args[1])
        return effect.operation(b, u, v, *effect.args)
    else:
        status = status_name(args[2])
        # The user has already reached its action. Periodic statuses instead
        # follow the opponent's action-start clock in conditions.deadline.
        if not _applied(b, u, v, status, args[1]/100, later=status in CONTROL):
            if eid != 2060:
                return False
            gain = b.heal(u, u.maxhp//args[3])
            if gain and v.hp:
                b.damage(u, v, gain, '百分比')
            return bool(gain)
    return True


def on_opponent_use(b, c):
    """Respond to actual use, before the attempted move's hit or invalid check."""
    u, v = c.target, c.user
    if (b.rules_version < 5 or c.bonus or not u.trial_only or not u.hp or not v.hp
            or b.front(u.side) is not u or b.enemy(u) is not v or c.id not in v.skills
            or c.user_entry != v.entries or getattr(c, 'target_entry', u.entries) != u.entries):
        return
    for sid in u.skills:
        for eid, args in _plan(sid, b.rules_version).opponent_use:
            if c.move.attack != (eid in (1165, 716, 663)) or u.value(_USE_KEYS[eid]) != sid:
                continue
            changed = _react_to_use(b, u, v, eid, args)
            if b.ledger is not None:
                details = {}
                if isinstance(changed, fx.Outcome):
                    changed, details = changed.triggered, changed.details
                b.ledger.rule(b, u, '试验·对手使用技能', bool(changed), source_skill=sid,
                              seerapi=[dict(effect_id=eid, args=list(args))], **details)
            if not u.hp or not v.hp or b.front(u.side) is not u or b.enemy(u) is not v:
                return


def damage_bonus(b, c):
    """Read-only query for ordinary increases. Extra multipliers belong to prepare()."""
    u, v = c.user, c.target
    if not u.trial_only or c.id not in u.skills or not _landed(b, c):
        return 0
    increase = 0
    for eid, args in _plan(c.id, b.rules_version).damage:
        if not c.allows(eid):
            continue
        if eid == 1808:
            # Same timing as 38019. The purge itself belongs to hit().
            if any(effect.removable for effect in v.effects.values()):
                increase += args[0]/100
        elif eid == 2011 and owners.empowered_blade(b, u):
            increase += args[0]/100
        elif eid == 2073:
            increase += len(v.status)*args[0]/100
        elif eid == 2094 and owners.poet(u):
            increase += u.memory['空妄诗章']*args[0]/100
        elif eid in (2178, 2179, 2180):
            key = ('星芳之缠', '星火之灼', '星海之浸')[eid-2178]
            if v.value(key):
                increase += args[0]*(2 if u.hp < v.hp else 1)/100
        elif eid == 1686 and c.first:
            increase += args[0]/100
    return increase


def before_damage(b, c):
    """Return a multiplier after critical vetoes. The engine owns rolls and damage."""
    u, v = c.user, c.target
    if not u.trial_only or not _landed(b, c) or c.id not in u.skills:
        return 1
    multiplier = 1
    for eid, args in _plan(c.id, b.rules_version).before_damage:
        if not c.allows(eid):
            continue
        if eid == 867:
            purged = b.purge(v)
            if purged:
                v.give('降先制', 1, args[0], later=True)
            _record(b, c, '试验·消回合后降先制', eid, args, purged)
        elif eid == 1481:
            chance = args[0]*(2 if v.down else 1)/100
            if b.chance(chance):
                multiplier = 2
            _record(b, c, '试验·概率伤害翻倍', eid, args, multiplier == 2)
        elif eid == 2498:
            # As for 1959, a failed purge provisionally leaves both statuses
            # untriggered. Never stop after the first success or resistance.
            applied = 0
            if b.purge(v):
                for code in args[:2]:
                    applied += int(_applied(b, u, v, status_name(code), 1))
            multiplier = 2**((2-applied)//args[2]*args[3])
            _record(b, c, f'试验·附加异常 {applied} 种，伤害 ×{multiplier}', eid, args, True)
        elif eid == 1949:
            copied = False
            for key, value in v.stages.items():
                if value > 0:
                    copied |= b.change(u, value, (key,))
            if copied:
                u.charges['免异常'] = args[0]
            _record(b, c, '试验·复制强化', eid, args, copied)
        elif eid == 1959:
            applied = b.purge(v) and _applied(b, u, v, status_name(args[1]), args[0]/100)
            if not applied:
                multiplier = 2
            _record(b, c, '试验·消回合后异常' if applied else '试验·未触发伤害翻倍', eid, args, True)
    return multiplier


def _assign_hp(b, u, percent):
    before = u.hp
    if before:
        b.set_hp(u, u.maxhp*percent//100, '恢复', reason='试验·重设体力')
    return before != u.hp


def after_turn(b, u, v):
    """Glossary 329. Conditions have resolved, and the opponent may have changed."""
    if (b.rules_version < 5 or not u.trial_only or not u.hp
            or b.front(u.side) is not u or b.enemy(u) is not v):
        return
    if u.uid == 4554 and (marker := u.due_effect('圣谕复苏')):
        sid = marker.value
        if marker.start <= u.turn and marker.stop == u.turn+1 and (args := _source_hit(b, u, sid, 2067)):
            changed = owners.sigil_expire(b, u, args)
            _source_record(b, u, '圣谕复苏', sid, 2067, args, changed)
    for eid, key in _AFTER_KEYS.items():
        sid = u.due_value(key)
        if type(sid) is not int or sid not in u.skills:
            continue
        args = next((a for code, a in _plan(sid, b.rules_version).after_turn if code == eid), None)
        if args is None:
            continue
        if eid == 1655:
            # Parameter table 25. Zero omits the enemy PP loss altogether.
            loss = b.pp(v, -args[1]) if v.hp and args[1] else 0
            changed = bool(b.pp(u, args[2]) or loss)
        else:
            # 1909 and 2068 schedule a single action, not a purgeable buff.
            u.consume_due(key)
            changed = _assign_hp(b, u, args[0]) if eid == 1909 else bool(v.hp and b.purge(v))
        if b.ledger is not None:
            b.ledger.rule(b, u, '试验·回合结束后', changed, source_skill=sid,
                          seerapi=[dict(effect_id=eid, args=list(args))])


def _capture_hp(c, plan):
    args = _GRANTS_5[972].get(c.id) or _ADDED_11[972].get(c.id)
    if args is not None and (972, args) in plan.hits:
        c._trial_972_low = c.user.hp < c.target.hp


def prepare(b, c):
    """Attack preparation for trial users only, in place of basic.prepare."""
    u, v = c.user, c.target
    plan = _plan(c.id, b.rules_version)
    _capture_hp(c, plan)
    if b.rules_version >= 3:
        trial_souls.prepare(b, c)
    for entry in plan.prepare:
        if isinstance(entry, _Extra):
            if c.allows(entry.eid):
                entry.run(b, c, '试验·攻击准备')
            continue
        eid, a = entry
        if c.hit_muted and not c.bypass and eid not in (31, 1395):
            continue
        before = (c.power, c.hits, c.multiplier, c.floor, c.ignore_shield, c.crit)
        if eid == 31:
            c.hits = b.rng.randint(*a)
        elif eid == 1930:
            step, increment, cap = a
            c.hits = max(1, min(cap, 1 + u.temp['本招先制']//step*increment))
        elif (eid == 2 and v.low) or (eid == 30 and not c.first) or (eid == 40 and c.first):
            c.power *= 2
        elif eid in (37, 645) and u.hp*a[0] < u.maxhp:
            c.power *= a[1]
        elif eid == 511 and b.chance((a[0]+(a[2] if u.hp*a[1] < u.maxhp else 0))/100):
            c.power *= 2
        elif eid in (88, 1129) and b.chance(a[0]*(2 if eid == 1129 and u.up else 1)/100):
            c.multiplier *= a[1]
        elif eid == 447:
            c.floor = max(c.floor, a[0])
        elif eid == 567 and effectiveness(v.element, u.element) > 1:
            c.multiplier *= 2
        elif eid == 795:
            c.multiplier *= 1 + min(a[1], a[0]*u.uses[c.id])/100
        elif ((eid == 925 and u.hp == u.maxhp) or (eid == 1953 and v.down)
              or (eid == 2328 and not c.first)):
            c.power = c.power*(100+a[0])//100
        elif eid == 2237 and c.move.attack:
            c.power += a[0]*max(0, _living(b, v.side)-_living(b, u.side))
        elif (eid == 1048 and v.status) or (eid == 769 and not v.status):
            c.multiplier *= 1 + a[0]/100
        elif eid == 1568:
            c.ignore_shield = True
        elif eid == 2383 and owners.singer(u) and c.id in u.skills and _landed(b, c):
            c.ignore_shield = True
        elif eid == 1395 and c.first:
            c.crit = True
        elif eid == 882:
            c.power += a[0]*u.up
        elif eid == 2377:
            c.power += a[0]*v.down
        elif eid == 1103 and v.up:
            c.multiplier *= 1 + a[0]/100
        elif eid == 1686 and _landed(b, c) and v.hp > u.hp:
            # Glossary 325. Apply the independent factor once for this cast.
            c.multiplier *= 1 + a[1]/100
        elif eid == 2100 and owners.effective_shield(b, u):
            c.multiplier *= 2
        elif eid == 921:
            c._trial_921_failed = not b.chance(a[0]/100)
            if not c._trial_921_failed:
                c.multiplier *= a[1]
        elif ((eid == 842 and u.up) or (eid == 986 and c.first)
              or (eid == 1439 and v.down) or (eid == 1021 and not v.up)):
            c.multiplier *= 1 + a[0]/100
        _record(b, c, '试验·攻击准备', eid, a, before != (
            c.power, c.hits, c.multiplier, c.floor, c.ignore_shield, c.crit))
    if u.value('充电') and '电' in parts(c.move.element):
        c.multiplier *= 2
    if u.value('攻击伤害翻倍'):
        c.multiplier *= 2
    if hidden_covered(c.id, rules_version=b.rules_version):
        if (c.id == 10367 and c.first) or (c.id == 10369 and u.low):
            c.crit = True
        elif c.id == 11955 and v.status and (c.bypass or not c.hit_muted):
            # SeerAPI skill_hide_effect/9 changes base power once, before damage.
            c.power *= 2


def _paint(b, u, target, color):
    party = b.party[u.side if target == 0 else 1-u.side]
    old = party.get('幕', 0)
    party['幕记录'] = party.get('幕记录', 0) | (1 << color)
    if old == color:
        return False
    if old:
        party['幕记录'] |= 1 << old
        party['幕变化回合'] = b.turn
    party['幕'] = color
    b.note(u, ('己方' if target == 0 else '对方')+'场上变为'+_CURTAINS[color])
    return True


def after_ko(b, c):
    """Grant a previous 2089's reward even when this KO's hit effects were muted."""
    u, v = c.user, c.target
    if (b.rules_version < 5 or not owners.poet(u) or not u.hp or b.front(u.side) is not u
            or c.bonus or (c.invalid or c.missed) and not c.bypass or c.user_entry != u.entries
            or v.hp or v.reserve or v.temp['主动退场'] or _source_hit(b, u, 37004, 2089) != ()
            or not u.spend('空元之烙')):
        return
    restored = b.pp(u, 99)
    healed = b.heal(u, u.maxhp)
    _source_record(b, u, '空元之烙·击败', 37004, 2089, (), restored or healed)


def action_end(b, u, v):
    """Resolve pending verses and summoned allies after the owner's action."""
    if (b.rules_version < 5 or not u.trial_only or not u.hp
            or b.front(u.side) is not u or b.enemy(u) is not v):
        return
    if u.uid == 4586:
        eid = u.temp.pop('待诵诗', 0)
        sid = owners.POEMS.get(eid)
        # An earlier slot effect can already have defeated the target.
        if not v.hp or sid not in u.skills:
            return
        plan = _plan(sid, b.rules_version)
        if (eid, ()) in (plan.invalid if eid == 2086 else plan.hits):
            changed = owners.perform_poem(b, u, v, eid)
            _source_record(b, u, '空元之诗·行动结束', sid, eid, (), changed)
        return
    # Glossary 426. One packet per summoned ally.
    if (u.uid != 4861 or not v.hp or 29242 not in u.skills
            or (2392, ()) not in _plan(29242, b.rules_version).hits):
        return
    count = u.memory['虚之彩']
    if type(count) is not int or count <= 0:
        return
    loss = 0
    for _ in range(count):
        if not u.hp or not v.hp:
            break
        loss += b.damage(u, v, 200, '真实', reason='虚之彩')
    if b.ledger is not None:
        b.ledger.rule(b, u, '试验·虚之彩', bool(loss), source_skill=29242,
                      seerapi=[dict(effect_id=2392, args=[])])


def leave(b, u, v, *, reason):
    # A forced departure is not a voluntary switch. Provisionally suspend
    # the summon until its owner is active again, without resetting team colors.
    if (b.rules_version >= 5 and u.trial_only and u.uid == 4861 and b.front(u.side) is u
            and reason in ('主动', '阵亡', '献祭') and u.memory.pop('虚之彩', 0)):
        b.note(u, '虚之彩消失')


def _hit_penalty(b, u, v, eid, a):
    if eid == 1776:
        if not b.steal(u, v):
            return False
        v.give('攻击失效', a[0], missed_window=v.acted)
    elif eid == 2145:
        statuses = tuple((name, stop-u.turn) for name, stop in u.status.items() if stop > u.turn)
        if not statuses or not b.cleanse(u):
            return False
        # Immunity and reflection still apply. The seal depends on removal,
        # not on the success of the subsequent application to the opponent.
        for name, turns in statuses:
            b.inflict(u, v, name, turns=turns)
        v.give('技能命中失效', a[0], missed_window=v.acted)
    elif eid == 2228:
        v.give('固定百分比输出降低', a[0], a[1]/100, missed_window=v.acted)
    elif eid == 2348:
        # Unlike 972's "when moving", compare current HP after 945's heal.
        if u.hp <= v.hp:
            return False
        v.give('威怯', 3, later=v.acted, removable=False)
    return True


def _cast_effect(b, c, eid, a):
    u, v = c.user, c.target
    if eid == 2506 and b.rules_version >= 6:
        return ember.remove_fire(b, u)
    if eid == 2637 and b.rules_version >= 6:
        if not v.hp or u.uid != 3994:
            return False
        layers = v.memory['鸣銮之罚'] + a[0]
        v.memory['鸣銮之罚'] = min(3, layers)
        if layers > 3:
            u.give('彻霄穿免攻', a[1], later=True)
        return True
    if eid == 2600 and b.rules_version >= 6:
        return poluo.mark(b, u, v)
    if eid in _HIT_PENALTIES_5:
        return _hit_penalty(b, u, v, eid, a)
    if eid in owners.SIGIL_HITS:
        return owners.sigil_hit(b, c, eid, a)
    if eid in owners.PAGE_HITS or eid in owners.PAGE_DAMAGE:
        return owners.page_hit(b, c, eid, a)
    if eid in owners.SONG_HITS:
        return owners.song_hit(b, c, eid, a)
    if eid in owners.BLADE_HITS:
        return owners.blade_hit(b, c, eid, a)
    if eid in owners.WATER_HITS:
        return owners.water_hit(b, c, eid, a)
    if eid == 2316:
        # Same conditional immunity as 38484. The engine checks either
        # side's lowered stages at the opponent's attack, not when granted.
        u.give('五圣', a[0], later=v.acted)
        return True
    if eid == 2327:
        # 38074 uses the same timing but its own divisor and status. Test
        # any positive stage before the following 978 can steal it.
        if not v.up or not v.hp:
            return False
        loss = b.drain(u, v, v.maxhp//a[0])
        bleed = u.hp < u.maxhp and v.hp and b.inflict(u, v, status_name(a[1]))
        return bool(loss or bleed)
    if eid == 2355:
        # The same attack may already have scheduled 2068 for this turn.
        u.give('对手消回合附异常', a[0], c.id)
        return True
    if eid == 2059:
        u.charges['免异常吸取'] = a[0]
        u.charges['免异常吸取来源'] = c.id
        return True
    if eid == 1808:
        return b.purge(v) if any(effect.removable for effect in v.effects.values()) else False
    if eid == 2391:
        return _paint(b, u, *a)
    if eid == 2392:
        if not u.hp or b.party[u.side].get('幕记录', 0) & _PRIMARY != _PRIMARY:
            return False
        u.memory['虚之彩'] += 1
        b.note(u, f'召唤虚之彩，场上共{u.memory["虚之彩"]}只')
        return True
    if eid in _RETIRE_5:
        return b.sacrifice_with_effect(u, eid, *a)
    if eid == 2255:
        if not v.hp or v is not b.enemy(u):
            return False
        element = combat()['elements'][str(a[0])]
        present = element in parts(v.element)
        changed = b.override_element(v, element)
        if present:
            v.charges['技能无效'] = max(v.charges['技能无效'], 1)
        return changed or present
    if eid == 972:
        return getattr(c, '_trial_972_low', False) and b.grant_attack_immunity(u, a[0])
    if eid == 456:
        if not 0 < v.hp < a[0]:
            return False
        b.ko(u, v, instant=True)
        return True
    if eid == 921:
        if not getattr(c, '_trial_921_failed', False):
            return False
        v.give('封属', a[2], missed_window=v.acted)
        return True
    if eid == 1655:
        u.give(_AFTER_KEYS[eid], a[0], c.id)
        return True
    if eid == 1909:
        repeat = u.hp*100 > u.maxhp*a[1]
        if repeat:
            u.give(_AFTER_KEYS[eid], 1, c.id, removable=False)
        return _assign_hp(b, u, a[0]) or repeat
    if eid == 2068:
        if not _applied(b, u, v, status_name(a[1]), a[0]/100):
            u.give(_AFTER_KEYS[eid], 1, c.id, removable=False)
        return True
    if eid == 886:
        return b.grant_next_ignore_defense(u, *a)
    if eid == 883:
        return b.reduce_next_entry_hp(v, *a)
    if eid == 816:
        return b.grant_attack_reflect(u, *a)
    if eid == 1709:
        # The hit deals damage now. The final KO verdict can change after
        # revivals, so carry only this clause's actual HP loss to that phase.
        loss = b.damage(u, v, v.maxhp//a[0], '百分比')
        c._trial_1709_loss = loss
        return loss
    if eid == 22:
        # Like 470, the duration uses the zero-based skill_effect_param/18.
        return b.inflict(u, v, '疲惫', a[1]+1, chance=a[0]/100)
    if eid == 405 and c.first:
        return b.damage(u, v, a[0], '固定')
    if eid == 448:
        # 迷梦 expires independently of this marker. Check the hit now,
        # before the engine resets the attack restriction at end of use.
        if u.temp['限制攻效']:
            return False
        u.give(_END_MARKERS[eid], a[0], c.id)
        return True
    if eid == 626:
        return b.change(u, a[1], b.rng.sample(STAGES, a[0]))
    if eid == 723 and not c.first:
        v.give('降先制', *a, later=True)
        return True
    if eid == 963 and u.up:
        return b.drain(u, v, v.maxhp//a[0])
    if eid == 1066 and c.damage < a[0]:
        return b.damage(u, v, a[1]+(a[2] if c.first else 0), '固定')
    if eid == 1209:
        steps = sum(sum(b.clear_stages(p, positive).values())
                    for p in (u, v) for positive in (True, False))
        return steps and b.damage(u, v, steps*a[0], '固定')
    if eid in (1305, 2245):
        # Same fallen-slot convention as 29107. A removed teammate is neither
        # living nor eligible to contribute a defeat.
        fallen = b.fallen(u.side)
        if eid == 1305:
            gained = b.heal(u, _living(b, u.side)*a[0])
            return (fallen and b.damage(u, v, fallen*a[1], '固定')) or gained
        u.shield += fallen*a[0]
        u.cover += fallen*a[1]
        return fallen
    if eid == 1327 and c.damage < a[0]:
        loss = b.drain(u, v, v.maxhp//a[1])
        u.shield += loss
        return loss
    if eid in (1414, 1688):
        # Clear both sides before testing for a reward. A single successful
        # removal suffices. 1414 must leave all stages intact.
        changed = False
        for unit in (u, v):
            if eid == 1688:
                changed |= bool(b.clear_stages(unit))
            changed |= b.purge(unit)
        if changed:
            if eid == 1414:
                b.inflict(u, u, status_name(a[0]))
                b.inflict(u, v, status_name(a[0]))
            else:
                b.drain(u, v, v.maxhp//a[0])
                b.inflict(u, v, status_name(a[2]), chance=a[1]/100)
        return changed
    if eid == 1450:
        double = any(pp < a[1] for pp in v.pp.values())
        return b.drain(u, v, a[0]*(2 if double else 1), '固定')
    if eid == 1451:
        if u.hp > v.hp:
            u.shield += a[0]
            return True
        return u.hp < v.hp and b.heal(u, u.maxhp//a[1])
    if eid == 1490 and effectiveness(v.element, u.element) > 1:
        if not _applied(b, u, v, status_name(a[1]), a[0]/100):
            v.give('属性命中失效', a[2], missed_window=v.acted)
        return True
    if eid == 1530 and effectiveness(v.element, u.element) > 1:
        return b.damage(u, v, a[0], '真实')
    if eid == 1669:
        double = b.chance(_living(b, u.side)*a[1]/100)
        return b.change(u, a[0]*(2 if double else 1))
    if eid == 1799 and not c.first:
        if not _applied(b, u, v, status_name(a[1]), a[0]/100):
            v.charges['封攻'] = a[2]
        return True
    if eid == 2096:
        applied = _applied(b, u, v, status_name(a[1]), a[0]/100)
        if not applied or matches_status(b, v, status_name(a[2])):
            # Glossary 318 invalidates the attack, including its on-hit effects.
            u.give('免攻', a[3], missed_window=v.acted)
        return True
    if eid == 2098:
        bonus = a[3] if u.temp['本招先制'] > a[2] else a[1]
        u.give('先制', a[0], bonus, later=True)
        return True
    if eid == 2274:
        restored = b.pp(u, 99)
        if restored:
            b.drain(u, v, restored*a[0], '固定')
        return restored
    if eid == 547:
        name = status_name(a[0])
        own = b.inflict(u, u, name, a[1])
        return b.inflict(u, v, name, a[1]) or own
    if (eid == 200 and v.up) or (eid == 553 and c.crit):
        return b.inflict(u, v, status_name(a[1]), chance=a[0]/100)
    if eid == 857:
        chance, amount = a[2:] if c.first else a[:2]
        return b.chance(chance/100) and b.change(v, -amount)
    if eid == 894:
        return b.drain(u, v, a[0]*(2 if u.hp < v.hp else 1), '固定')
    if eid == 935 and u.hp > v.hp:
        return b.inflict(u, v, status_name(a[0]))
    if eid == 989 and c.damage < a[0]:
        return b.damage(u, v, a[1]*(2 if u.hp < v.hp else 1), '固定')
    if eid == 1211:
        changes = [b.clear_stages(p, positive) for p in (u, v) for positive in (True, False)]
        if any(changes):
            u.shield += a[0]
            return True
    if eid == 1447 and u.hp*a[0] > u.maxhp:
        return b.inflict(u, v, status_name(a[2]), chance=a[1]/100)
    if eid == 1773:
        steps = sum(-n for p in (u, v) for n in p.stages.values() if n < 0)
        return steps and b.damage(u, v, a[0]*steps, '固定')
    if eid == 1852:
        return b.clear_stages(u) if u.up else b.change(u, a[0])
    if eid == 1878:
        if any(effect.removable for effect in v.effects.values()):
            return b.purge(v)
        return b.drain(u, v, v.maxhp//a[0])
    if eid == 1880:
        if not v.up:
            u.give('先制', *a[2:], later=True)
        elif b.steal(u, v):
            u.give('增伤', a[0], a[1]/100, later=True)
        else:
            return False
        return True
    if eid == 2117:
        return b.convert_status(v, status_name(a[1]), (status_name(a[0]),))
    if eid == 2627:
        steps = sum(n for n in v.stages.values() if n > 0)
        return steps and b.damage(u, v, v.maxhp*min(a[0]*steps, a[1])//100, '百分比')
    if eid in (1, 101):
        return b.heal(u, c.damage//2 if eid == 1 else c.damage*a[0]//100)
    if eid == 475 and c.damage < a[0]:
        u.give('必暴', a[1], later=True)
        return True
    if eid == 499 and not c.first:
        u.give('先制', 1, a[0], later=True)
        return True
    if eid == 821:
        u.give('锁回合', a[0]+int(not c.first))
        return True
    if eid == 1082 and c.damage < a[0]:
        return b.damage(u, v, u.maxhp*a[1]//100, '百分比')
    if eid == 1083 and not c.first:
        return b.purge(v)
    if eid == 1106 and c.damage > a[0]:
        return b.inflict(u, v, status_name(a[2]), chance=a[1]/100)
    if eid == 1120 and c.damage < a[0]:
        u.shield += a[1]
        return True
    if eid == 1214 and v.status:
        return b.drain(u, v, a[0], '固定')
    if eid == 1249:
        amount = c.damage*a[0]//100
        gain = b.heal(u, amount)
        if b.rules_version >= 12:
            amount = gain
        damage = b.damage(u, v, amount, '百分比') if v.status and (amount or b.rules_version < 12) else 0
        return gain or damage
    if eid == 1613 and not u.up:
        return b.drain(u, v, a[0]+(a[1] if c.first else 0), '固定')
    if eid == 2619 and not c.crit:
        return b.heal(u, u.maxhp//a[0])
    if (eid == 1258 and c.damage > a[0]) or (eid == 1355 and c.crit):
        u.charges['免异常'] = a[-1]
        return True
    if eid == 1283:
        return b.change(u, a[0]*(2 if c.first else 1))
    if c.first:
        if eid == 52:
            v.give('技能无效', a[0])
        elif eid == 700:
            return b.pp(v, -a[0])
        elif eid == 792:
            v.give('封攻', 1)
        elif eid == 877:
            return b.change(u, a[0])
        elif eid == 1284:
            v.give('封属', a[0])
        else:
            return False
        return True
    return False


def momo_move():
    """Glossary 297. Return the existing immutable 13749 without changing a slot."""
    return skill(4808, 13749, experimental=True)


def momo_hit(b, c):
    """Resolve 450 once for a transformed move, including on a standard user."""
    u, v = c.user, c.target
    if (b.rules_version < 5 or not b.experimental or c.move != momo_move()
            or not u.hp or c.bonus or c.invalid or c.missed or (c.hit_muted and not c.bypass)
            or u is not b.front(u.side) or v is not b.enemy(u) or u.entries != c.user_entry
            or v.entries != getattr(c, 'target_entry', v.entries) or getattr(c, '_trial_momo_hit', False)
            or references()['skills'].get('13749') != [[450, [88, 331]]]
            or trigger_tag(450) != 'iconHit' or covered(13749, rules_version=b.rules_version) != (True,)):
        return False
    # Reuse its ordinary hit clause, which rolls once, applies skill healing
    # restrictions and records rolled and recovered amounts independently.
    c._trial_momo_hit = True
    hit(b, c)
    return True


def hit(b, c):
    """Never dispatch missing rows to a species hook or assume a fallback."""
    if (c.invalid or c.missed or c.hit_muted) and not c.bypass:
        return
    plan = _plan(c.id, b.rules_version)
    # Status moves skip prepare(). In 29149, 945 can restore HP before 972.
    if not c.move.attack:
        _capture_hp(c, plan)
    if b.rules_version >= 4 and any(isinstance(row, tuple) and row[0] in (1040, 2351)
                                   for row in plan.verdict):
        # The engine resets 限制攻效 after use. 迷梦 may also change before
        # the verdict, so remember this cast's restriction, not the later one.
        c.user.temp['试验判定攻效受限'] = c.id if c.user.temp['限制攻效'] else 0
    for effect in plan.hits:
        if isinstance(effect, _Extra):
            effect.run(b, c, '试验·命中')
        elif isinstance(effect, fx.Effect):
            fx.run(b, c.user, c.target, '试验·命中', (effect,))
        else:
            eid, a = effect
            _record(b, c, '试验·命中', eid, a, _cast_effect(b, c, eid, a))


def _on_invalid(b, c, eid, args):
    u, v = c.user, c.target
    if eid == 1794:
        b.heal(u, u.maxhp//args[0])
        u.charges['减半'] = args[1]  # Only the reviewed 50% shape can use this charge.
    elif eid == 2086:
        if b.rules_version >= 5:
            return owners.queue_poem(b, c, eid)
        return owners.stain(b, u, v)
    elif eid == 2280:
        v.give('禁换', 1, later=True)
    elif eid == 2593:
        purged = b.purge(v)
        return b.inflict(u, v, '石化') or purged
    elif eid == 1803:
        high = u.hp*2 > u.maxhp
        b.heal(u, u.maxhp*(2 if u.low else 1)//3)
        v.give('属性命中失效', 2+int(high), missed_window=v.acted)
    elif eid == 2269:
        b.purge(v)
        u.charges['免攻'] = 1
    return True


def _recurring(b, c, eid, a):
    u, v = c.user, c.target
    if eid == 2093:
        if not v.hp:
            return False
        amount = v.maxhp*(2 if u.hp*a[2] < u.maxhp else 1)//a[1]
        before = v.hp
        b.drain(u, v, amount)
        if v.hp >= before:  # 吸取后体力未减少 includes an immediate revival.
            # skill_effect_param/23 [100] is the same recipient-side rate
            # as 761, independent of the user's own immunity to healing.
            v.give('受疗降低', a[3], a[4], missed_window=v.acted)
        return True
    if eid == 1067:
        if u.hp*a[2] < u.maxhp:
            return b.drain(u, v, v.maxhp//a[3])
        return b.heal(u, u.maxhp//a[1])
    if eid == 1154:
        amount = a[1]*(2 if u.hp < v.hp else 1)
        if a[2] == 1:
            return b.damage(u, v, v.maxhp*amount//100, '百分比')
        return b.damage(u, v, amount, '固定')
    if eid == 470:
        if not c.move.attack or ((c.invalid or c.missed or c.hit_muted) and not c.bypass):
            return False
        return b.inflict(u, v, status_name(a[2]), chance=a[1]/100)
    if eid == 1255:
        return (_applied(b, u, v, status_name(a[2]), a[1]/100)
                or b.damage(u, v, v.maxhp//a[3], '百分比'))
    if eid == 2320:
        if not b.change(v, *stage_change(a[1:-1])):
            v.give('封攻', a[-1], later=True)
        return True
    if eid == 2076 and v.hp:
        # As on 28809, a blocked heal is not a failed drain.
        amount = v.maxhp*(2 if u.hp*a[2] < u.maxhp else 1)//a[1]
        return b.drain(u, v, amount) or sum(
            b.heal(p, a[3]) for p in b.teams[u.side] if p is not u and p.hp)
    return False


def used(b, c):
    """Recurring effects owned by trial kits. Shared markers remain in after_use."""
    u, v = c.user, c.target
    if not u.hp:
        return
    if c.invalid:
        for entry in _plan(c.id, b.rules_version).invalid:
            if isinstance(entry, _Extra):
                entry.run(b, c, '试验·技能无效')
                continue
            eid, args = entry
            _record(b, c, '试验·技能无效', eid, args, _on_invalid(b, c, eid, args))
    if (u.uid == 4853 and c.id in u.skills and not c.bonus and u.entries == c.user_entry
            and v.entries == getattr(c, 'target_entry', v.entries)):
        _equipped_song(b, u, v, 2372)
    if b.rules_version >= 2:
        trial_souls.after_attack(b, c)
    if b.rules_version >= 4:
        markers = _MARKERS if b.rules_version >= 5 else _MARKERS_4
        for eid, key in markers.items():
            sid = u.value(key)
            if sid in u.skills and u.hp:
                for code, args in _plan(sid, b.rules_version).pulses:
                    if code == eid:
                        _record(b, c, '试验·'+key, eid, args, _recurring(b, c, eid, args))
    for eid, (key, _) in _PULSES.items():
        sid = u.value(key)
        if not sid:
            continue
        args = next((a for code, a in _plan(sid, b.rules_version).pulses if code == eid), None)
        if args is None:
            continue
        if eid == 677:
            result = b.steal(u, v)
        elif eid == 924 and (not c.move.attack or ((c.invalid or c.missed or c.hit_muted) and not c.bypass)):
            result = False
        elif eid in (597, 924):
            result = b.drain(u, v, v.maxhp//args[1])
        elif eid == 717:
            # As in 卫岳's 流水无情, only recovery doubles, after mitigation.
            low = u.hp*args[2] < u.maxhp
            result = b.damage(u, v, v.maxhp//args[1], '百分比')
            b.heal(u, result*(2 if low else 1))
        elif eid in (1531, 1674, 1892):
            # "未受到" checks the result of this damage, including full cover.
            # Unlike 1647 it is not an immunity check. True damage never heals.
            if eid == 1531:
                result = b.damage(u, v, args[1], '固定')
                fallback = args[1]
            elif eid == 1674:
                result = b.drain(u, v, v.maxhp//args[1])
                fallback = args[2]
            else:
                n = args[1]*(2 if u.hp*args[2] < u.maxhp else 1)
                result = b.drain(u, v, n, '固定')
                fallback = args[3]
            if not result and u.hp and v.hp:
                result = b.damage(u, v, fallback, '真实')
        elif eid == 1695 and u.hp == u.maxhp:
            result = b.damage(u, v, u.maxhp//args[2], '百分比')
        elif eid == 1647:
            if b.immune(v, '百分比'):
                result = b.damage(u, v, args[3], '真实')
            else:
                n = v.maxhp*(2 if u.hp*args[2] < u.maxhp else 1)//args[1]
                result = b.drain(u, v, n)
        else:
            double = eid in (707, 1065) and u.hp*args[2] < u.maxhp
            n = u.maxhp*(2 if double else 1)//args[1]
            result = b.heal_with_damage(u, v, n) if eid in (532, 1065, 1695) else b.heal(u, n)
        _record(b, c, '试验·'+key, eid, args, result)
