"""Rule 11. Per-battle milestones, rank checks and effects passed to allies."""

from .catalog import effectiveness
from .soul_turns import next_priority
from .state import is_control

CURSES = ('诅咒', '致命诅咒', '虚弱诅咒', '烈焰诅咒')


MARKS = {
    951: (
        3665,
        1241,
        (3, 3, 20, 20, 15, 10, 10, 3),
        "满体受攻先制、非满受攻回血，击败叠加攻防伤害与命中秒杀概率",
        "满体快照、换下层数与多种秒杀同时判定待核",
    ),
    1436: (
        3932,
        1528,
        (2, 10, 50, 300, 2, 100, 350, 1),
        "登场封属、强化月照星魂计数，低于300先制必暴或高于300命中吸取",
        "月照星魂暂不在可选池，队友倍率未实战验证",
    ),
    1547: (
        4321,
        1897,
        (3, 100, 5, 1, 2, 1, 2, 1),
        "裁决最高体力场下目标、登场PP与双免、离场印记、首次死亡授剑重铸，队友击败后复活",
        "场下伤害例外、圣剑消耗与死亡同刻、三剑上限、复活比例待核",
    ),
    1564: (
        4338,
        1922,
        (15, 15, 15, 1),
        "按克制关系取15%或30%的攻防修正和恢复，回合初强化或无视强化",
        "附加伤害是否受倍率影响待核",
    ),
    1738: (
        4524,
        2119,
        (2, 50, 2, 1, 3, 2, 1),
        "免弱化、烧伤与焚烬，按对方半血分档，低体异常每场限一次法天象地",
        "重置与禁疗、PP封锁的先后待核",
    ),
    1769: (
        3716,
        2160,
        (50, 50, 3, 3, 2, 2, 100, 1),
        "免石化，比较护盾增伤减伤，按体力加盾或回血附伤，两种魔盾对应物理特殊闪避",
        "灵魂干涉的附加效果缺乏明确资料，暂不结算",
    ),
    1860: (
        4658,
        2255,
        (3, 3, 3, 1, 30, 30, 1),
        "前三回合把异常转为沉默，最多四条记录，依次消耗吸取、增伤、恢复与离场传递",
        "重复沉默及未被接受的状态是否记录待核",
    ),
    1886: (
        4680,
        2270,
        (3, 2, 50, 200, 100, 1),
        "登场三种附属诅咒、控场转诅咒、双方行动传咒和阶段回复。击败后继诅咒及增加上限",
        "附属诅咒互斥、转化与反弹的先后待核",
    ),
    1904: (
        4332,
        2301,
        (100, 50, 100, 3, 1),
        "异常时闪避攻击、命中后减伤，战阶末麻痹再判断回血",
        "必中多段与附加伤害的减伤边界待核",
    ),
    1951: (
        4748,
        2368,
        (1, 0),
        "按四个普通技能的实际PP求矩阵秩，零秩反弹及恢复，一阶减伤清气，满秩增伤穿免攻",
        "出招扣气导致变秩时的取样先后待核",
    ),
    1954: (
        4750,
        2367,
        (1, 2, 2, 3, 3, 2, 1),
        "战阶末按体力变化分档，未击败对手则必暴或禁换，中毒改琼花仙荼、反转药剂与首次治疗追加中毒",
        "药剂反转、中毒和独立仙荼叠加时的计次待核",
    ),
    2120: (
        4925,
        2531,
        (1, 0),
        "登场消强睡眠，成功递减时长，任一方复活重置；有异常战阶末反馈，否则次回合先制",
        "多重同时复活与异常记录时间待核",
    ),
}


def initialize(b, u, v):
    b.party[u.side][{2120: '米罗', 1547: '圣华', 1954: '始祖'}[u.soul]] = u.slot + 1


def _owner(b, side, key):
    if slot := b.party[side].get(key):
        p = b.teams[side][slot - 1]
        if not p.memory['消逝']:
            return p


def revival(b):
    for side in (0, 1):
        if p := _owner(b, side, '米罗'):
            p.memory.pop('催眠递减', None)


def challenged(u):
    return bool(u.memory['处决截止'] and u.memory['处决截止'] >= u.turn)


def judgment(b, side):
    return next((p for p in b.teams[side] if p.hp and challenged(p)), None)


def _add_judgment_mark(b, target):
    # SeerAPI 1547 caps the marks at two. The separate 377 timer can restart.
    if b.rules_version >= 14 and target.memory['处决印记'] >= 2:
        return False
    target.memory['处决印记'] += 1
    return True


def mark(b, u):
    targets = [p for p in b.teams[1 - u.side] if p.hp and p is not b.enemy(u) and not p.memory['消逝']]
    if not targets:
        return False
    highest = max(p.hp for p in targets)
    chosen = b.rng.choice([p for p in targets if p.hp == highest])
    for p in targets:
        p.memory.pop('处决截止', None)
    gained = _add_judgment_mark(b, chosen)
    # 1547, glossary 355/378. A between-turn replacement is already on its
    # first turn while the battle is still closing the previous one.
    start = u.turn if b.rules_version >= 14 else b.turn
    chosen.memory['处决截止'] = start + 2
    b.note(chosen, '处决印记 +1，进入处决' if gained else '处决印记已满 2 层，进入处决')
    return True


def add_sword(b, side):
    t = b.party[side]
    t['圣剑'] = min(3, t.get('圣剑', 0) + 1)


def forge(b, u):
    if not u.memory['已重铸'] and not u.memory['消逝']:
        u.memory['已重铸'] = 1
        add_sword(b, u.side)
        b.party[u.side]['圣剑重铸'] = 1


def victory(b, winner):
    t = b.party[winner.side]
    if t.get('圣剑重铸'):
        p = _owner(b, winner.side, '圣华')
        if p and not p.hp and p.out:
            b.set_hp(p, p.maxhp, '复活', src=winner, reason='圣剑重铸')
            p.out = False


def team_start(b):
    for side in (0, 1):
        t = b.party[side]
        if t.get('圣剑重铸') and not t.get('圣剑'):
            del t['圣剑重铸']
        if t.get('再裁决') == b.turn and b.front(side).soul == 1547:
            mark(b, b.front(side))
        if t.get('圣华'):
            for p in b.teams[1 - side]:
                if p.hp and p.memory['处决印记'] and challenged(p):
                    b.damage(b.front(side), p, 100, '真实', reason='处决印记')


def sword_use(b, c):
    u = c.user
    t = b.party[u.side]
    if t.get('圣剑重铸') and t.get('圣剑'):
        n = t['圣剑']
        t['圣剑'] -= 1
        if n >= 2:
            u.give('无视强化', 1, removable=False)
            c.project_attack = True
        if n >= 3:
            u.temp['圣剑穿免'] = 1
        b.damage(u, c.target, 50 + 50 * n, '真实', reason='圣剑重铸')


def tea(b, u):
    if u.value('琼花仙荼'):
        return True
    if '中毒' in u.status:
        p = _owner(b, 1 - u.side, '始祖')
        return bool(p and p.hp)
    return False


def rank(u):
    vals = [n for mid, n in u.pp.items() if not u.skills[mid].fifth]
    if len(vals) != 4:
        return 0
    a, b, c, d = vals
    return 2 if a * d != b * c else int(any(vals))


def _rate(u, v):
    if u.soul == 951:
        return 0.20 + 0.10 * u.memory['厉魇击败']
    return 0.30 if effectiveness(u.element, v.element) > 1 or effectiveness(v.element, u.element) < 1 else 0.15


def enter(b, u, v):
    if u.soul == 2120 and b.clear_stages(v):
        if b.inflict(u, v, '睡眠', max(1, 3 - u.memory['催眠递减'])):
            u.memory['催眠递减'] = min(2, u.memory['催眠递减'] + 1)
    elif u.soul == 1436:
        v.give('封属', 2, removable=False)
        t = b.party[u.side]
        t['月照星魂'] = min(5, t.get('月照星魂', 0) + 1)
    elif u.soul == 1886:
        for name in CURSES[1:]:
            b.inflict(u, u, name, 3)
    elif u.soul == 1860:
        u.give('仿生', 3, removable=False)
        u.marks['仿生记录'] = ()
    elif u.soul == 1547:
        mark(b, u)
        for mid in u.pp:
            b.pp(u, 1 - u.pp[mid], [mid])
        n = 1 + int(v.memory['处决印记'] >= 2)
        for kind in ('免异常', '免弱化', '保留首气'):
            u.give(kind, n, removable=False)


def arrival(b, u):
    u.memory.pop('处决截止', None)
    t = b.party[u.side]
    if t.pop('贝利亚诅咒', 0):
        b.inflict(b.enemy(u), u, '诅咒')
    for name in t.pop('仿生传递', ()):
        b.inflict(b.enemy(u), u, name)


def leave(b, u, v, reason):
    if u.soul == 1860:
        b.party[u.side]['仿生传递'] = u.marks.pop('仿生记录', ())
    elif u.soul == 1547:
        for p in b.teams[v.side]:
            p.memory.pop('处决截止', None)
        _add_judgment_mark(b, v)


def start(b, u, v):
    if u.soul == 1738:
        if 2 * v.hp > v.maxhp:
            u.temp['悟空高体'] = 1
        elif v.low:
            u.temp['先制'] += 1
            u.temp['悟空低体'] = 1
        if u.status and u.low and not u.memory['法天象地圣']:
            u.memory['法天象地圣'] = 1
            b.set_hp(u, u.maxhp, '体力调整', reason='法天象地·圣')
            b.pp(u, 99)
            b.cleanse(u)
            for key in ('免异常', '必暴', '先制'):
                u.give(key, 3, removable=False)
    elif u.soul == 951:
        u.temp['厉魇满血'] = int(u.hp == u.maxhp)
    elif u.soul == 1564:
        if all(n > 0 for n in u.stages.values()):
            u.give('无视强化', 1, removable=False)
        else:
            b.change(u, 1)
    elif u.soul == 2120:
        if u.status:
            u.temp['米罗反馈'] = 1
        else:
            u.give('先制', 1, later=True, removable=False)
    elif u.soul == 1436:
        if v.hp < 300:
            u.temp['攻击先制'] += 2
            u.give('必暴', 1, removable=False)
        elif v.hp > 300:
            u.temp['墨影吸取'] = 1
    elif u.soul == 1904 and u.status:
        u.give('闪避攻击', 1, removable=False)
        u.temp['鲍尔斯避险'] = 1
    elif u.soul == 1886:
        u.temp['诅咒传递'] = int(any(k in u.status for k in CURSES))
        u.temp['诅咒计数'] = sum(k in v.status for k in CURSES)
    elif u.soul == 1954:
        u.temp['灵兽初体'] = u.hp
        u.temp['敌方初体'] = v.hp


def damage_bonus(b, u, v, c):
    if u.soul == 1738:
        return u.temp['悟空高体'] * (1 if c.crit else 0.5)
    if u.soul == 1769:
        return 0.5 if u.shield > v.shield else 0
    if u.soul == 1951:
        return int(rank(u) == 2)
    if u.soul == 1860:
        return 0.3 * len(u.marks.get('仿生记录', ()))
    return _rate(u, v)


def incoming_damage(b, u, v, kind, amount, c):
    if u.soul == 1951 and kind == '攻击':
        r = rank(u)
        if r == 0 and not b.attack_immunity_disabled(u):
            b.damage(u, v, amount, '固定', reflected=True, reason='四槽零秩')
            return 0
        if r == 1:
            return amount // 2
    if kind in ('攻击', '固定', '百分比'):
        if u.soul == 1769 and u.shield < v.shield:
            return amount // 2
        # Unlike 1769, the formatted clauses of 951/1564/1904 specify only
        # attack damage (glossary 598), not fixed or percentage packets (320/321).
        if b.rules_version >= 14 and kind != '攻击':
            return amount
        if u.soul in (951, 1564):
            return amount * max(0, 100 - round(100 * _rate(u, v))) // 100
        if u.soul == 1904 and u.temp['鲍尔斯避险']:
            return amount // 2
    return amount


def immune(b, u, v, kind):
    return kind == '弱化'


def blocks_status(b, u, v, name):
    return name == '石化' if u.soul == 1769 else name in ('焚烬', '烧伤')


def magic_shield(b, u, v, c):
    # Glossary 85/86. The accuracy pipeline still checks guaranteed hits (312/419).
    if c.move.attack and u.value('幽冥魔盾' if c.move.special else '暗影魔盾'):
        c.soul_evasion = True


def reflect_status(b, u, v, status):
    return rank(u) == 0


def on_attack(b, u, v, c):
    if u.temp['厉魇满血']:
        u.give('先制', 1, 3, later=True, removable=False)
    else:
        b.heal(u, u.maxhp // 3, skill=False)


def post_ko(b, u, v):
    if u.soul == 951:
        u.memory['厉魇击败'] += 1
    elif n := sum(k in v.status for k in CURSES):
        b.party[v.side]['贝利亚诅咒'] = 1
        b.adjust_hp_stat(u, n * 50, '贝利亚', raise_current=False)


def transfer(b, u, v, c):
    if not u.temp['诅咒传递']:
        return False
    done = False
    for key in CURSES:
        if key in u.status:
            done |= b.inflict(u, v, key, max(1, u.status[key] - u.turn))
    if not done:
        u.give('减伤', 1, 0.5, removable=False)
    return True


def convert(b, u, name, turns):
    if u.soul == 1886 and is_control(b, name):
        return '诅咒', 2
    if u.soul == 1860 and u.value('仿生'):
        if len(u.marks.get('仿生记录', ())) < 4:
            u.marks['仿生记录'] = (*u.marks.get('仿生记录', ()), name)
        return '沉默', 3
    return name, turns


def used(b, c):
    u, v = c.user, c.target
    hit = c.move.attack and not (c.invalid or c.missed or c.interrupted)
    if u.soul == 1738 and u.temp['悟空低体']:
        b.damage(u, v, v.maxhp // 3, '百分比')
    elif u.soul == 951 and hit and v.hp and b.chance(0.15 + 0.03 * u.memory['厉魇击败']):
        b.ko(u, v, instant=True)
    elif u.soul == 1436 and hit and u.temp['墨影吸取']:
        b.drain(u, v, 350, skill=False)
    elif u.soul == 1769:
        # SeerAPI 1769 desc_formatting_adjustment specifies 100% fatigue.
        # The duration is unspecified, so use the shared status default.
        shadow, nether, chance = MARKS[1769][2][4:7]
        if c.move.attack:
            u.give('暗影魔盾', shadow, removable=False)
        else:
            u.give('幽冥魔盾', nether, removable=False)
        if u.value('暗影魔盾') and u.value('幽冥魔盾'):
            if b.rules_version < 14:
                b.note(u, '灵魂干涉 · 附加效果待核')
            elif v.hp and v is b.enemy(u) and v.entries == c.target_entry:
                b.note(u, '灵魂干涉 · 尝试使对手疲惫')
                b.inflict(u, v, '疲惫', chance=chance / 100)
    elif u.soul == 1860 and c.move.attack and not u.value('仿生') and u.marks.get('仿生记录'):
        u.marks['仿生记录'] = u.marks['仿生记录'][1:]
        b.drain(u, v, v.maxhp // 3, skill=False)


def after_turn(b, u, v):
    if u.soul == 1860:
        n = len(u.marks.get('仿生记录', ()))
        if n:
            b.heal(u, u.maxhp * 15 * n // 100, skill=False)
    elif u.temp['诅咒计数']:
        b.heal(u, 200 * u.temp['诅咒计数'], skill=False)
        if u.hp == u.maxhp:
            u.give('增伤', 1, 1, later=True, removable=False)


def finish(b, u, v):
    if u.soul == 1564:
        b.heal(u, u.maxhp * round(100 * _rate(u, v)) // 100, skill=False)
    elif u.soul == 2120 and u.temp['米罗反馈']:
        for key in tuple(u.status):
            b.inflict(u, v, key, 2)
    elif u.soul == 1904:
        if u.status or v.status:
            b.inflict(u, v, '麻痹')
        if not u.status or not v.status:
            b.heal(u, u.maxhp // 3, skill=False)
    elif u.soul == 1769:
        if u.hp > v.hp:
            u.shield += u.maxhp // 3
        elif u.hp < v.hp:
            b.damage(u, v, b.heal(u, u.maxhp // 3, skill=False), '百分比')
    elif u.soul == 1951:
        r = rank(u)
        if r == 0:
            b.heal(u, u.maxhp, skill=False)
            b.pp(u, 99)
        elif r == 1 and (ids := [m for m in v.pp if v.pp[m]]):
            b.pp(v, -99, [b.rng.choice(ids)])
    elif u.soul == 1547:
        if 2 * v.hp > v.maxhp:
            next_priority(b, u)
        if u.low:
            u.give('锁回合', 2, removable=False)
    elif u.soul == 1954:
        if u.hp > u.temp.get('灵兽初体', u.hp):
            b.change(u, 1)
            b.change(u, 2, ('def', 'spd'))
            if 2 * u.hp > u.maxhp:
                v.give('琼花仙荼', 3, removable=False)
        else:
            low = u.low
            gain = b.heal(u, u.maxhp * (2 if low else 1) // 3, skill=False)
            if low:
                b.damage(u, v, gain, '百分比')


def verdict(b, c, ko):
    if c.move.attack and not ko:
        u, v = c.user, c.target
        if v.hp < u.temp.get('敌方初体', v.hp):
            u.give('必暴', 2, removable=False)
        else:
            v.give('禁换', 1, missed_window=v.acted, removable=False)


def defeated_at(b, u, v):
    forge(b, u)


HOOKS = {
    951: dict(
        start=start,
        on_attack=on_attack,
        damage_bonus=damage_bonus,
        incoming_damage=incoming_damage,
        used=used,
        post_ko=post_ko,
    ),
    1436: dict(enter=enter, start=start, used=used),
    1547: dict(initialize=initialize, enter=enter, leave=leave, defeated_at=defeated_at, finish=finish),
    1564: dict(start=start, damage_bonus=damage_bonus, incoming_damage=incoming_damage, finish=finish),
    1738: dict(start=start, immune=immune, blocks_status=blocks_status, damage_bonus=damage_bonus, used=used),
    1769: dict(
        blocks_status=blocks_status,
        used=used,
        finish=finish,
        damage_bonus=damage_bonus,
        incoming_damage=incoming_damage,
    ),
    1860: dict(enter=enter, leave=leave, used=used, damage_bonus=damage_bonus, after_turn=after_turn),
    1886: dict(
        enter=enter, start=start, use=transfer, opponent_use=transfer, after_turn=after_turn, post_ko=post_ko
    ),
    1904: dict(start=start, incoming_damage=incoming_damage, finish=finish),
    1951: dict(
        finish=finish, damage_bonus=damage_bonus, incoming_damage=incoming_damage, reflect_status=reflect_status
    ),
    1954: dict(initialize=initialize, start=start, finish=finish, verdict=verdict),
    2120: dict(initialize=initialize, enter=enter, start=start, finish=finish),
}
