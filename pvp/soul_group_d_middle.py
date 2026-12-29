"""Rule 5 trial soul callbacks. The five [1, 0] arrays are opaque.

Values below come from the descriptions and glossaries in SeerAPI 4c7b35c4.
The caller verifies owner, EID and the complete argument tuple.
"""
from .soul_group_d_team import party_members

MARKS = {
    2009: (4800, 2436, (1, 0),
           '已核队友的英雄之耀加双防与速度，登场附武诛，在场双方登场砥砺、亮节回气或赋予威怯；'
           '穿免攻、无视盾承伤，无武诛时忽略正双防；武诛施加与移除、层数与盾罩增伤、高低血线及降先制',
           '层数依赖开局通知，动态特性分类与体力面板、后排常驻、亮节禁低概率异常、武诛等级投影和离场后效果'),
    2033: (4840, 2454, (1, 0),
           '攻击增减伤与阶段末回血各15%，任一方有PP≤1则翻倍并免异常；'
           '回合初未全强则全属性+1且阶段末回1PP，全强则锁强化、攻击时消回合并吸强',
           '低PP免异常和消回合吸强依赖免疫查询与用招前通知，两次取样之间的PP变动和同名减伤叠加待核'),
    2038: (4853, 2456, (1, 0),
           '对手有曝时登场回满体力与PP并弹控，回合初每句唱词减伤15%，'
           '眷颂计句，持有唱词的时点与条件成对成立时共享全部份数；行动末满四句消耗、按种类附远古光伤害、重复句回后排体力、附曝或得第四招唱词',
           '永沐与余晖需队伍通知，主动切换、异句共享顺序、属性伤害分段、曝的抗性与阵亡限制及同名效果叠加'),
    2046: (4861, 2468, (1, 0),
           '开局建白幕并按首招颜色染幕，登场补对方白幕，任一方变色时在场涂蝶回合结束后回复1/3体力与各招1PP',
           '后排开幕依赖开局通知，各幕的全队登场效果未接'),
    2097: (4911, 2516, (1, 0),
           '回合初体力较高则全属性+1并回4PP，较低则当回合全技能先制+1且无视对手正防御等级，'
           '己方仅自身存活时受致死伤害扣170速度保留1体力',
           '末位保命依赖盾后扣血前通知，骑士决斗、落败、速度扣减与临时面板交互'),
}

# Each of the four matching moves has one zero-argument inherent clause.
# 38173 (2378) obtains a random verse. It has no matching verse of its own.
_VERSES = {38171: 2372, 29215: 2373, 29216: 2374, 38172: 2375}
# 2391 uses skill_effect_param/30 (side), /31 (colour). Only these three
# legal move names contain a colour. 色孽 changes the foe's field on hit.
_DYES = {38226: 4, 38227: 3, 38228: 2}

# 2009 examines the equipped trait, not move effects. Pinned soulmark rows
# with an explicit <=50% infliction: 冰封, 石化, 冰封, 诅咒. Dynamic chances
# (718, 2146), reflection (841), and conditional summoning (1260/548) are
# unresolved. Never assume an unknown soul contributes a positive layer.
_LOW_CHANCE = frozenset((817, 1389, 1718, 1834))
_NO_LOW_CHANCE = frozenset((
    128, 372, 395, 396, 410, 560, 574, 622, 638, 694, 707, 722, 728, 740,
    748, 752, 753, 782, 804, 821, 828, 832, 847, 849, 879, 881, 909, 928,
    959, 968, 987, 999, 1014, 1016, 1017, 1030, 1061, 1120, 1155, 1165, 1203, 1204,
    1209, 1218, 1241, 1246, 1253, 1356, 1357, 1409, 1410, 1438, 1474, 1482, 1499, 1509,
    1555, 1569, 1578, 1579, 1583, 1588, 1601, 1620, 1638, 1639, 1678, 1690, 1716, 1723,
    1724, 1727, 1730, 1735, 1736, 1745, 1756, 1764, 1791, 1805, 1806, 1810, 1824, 1825,
    1829, 1839, 1841, 1844, 1845, 1847, 1848, 1849, 1862, 1878, 1879, 1898, 1901, 1905,
    1914, 1919, 1930, 1932, 1940, 1953, 1959, 1966, 1967, 1971, 1972, 1973, 1985, 1987,
    1992, 1999, 2005, 2028, 2033, 2038, 2046, 2051, 2052, 2059, 2072, 2079, 2080, 2085,
    2089, 2090, 2093, 2097, 2098, 2101, 2105, 2117, 2121, 2125, 2128, 2139, 2141, 2144,
    2147, 2149, 2150, 2162, 2172, 2176,
))



# Rule 11 extends the reviewed SeerAPI table. An empty soul slot cannot
# inflict an anomaly. Conditional chance, reflection, multiple rolls and
# alternate marks are classified only when their behavior is explicit.
_LOW_CHANCE_11 = _LOW_CHANCE | frozenset((750, 885, 1081, 1091, 1113, 1733, 1867, 1936, 1952, 2173))
_NO_LOW_CHANCE_11 = _NO_LOW_CHANCE | frozenset((
    None,
    393, 697, 744, 777, 796, 836, 856, 871, 875, 912, 921, 951, 969, 976, 1067, 1149, 1229,
    1258, 1340, 1394, 1427, 1433, 1436, 1458, 1547, 1553, 1564, 1570, 1577, 1580, 1581, 1597,
    1598, 1600, 1605, 1606, 1612, 1626, 1645, 1660, 1664, 1668, 1685, 1710, 1711, 1713, 1717,
    1719, 1720, 1722, 1725, 1729, 1738, 1747, 1751, 1761, 1763, 1769, 1781, 1783, 1809, 1816,
    1819, 1826, 1833, 1836, 1838, 1842, 1846, 1851, 1860, 1863, 1864, 1873, 1881, 1886, 1895,
    1904, 1912, 1939, 1948, 1951, 1954, 2006, 2008, 2018, 2019, 2024, 2030, 2050, 2055, 2058,
    2062, 2084, 2099, 2103, 2108, 2110, 2120, 2127, 2145, 2153, 2161, 2168, 2169, 2170, 2175,
))

# 2009 checks the equipped soul, not the catalogue's control tag. Each of
# these three alternate marks has a fixed 50% roll (1045 also has a separate
# escalating roll, but the post-KO fear of the incoming foe is fixed).
_LOW_CHANCE_14 = _LOW_CHANCE_11 | frozenset((1045, 1073, 1376))
_NO_LOW_CHANCE_14 = _NO_LOW_CHANCE_11 | frozenset((
    # No status application. Transformation (1586) is distinct per glossary 310.
    709, 886, 917, 956, 993, 1197, 1245, 1408, 1559, 1586, 2074,
    # 100%, 70%, 100%, 100%, respectively. Other percentages modify damage, etc.
    819, 1466, 1558, 1739,
    # Once conditions are met there is no probability roll (328, 337).
    497, 920, 1797, 2100,
    # 864 shares EID 1151 with 912. Both descriptions specify >50% for 焚烬
    # (60% and 70% respectively). The 40% roll affects attack damage.
    864,
    # Glossaries 328/337 separate selection from the status roll. The fear
    # option is 60%. Each blade's own status chance is 100% (482/483).
    984, 1859,
    # Like 1816, 1043 reflects without rolling for a second attachment (409).
    1043,
))
# HP-dependent 1257, PP-dependent 1920 and self-only 2133 await verification.


def hero_groups(rules_version):
    """Return reviewed marks with and without a low-probability status roll."""
    if rules_version >= 14:
        return _LOW_CHANCE_14, _NO_LOW_CHANCE_14
    if rules_version >= 11:
        return _LOW_CHANCE_11, _NO_LOW_CHANCE_11
    return _LOW_CHANCE, _NO_LOW_CHANCE


def _active(b, u):
    return b.rules_version >= 5 and b.experimental and u.trial_only and u.hp > 0 and b.front(u.side) is u


def _current(b, c, u, v):
    return (not c.bonus and c.user is u and c.target is v and u.hp and v.hp
            and u is b.front(u.side) and v is b.enemy(u)
            and u.entries == c.user_entry and v.entries == c.target_entry)


def _note(b, u, label):
    b.note(u, f'试验 · 魂印 {u.soul} 部分接入 · {label}')
    if b.ledger is not None:
        b.ledger.rule(b, u, '试验·魂印·'+label, True, soul=u.soul,
                      eid=u.soul_eid, args=list(MARKS[u.soul][2]))


def _set_curtain(b, side, colour):
    party = b.party[side]
    if party.get('幕') and party['幕'] != colour:
        party['幕变化回合'] = b.turn
    party['幕'] = colour
    party['幕记录'] = party.get('幕记录', 0) | (1 << colour)


def _open_curtain(b, u):
    if b.party[u.side].get('幕'):
        return
    _set_curtain(b, u.side, 1)
    dye = _DYES.get(next(iter(u.skills)))
    if dye:
        _set_curtain(b, u.side, dye)


def initialize(b, u, v):
    # Battle.initialize runs for every roster member before either lead enters.
    if (b.rules_version < 5 or not b.experimental or not u.trial_only or b.turn != 1
            or u.entries or not u.hp or u not in b.teams[u.side]):
        return
    if u.soul == 2009 and '英雄之耀' not in u.memory:
        others = [p.soul for p in party_members(b, u.side) if p is not u]
        low, clear = hero_groups(b.rules_version)
        if any(mark not in low and mark not in clear for mark in others):
            b.note(u, '试验 · 队友特性分类待核，跳过英雄之耀')
            return
        layers = max(0, min(5, sum(-1 if mark in low else 1 for mark in others)))
        u.memory['英雄之耀'] = layers
        gain = abs(u.base['atk'] - u.base['spa']) * 15 * layers // 100
        for stat in ('def', 'spd', 'spe'):
            u.base[stat] += gain
        # 299. The HP gain is an opening stat change, not a heal on entry.
        if b.rules_version >= 7 and gain:
            b.adjust_hp_stat(u, gain, '英雄之耀')
        if layers:
            stats = '体力及上限、双防和速度' if b.rules_version >= 7 else '双防和速度'
            _note(b, u, f'英雄之耀 {layers} 层 · {stats} +{gain}')
    elif u.soul == 2046:
        _open_curtain(b, u)


def _temper(b, u, entrant):
    # 300–302. Multiple notifications or mirrored 4800s must not turn the
    # same successful entry into a failed duplicate application.
    if not entrant.hp or not entrant.entries or entrant.charges['无极砥砺']:
        return
    entrant.charges['无极砥砺'] = 1
    applied = b.inflict(u, entrant, '砥砺', 1) and '砥砺' in entrant.status
    entrant.give('亮节' if applied else '威怯', 3, removable=False)


def _mark_wuzhu(u, v):
    turns = u.memory['英雄之耀']
    if turns > 0 and v.hp:
        v.give('武诛', turns, removable=False)


def _attack_wuzhu(c):
    if not hasattr(c, '_wuzhu_turns'):
        v = c.target
        c._wuzhu_turns = v.effects['武诛'].stop - v.turn if v.value('武诛') else 0
        if c._wuzhu_turns:
            c.user.temp['增伤'] += .20 * c._wuzhu_turns
    return c._wuzhu_turns


def _reduction(u, percent):
    # A timed skill reduction is a separate effect. Unit.give would replace
    # its amount, clock and purge policy when the two share a key.
    if percent and '减伤' not in u.effects:
        u.give('减伤', 1, percent/100, removable=False)


def _xingli_reduction(u, v):
    # Same ordinary reduction pool as skills. Only refresh the exact one-turn
    # passive that we own; preserve longer, removable or deferred skill effects.
    old = u.effects.get('减伤')
    if old and (old.removable or old.start != u.turn or old.stop != u.turn + 1
                or old.value != u.value('星礼减伤')):
        return
    ratio = _xingli_percent(u, v) / 100
    u.give('星礼减伤', 1, ratio, removable=False)
    u.give('减伤', 1, ratio, removable=False)


def immune(b, u, v, kind):
    return bool(u.soul == 2033 and kind == '异常' and _active(b, u)
                and v is b.enemy(u) and _xingli_percent(u, v) == 30)


def before_hp_loss(b, u, v, kind, amount, c):
    # 2516. Final damage after shields/conversion, never costs or HP setting.
    if (u.soul != 2097 or not _active(b, u) or kind not in ('攻击', '固定', '百分比', '属性', '真实')
            or amount < u.hp or u.base['spe'] <= 0 or u.memory['末位保命失效']
            or any(p is not u and p.hp for p in party_members(b, u.side))):
        return
    u.base['spe'] = max(0, u.base['spe'] - 170)
    if not u.base['spe']:
        u.memory['末位保命失效'] = 1
    _note(b, u, f'末位保命 · 剩余速度 {u.base["spe"]}')
    return u.hp - 1


def enter(b, u, v):
    if not _active(b, u):
        return
    if u.soul == 2009:
        # 560. The guard check precedes prepare. Reserve one extra charge
        # for move_rules.pierces and restore only that charge on use.
        if not u.charges['无极穿免']:
            u.charges['穿免攻'] += 1
            u.charges['无极穿免'] = 1
        _temper(b, u, u)
        _mark_wuzhu(u, v)
    elif u.soul == 2033:
        _xingli_reduction(u, v)
    elif u.soul == 2038 and v.hp and v.memory['曝']:
        b.heal(u, u.maxhp, skill=False)
        b.pp(u, 99)
        u.give('弹控', 1, removable=False)
        _note(b, u, '朝曦')
    elif u.soul == 2046:
        # Fallback for initial leads on engines without the roster callback.
        if u.slot == 0 and u.turn == 1 and u.entries == 1:
            _open_curtain(b, u)
        if not b.party[v.side].get('幕'):
            _set_curtain(b, v.side, 1)


def start(b, u, v):
    if not _active(b, u):
        return
    if u.soul == 2009:
        if v.hp and v.value('武诛') and '降先制' not in v.effects:
            v.give('降先制', 1, 2, removable=False)
    elif u.soul == 2033:
        _xingli_reduction(u, v)
        # 315 includes accuracy. Decide which branch to keep before +1.
        if u.up == len(u.stages):
            u.give('锁强化', 1, removable=False)
            u.give('星礼全强', 1, removable=False)
        else:
            b.change(u, 1)
            u.give('星礼回气', 1, removable=False)
    elif u.soul == 2038:
        u.temp['回合初唱词'] = u.memory['唱词']
        _reduction(u, 15*u.memory['唱词'])
    elif u.soul == 2097 and v.hp:
        if u.hp > v.hp:
            b.change(u, 1)
            b.pp(u, 4)
        elif u.hp < v.hp:
            u.give('骑士先制', 1, removable=False)
            u.give('无视强化', 1, removable=False)


def priority_bonus(b, u, mid):
    if u.soul == 2097 and _active(b, u) and mid in u.skills:
        return u.value('骑士先制')
    return 0


def _xingli_percent(u, v):
    return 30 if any(pp <= 1 for p in (u, v) for pp in p.pp.values()) else 15


def _held_verses(u):
    # sign/142 allows repetitions. Equipped clauses never add to this snapshot.
    total = u.memory['唱词']
    if type(total) is not int or total <= 0:
        return {}
    counts = {eid: u.memory[f'唱词{eid}'] for eid in _VERSES.values()}
    if any(type(n) is not int or n < 0 for n in counts.values()) or sum(counts.values()) != total:
        return {}
    return counts


def _play_verses(b, u, v, trigger):
    # 309. Require the held trigger's own (phase, condition) pair. Resolve one
    # frozen set in EID order, including duplicates, never once per copy of the
    # trigger. Independent equipped clauses are handled by the skill module.
    counts = _held_verses(u)
    if not counts.get(trigger):
        return
    if n := counts[2372]:
        b.change(u, n)
    if n := counts[2373]:
        b.pp(u, n)
    if n := counts[2374]:
        v.give('唱词降先制', 1, n, later=True)
    if n := counts[2375]:
        b.heal(u, (u.maxhp // 6) * n, skill=False)
    _note(b, u, f'唱词 {trigger} 触发 · 结算 {sum(counts.values())} 句')


def _grant_verse(b, u, verse, source):
    u.memory['唱词'] += 1
    u.memory[f'唱词{verse}'] += 1
    u.memory[f'唱词曾获{verse}'] = 1
    u.temp['本回合获得唱词'] += 1
    _note(b, u, f'{source} · 获得唱词 {verse}')


def on_attack(b, u, v, c):
    # 2374 requires real attack damage. A blocked hit does not count.
    if (u.soul != 2038 or not _active(b, u) or not _current(b, c, v, u)
            or not c.move.attack or c.invalid or c.missed or c.damage <= 0 or not v.up):
        return
    _play_verses(b, u, v, 2374)


def purged(b, u, v, removed):
    # The event reports only purged, already-active removable effects.
    if (u.soul != 2038 or not removed or not _active(b, u) or v is not b.enemy(u)
            or not v.hp or not any(e.removable and e.start <= v.turn < e.stop
                                   for e in v.effects.values())):
        return
    _play_verses(b, u, v, 2375)


def action_end(b, u, v):
    # 308/331. This is a non-skill action. Consume the original set first,
    # preserving any new verses that an interaction during the action grants.
    if (u.soul != 2038 or not _active(b, u) or v is not b.enemy(u)
            or not v.hp or u.memory['唱词'] < 4):
        return
    counts = _held_verses(u)
    if not counts:
        return
    repeats = sum(n - 1 for n in counts.values() if n)
    # A pre-existing verse also belongs to the history used by 38173/2378.
    for eid, n in counts.items():
        if n:
            u.memory[f'唱词曾获{eid}'] = 1
    u.temp['本回合消耗唱词'] += u.memory.pop('唱词')
    for eid in _VERSES.values():
        u.memory.pop(f'唱词{eid}', None)
    _note(b, u, f'破黯穿穹 · 消耗 {sum(counts.values())} 句')
    if damage := getattr(b, 'element_damage', None):
        entries = u.entries, v.entries
        for n in counts.values():
            if n:
                damage(u, v, 50, '远古光', reason='破黯穿穹')
                if (not _active(b, u) or not v.hp or v is not b.enemy(u) or b.done
                        or (u.entries, v.entries) != entries):
                    return
    else:
        b.note(u, '试验 · 破黯穿穹缺属性伤害接口，跳过远古·光系伤害')
    if repeats:
        for ally in party_members(b, u.side):
            if ally is not u and ally.hp:
                b.heal(ally, 50 * repeats, skill=False)
    if not v.memory['曝']:
        v.memory['曝'] = 1
    elif verse := _VERSES.get(tuple(u.skills)[3]):
        _grant_verse(b, u, verse, '破黯穿穹')


def status_attempt(b, u, v, status, chance):
    # 永沐 checks execution, not success. A subsequent failed roll cannot undo 曝.
    if u.soul == 2038 and status and chance <= .5 and not v.memory['曝']:
        v.memory['曝'] = 1
        _note(b, u, '永沐 · 对手执行低概率异常，附加曝')


def leave(b, u, v, reason):
    # 388. Queue the grant for the actual successor, not for every reserve.
    if (u.soul == 2038 and reason in ('主动', '驱逐', '阵亡', '献祭')
            and not u.memory['消逝'] and v.memory['曝'] and not v.memory['消逝']
            and any(p is not u and p.hp for p in party_members(b, u.side))):
        b.party[u.side]['后继余晖'] = 1
        _note(b, u, '余晖 · 下只精灵登场预留一回合弹控')


def enemy_entry(b, u, v):
    if not _active(b, u) or v is not b.enemy(u) or not v.hp:
        return
    if u.soul == 2009:
        _temper(b, u, v)
    elif u.soul == 2033:
        _xingli_reduction(u, v)


def incoming_damage(b, u, v, kind, amount, c):
    # Restrict reductions to attributable attacks. Other packets may be
    # self-inflicted and this hook does not identify a source without a cast.
    if (u.soul != 2009 or not _active(b, u) or not b._current_attack(c, v, u)
            or kind != '攻击' or amount <= 0):
        return
    # Glossary 302 is handled once by Effects._outgoing_amount, including
    # mirrors. Only the low-HP condition of 武诛 belongs to this hook.
    if v.value('武诛') and v.low:
        amount //= 2
    return amount


def opponent_use(b, u, v, c):
    if u.soul == 2033 and _active(b, u) and _current(b, c, v, u):
        _xingli_reduction(u, v)


def use(b, u, v, c):
    if not _active(b, u) or not _current(b, c, u, v):
        return
    if u.soul == 2009 and c.move.attack:
        _attack_wuzhu(c)
    elif u.soul == 2033:
        _xingli_reduction(u, v)
        # Attack use (476), before validity, accuracy and attack calculations.
        if c.move.attack and u.value('星礼全强'):
            b.purge(v)
            if _current(b, c, u, v):
                b.steal(u, v)


def prepare(b, c):
    u, v = c.user, c.target
    if (not _active(b, u) or not c.move.attack or c.invalid or c.missed or not v.hp
            or b.enemy(u) is not v or u.entries != c.user_entry or v.entries != c.target_entry):
        return
    if u.soul == 2009:
        # 372. Bypass shield absorption without removing the shield.
        c.ignore_shield = True
        if _attack_wuzhu(c):
            if b.rules_version >= 14:
                # 2009 clause 2. Reuse the per-cast -abs(stage) flag carried
                # across segments. It does not enable any review_terms.
                c.review_defense = True
            c.multiplier *= 1 + min(10, (v.shield + v.cover) // 100) / 10
            if v.hp * 2 > v.maxhp:
                c.multiplier *= 1.5
        elif '无视强化' not in u.effects:
            u.give('无视强化', 1, removable=False)
            c._wuzhu_ignore = u.effects['无视强化']
        _note(b, u, '无视护盾承伤')
    elif u.soul == 2033:
        # Ordinary damage increases are additive in Battle.strike. Sample
        # PP after paying for the move and restore the previous value in used.
        percent = _xingli_percent(u, v)
        c._xingli_prior = u.temp['增伤']
        u.temp['增伤'] += percent/100
        _note(b, u, f'攻击增伤 {percent}%')


def used(b, c):
    u = c.user
    if not _active(b, u) or u.entries != c.user_entry:
        return
    # 4800 learns no inherent pierce (699/2331). A piercing regular attack
    # always spent one charge, even on a miss. Status moves never spend one.
    if u.soul == 2009 and c.move.attack and not c.bonus:
        if c.pierce:
            u.charges['穿免攻'] += 1
        if hasattr(c, '_wuzhu_ignore') and u.effects.get('无视强化') is c._wuzhu_ignore:
            u.effects.pop('无视强化')
        v = c.target
        if _current(b, c, u, v):
            if _attack_wuzhu(c):
                v.effects.pop('武诛', None)
                if c.broke_guard and not (c.invalid or c.missed):
                    v.give('威怯', 3, removable=False)
            else:
                _mark_wuzhu(u, v)
    elif u.soul == 2033 and hasattr(c, '_xingli_prior'):
        u.temp['增伤'] = c._xingli_prior
        del c._xingli_prior
    elif u.soul == 2038 and _current(b, c, u, c.target) and c.target.status:
        _play_verses(b, u, c.target, 2372)


def finish(b, u, v):
    if u.soul == 2033 and _active(b, u):
        b.heal(u, u.maxhp*_xingli_percent(u, v)//100, skill=False)
        if u.value('星礼回气'):
            b.pp(u, 1)
    elif u.soul == 2038 and _active(b, u) and v is b.enemy(u):
        # The equipped 2373 runs after this hook. A shared 2375 can change HP.
        u.temp['欢歌原判'] = int(u.hp < v.hp)
        if u.temp['欢歌原判']:
            _play_verses(b, u, v, 2373)


def turn_end(b, u, v):
    if u.soul != 2009 or not _active(b, u) or v is not b.enemy(u) or not v.hp:
        return
    for holder, other in ((u, v), (v, u)):
        if holder.value('亮节'):
            b.pp(other, 5, [mid for mid, pp in other.pp.items() if not pp])


def after_turn(b, u, v):
    if not _active(b, u):
        return
    if u.soul == 2038:
        # Use is recorded before accuracy/validity checks (476). A switched
        # opponent may already have used a skill before leaving the field.
        verse = _VERSES.get(u.last_move)
        if (verse and u.temp['使用技能'] == 1 and not u.temp['本回合获得唱词']
                and u.memory['唱词'] + u.temp['本回合消耗唱词'] == u.temp.get('回合初唱词')
                # Historical uses count even if the user vanished after acting.
                and not any(p.temp['使用技能'] for p in b.teams[v.side])):
            _grant_verse(b, u, verse, '眷颂')
    elif u.soul == 2046 and not u.temp['幕已回复']:
        # 2391 writes the same turn marker even when a later dye restores
        # an old colour. Initial creation of a white field is not a change.
        if any(party.get('幕变化回合') == b.turn for party in b.party):
            u.temp['幕已回复'] = 1
            b.heal(u, u.maxhp//3, skill=False)
            b.pp(u, 1)
            _note(b, u, '幕变色回复')
