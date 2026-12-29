"""Rule 11. Relative health, entry-specific reactions and queued handoffs."""

from .catalog import STAGES
from .soul_fire import matches_status
from .soul_turns import next_priority

MARKS = {
    393: (3033, 723, (1, 0), "阵亡清对手回合和 PP，转存强化至下一只。", "双方同时退场、锁强化顺序待核。"),
    912: (
        3564,
        1151,
        (70, 1, 40, 2, 1, 1),
        "回合初判强化，消强焚烬或先制提升。攻击增伤失败封属。",
        "落空时的封属、增伤乘区待核。",
    ),
    1081: (
        3806,
        1385,
        (100, 1, 25, 3, 1, 50, 1),
        "首次登场保命概率逐回合衰减。回合初判异常，命中前吸取或尝试害怕。",
        "复活和换人是否继续衰减、额外行动待核。",
    ),
    1229: (
        3964,
        1564,
        (100, 80, 100, 1, 25),
        "登场回合出招扣上限，回合初按体力差决定先制、倍率与受击害怕。",
        "同回合多次出手与上限保护待核。",
    ),
    1257: (
        4001,
        1594,
        (50, 100, 50, 100, 3, 1, 1),
        "害怕免疫、受击免伤反弹、失败闪避及按出招血量附加害怕或回血加先制。",
        "害怕同类范围及多段反弹取整待核。",
    ),
    1258: (
        4002,
        1595,
        (9, 30, 1, 4, 6, 300, 1, 1),
        "场下蓄力、免异常、选择攻击时无视防御提升，附伤、增伤和低伤先制。",
        "换下当回合计层、特殊攻击失效与复活待核。",
    ),
    1340: (
        4105,
        1692,
        (50, 1, 25, 50, 100, 1),
        "回合初判断减伤或攻击先制、当前体力定额附伤，战阶末反弱或随机增伤。",
        "随机增伤粒度与非攻击伤害减免顺序待核。",
    ),
    1664: (
        4450,
        2041,
        (1, 3, 1, 3, 1, 1, 1),
        "按首招解析、奇点层数免异常、封盾、限先制、次数和离场返还。",
        "未来链接跨宠计数、解析失效和消逝时点待核。",
    ),
    1685: (
        3506,
        2066,
        (300, 100, 300, 3, 100, 50, 3, 1),
        "体力差影响追伤、先制、无视强化、减伤与吸取，严格大于 300 才触发。",
        "吸取类型与临界伤害取整待核。",
    ),
    1710: (
        3670,
        2096,
        (1, 0),
        "回合初按强化处理升降级与暴击，战阶末比较等级，按 195、196 分别授羽或冠。",
        "未被击败的比较时点与特殊额外回合待核。",
    ),
    1816: (
        3763,
        2206,
        (300, 20, 20, 3, 1),
        "首次登场反弹、转化成功再续；存活与阵亡数影响输出和闪避；战阶末比较体力并处理盾罩。",
        "转化的首回合跨换人、盾罩计入回复上限待核。",
    ),
    1819: (
        3156,
        2209,
        (3, 1, 6, 1, 1),
        "继承上一只等级快照，随机弱化后按双方弱化项数消回合控场或抵挡。",
        "强化锁、上只阵亡时能力重置顺序待核。",
    ),
    1833: (
        4627,
        2227,
        (20, 50, 300, 1, 1, 1),
        "受击烧伤或闪避续时。回合初按剩余烧伤时长强化。阵亡对击败方清回合并留灼火。",
        "焚烬免疫、虚拟烧伤和多次挥发次序待核。",
    ),
    1863: (
        3623,
        2257,
        (50, 50, 80, 60, 3, 1, 2, 1),
        "体力差决定闪避减伤，使用时随机强化并按技能类型附加效果，技能无效后下回合合并。",
        "闪避与免疫冲突、重复出招的累加待核。",
    ),
    1936: (
        3797,
        2347,
        (300, 50, 100, 3, 1, 100, 1),
        "受伤后吸取、未受伤判诅咒，依据实际先后手选择闪避或必暴先制。",
        "技能附加伤害归属与无行动回合的时点待核。",
    ),
    1939: (
        4525,
        2353,
        (1, 0),
        "必中、实回判害怕、累积阈值、法天象地重置与吸取，回合初额外攻击或封属清 PP。",
        "阈值触发和击败触发共用次数与换下顺序待核。",
    ),
}


def attack(c):
    return c.move.attack and not c.bonus


def enter(b, u, v):
    # Glossaries 355 and 410. An end-of-turn replacement is already entering
    # its next turn. A voluntary switch still uses the current turn.
    turn = u.turn if b.rules_version >= 14 else b.turn
    if u.soul == 1081:
        u.memory.setdefault('魔莲首次', turn)
    elif u.soul == 1229:
        u.charges['辛初登'] = turn
    elif u.soul == 1258 and u.memory['蓄力层'] >= 6:
        u.give('免异常', 1, removable=False)
    elif u.soul == 1664:
        u.charges['星解'] = 1
    elif u.soul == 1816:
        if u.entries == 1 or u.memory.pop('山祇再临', False):
            u.give('弹控', 1, removable=False)
            u.charges['山祇恩怜'] = turn
        else:
            u.shield += 300
    elif u.soul == 1819:
        previous = b.party[u.side].get('上只等级')
        if previous and previous[0] != u.slot:
            for stat, amount in previous[1].items():
                if amount:
                    b.change(u, amount, (stat,))


def start(b, u, v):
    mark = u.soul
    if mark == 912:
        if v.up:
            b.clear_stages(v)
            b.inflict(u, v, '焚烬', chance=0.7)
        else:
            u.temp['先制'] += 1
    elif mark == 1081:
        u.temp['魔莲感知'] = bool(v.status)
        if not v.status:
            u.temp['先制'] += 1
    elif mark == 1229:
        u.temp['辛弱'] = u.hp < v.hp
        u.temp['辛强'] = u.hp > v.hp
        u.temp['先制'] += int(u.hp < v.hp)
    elif mark == 1340:
        if u.up:
            u.temp['眼之减伤'] = 1
        else:
            u.temp['眼之攻击'] = 1
            u.temp['攻击先制'] += 1
    elif mark == 1664:
        n = u.temp['星烁'] = u.memory['未来奇点'] + u.memory['未来链接']
        if n:
            v.temp['星烁失速'] = 1
        if n >= 2:
            v.temp['星烁失盾'] = 1
        u.temp['先制'] += int(u.stat('spe') > v.stat('spe'))
        u.temp['星辉'] = u.hp > v.hp
    elif mark == 1685:
        u.temp['惊涛强'] = u.hp > v.hp
        u.temp['惊涛弱'] = u.hp < v.hp
    elif mark == 1710:
        u.temp['黄金比较'] = v.stages.copy()
        if u.up:
            b.change(v, -1)
            u.give('必暴', 1, removable=False)
        else:
            b.change(u, 1)
            u.temp['黄金附伤'] = 1
        if u.value('圣雷华冠'):
            u.temp['攻击先制'] += 1
    elif mark == 1819:
        b.change(v, -1, b.rng.sample(STAGES, 3))
        if u.down + v.down >= 6:
            b.purge(v)
            if b.inflict(u, v, '害怕'):
                return
            b.inflict(u, v, '沉默')
            count = sum(bool(b.clear_stages(p, False)) for p in (u, v))
            if count:
                u.charges['免攻'] += count
    elif mark == 1833:
        if '烧伤' in u.status:
            b.change(u, max(0, u.status['烧伤'] - u.turn), ('spa', 'spe'))
        u.temp['无焰'] = not matches_status(b, v, '烧伤')
    elif mark == 1939:
        if u.up:
            v.give('封属', 1, removable=False)
            u.temp['神目'] = 1
        else:
            u.temp['法天借防'] = v.stat('def')


def chosen(b, u, v, mid):
    if mid in u.skills and u.skills[mid].attack:
        u.give('象灵破防', 1)


def selected(b, u, v, mid, other):
    chosen(b, u, v, mid)


def priority_bonus(b, u, mid):
    return u.charges['惊涛先制']


def sure_hit(b, u, v, c):
    return True


def skip_pp_cost(b, u, v, mid):
    return u.temp['星烁'] >= 2


def priority_cap(b, u, v, value):
    if u.temp['星烁'] >= 3:
        return 3


def blocks_status(b, u, v, status):
    if u.soul == 1257:
        return status in ('害怕', '恐惧')
    if u.soul == 1664 and u.memory['未来奇点']:
        u.memory['未来奇点'] -= 1
        if not u.memory['未来奇点'] and not u.memory['未来链接']:
            b.clear_stages(v)
            b.purge(v)
        return True
    return False


def use(b, u, v, c):
    if u.soul == 912 and attack(c):
        if b.chance(0.4):
            u.temp['战神提升'] = u.temp['使用技能']
        else:
            v.give('封属', 2, missed_window=v.acted)
    elif u.soul == 1229 and u.charges['辛初登'] == b.turn:
        n = 100 if u.entries == 1 else 80
        if u.temp['辛弱']:
            n = n * 5 // 4
        b.limit_hp(v, max(1, v.maxhp - n), src=u, reason='辛')
    elif u.soul == 1685:
        u.charges.pop('惊涛先制', None)
    elif u.soul == 1710 and attack(c) and u.value('圣雷华冠') and v.status:
        c.multiplier *= 1.5
    elif u.soul == 1863:
        b.change(u, 1, b.rng.sample(STAGES, 3))
        both = u.charges['幽蝶双效'] == b.turn
        if attack(c) or both:
            b.change(u, 1, ('atk', 'spe'))
        if not attack(c) or both:
            v.give('降先制', 1, 2, later=True)
    elif u.soul == 1936:
        if c.first:
            u.temp['魔眼先手'] = 1
            u.give('闪避攻击', 1)
        else:
            u.give('必暴', 1)
            u.give('先制', 1, later=True)


def opponent_use(b, u, v, c):
    if u.soul == 1664 and u.spend('星解'):
        from .trial_rituals import analyze

        if not v.memory['解析技能'] and analyze(b, u, v, c.original_id or c.id):
            u.memory['未来奇点'] = min(3, u.memory['未来奇点'] + 1)
    if not attack(c):
        return
    if u.soul == 1816:
        c.soul_evasion |= b.chance(0.2 * sum(ally.out for ally in b.members(v.side) if ally is not v))
    elif u.soul == 1833:
        if '烧伤' in u.status:
            c.soul_evasion |= b.chance(0.7)
            u.status['烧伤'] = min(u.turn + 7, u.status['烧伤'] + 2)
        else:
            b.inflict(u, u, '烧伤', 3)
            b.inflict(u, v, '烧伤', 3)
    elif u.soul == 1863:
        u.temp['幽蝶减伤'] = 0.6 if u.hp > v.hp else 0.5
        c.soul_evasion |= b.chance(0.8 if u.hp < v.hp else 0.5)
    elif u.soul == 1936:
        u.temp['魔眼受攻'] = 1


def opponent_used(b, u, c):
    if not c.move.attack and u.temp['神目'] and c.invalid:
        b.pp(c.user, -99, [c.pp_slot])


def before_impact(b, u, v, c):
    if not attack(c):
        return
    if u.temp['魔莲感知']:
        amount = v.maxhp // 3
        b.damage(u, v, amount, '百分比')
        b.heal(u, amount, skill=False)
    else:
        b.inflict(u, v, '害怕', chance=0.5)


def prepare(b, c):
    u = c.user
    if u.temp['惊涛强'] or u.value('象灵破防'):
        c.ignore_positive_defense = True


def incoming_damage(b, u, v, kind, amount, c):
    if u.soul == 1340:
        return amount // 2 if u.temp['眼之减伤'] else amount
    if kind != '攻击' or not b._current_attack(c, v, u):
        return amount
    if not c.segment:
        u.temp['万魔反弹'] = (bool(u.charges['万魔专属']) and c.crit) or b.chance(0.5)
    if u.temp['万魔反弹']:
        if not (u.charges['万魔专属'] and c.crit):
            b.damage(u, v, amount // 2, '固定', reflected=True)
        return 0
    u.give('闪避攻击', 1, later=True)
    return amount


def lethal_damage(b, u, v, kind, amount, c):
    turn = u.turn if b.rules_version >= 14 else b.turn
    chance = 1 - 0.25 * (turn - u.memory['魔莲首次'])
    return u.hp - 1 if chance > 0 and b.chance(chance) else amount


def extra_attack_reduction(b, u, v, c):
    if u.soul == 1685:
        return 0.5 if u.temp['惊涛弱'] else 0
    return u.temp['幽蝶减伤']


def damage_bonus(b, u, v, c):
    if u.soul == 912:
        return 1.5 if u.temp.get('战神提升') == u.temp['使用技能'] else 0
    if u.soul == 1258:
        return 0.3 * u.memory['蓄力层']
    if u.soul == 1685:
        return int(u.temp['惊涛强'])
    if u.soul == 1816:
        return 0.2 * sum(bool(p.hp) for p in b.members(u.side) if p is not u)
    return 0


def on_attack(b, u, v, c):
    if u.soul == 1685 and c.damage > 300:
        b.inflict(u, v, '冰封')
    elif u.soul == 1229 and u.temp['辛强']:
        b.inflict(u, v, '害怕')
    elif u.soul == 1936 and c.damage:
        u.temp['魔眼受伤'] = 1
        b.drain(u, v, 300, skill=False)


def post_ko(b, u, v):
    if u.memory['法天已用']:
        return
    u.memory['法天已用'] = 1
    b.set_hp(u, u.maxhp, '体力调整', reason='法天象地')
    b.pp(u, 99)
    b.cleanse(u)
    u.give('免异常', 3, missed_window=True)
    u.give('先制', 3, later=True)
    u.give('法天象地', 3, missed_window=True)


def used(b, c):
    u, v = c.user, c.target
    if c.interrupted or v is not b.enemy(u) or v.entries != c.target_entry:
        return
    if u.soul == 1257 and b._current_attack(c, u, v):
        if not b.inflict(u, v, '害怕', chance=c.user_hp_at_use / c.user_maxhp_at_use):
            b.heal(u, u.maxhp // 3, skill=False)
            # Retain the existing purge behavior until 1257 is verified.
            next_priority(b, u, removable=True)
    elif u.soul == 1258 and attack(c):
        if u.memory['蓄力层']:
            if not u.temp['免扣蓄力']:
                u.memory['蓄力层'] -= 1
            b.damage(u, v, u.maxhp // 4, '百分比')
        if 0 < c.damage < 300:
            u.give('先制', 1, later=True)
    elif u.soul == 1340 and u.temp['眼之攻击'] and b._current_attack(c, u, v):
        b.damage(u, v, v.hp // 4, '固定')
    elif u.soul == 1664 and u.temp['星烁'] >= 3:
        b.pp(u, 1, [k for k, m in u.skills.items() if not m.fifth])
    elif u.soul == 1685:
        if c.damage > 300:
            u.charges['惊涛先制'] = 3
        if u.temp['惊涛弱']:
            b.drain(u, v, v.maxhp // 3, skill=False)
    elif u.soul == 1710 and u.temp['黄金附伤'] and b._current_attack(c, u, v):
        b.damage(u, v, u.maxhp // 3, '百分比')
    elif u.soul == 1833 and u.temp['无焰']:
        b.inflict(u, v, '束缚')
        b.change(v, -1, ('spd', 'spe'))
    elif u.soul == 1863 and c.invalid:
        u.charges['幽蝶双效'] = b.turn + 1
    elif u.soul == 1939 and attack(c):
        if u.value('法天象地'):
            b.drain(u, v, 300, skill=False)
        heal = b.heal(u, c.damage, skill=False)
        if heal <= u.memory['法天阈值'] and not b.inflict(u, v, '害怕'):
            threshold = u.memory['法天阈值']
            u.memory['法天阈值'] = min(300, threshold + 100)
            if threshold == 200:
                b.change(u, 1)
                post_ko(b, u, v)


def finish(b, u, v):
    if u.soul == 1340:
        if u.down:
            if b.reverse_down(u):
                u.give('弹控', 1, later=True)
        else:
            u.give('增伤', 1, b.rng.randint(50, 100) / 100, later=True)
    elif u.soul == 1664 and u.temp['星辉']:
        b.change(u, 1)
    elif u.soul == 1710 and u.temp['黄金比较']:
        if any(n > u.temp['黄金比较'][s] for s, n in v.stages.items()):
            for gate in ('免异常', '免弱化', '攻击转化', '圣辉之羽'):
                u.give(gate, 1, later=True, removable=False)
        else:
            u.give('圣雷华冠', 1, later=True, removable=False)
    elif u.soul == 1816:
        extra = u.shield + u.cover if not u.charges['山祇恩怜'] and not u.memory['山祇再临'] else 0
        if u.hp + extra > v.hp:
            u.give('弹控', 2, later=True)
        elif u.hp + extra < v.hp:
            amount = (u.maxhp + extra) // 3
            b.heal(u, amount, skill=False)
            b.damage(u, v, amount, '百分比')
    elif u.soul == 1936:
        if not u.temp['魔眼受伤']:
            b.inflict(u, v, '诅咒', chance=0.5)
        if u.temp['魔眼先手'] and not u.temp['魔眼受攻']:
            b.drain(u, v, v.maxhp // 3, skill=False)


def release(b, u, dead):
    slot = u.charges.pop('解析槽', 0)
    if slot:
        target = b.teams[1 - u.side][slot - 1]
        target.memory.pop('解析技能', None)
        category = u.charges.pop('解析类型')
        if dead:
            b.party[u.side]['星别'] = category
        elif category == 1:
            b.heal(u, u.maxhp // 3, skill=False)
        else:
            b.pp(u, 1)


def leave(b, u, v, reason):
    release(b, u, False)


def defeated(b, u, v):
    if u.soul == 1664:
        release(b, u, True)
    elif u.soul == 393:
        b.party[u.side]['战佛接力'] = b.clear_stages(v)
        b.pp(v, -99)
        b.purge(v)
    elif u.soul == 1258:
        u.memory['蓄力层'] = 0
    elif u.soul == 1833 and not u.temp['主动退场']:
        b.purge(v)
        b.inflict(u, v, '焚烬')
        if '烧伤' in u.status:
            count = max(0, u.status['烧伤'] - u.turn)
            b.cleanse(u, ('烧伤',))
            side = b.party[u.side]
            side['佑灵灼火'] = min(7, side.get('佑灵灼火', 0) + count)


def relay(b, u, side):
    for name, amount in side.pop('战佛接力', {}).items():
        b.change(u, amount, (name,))
    star = side.pop('星别', 0)
    if star == 1:
        b.set_hp(u, u.maxhp, '体力调整', reason='星别')
    if star == 2:
        b.pp(u, 99)


def ember(b, c):
    u, v = c.user, c.target
    team = b.party[v.side]
    if c.move.attack and v.soul != 1833 and team.get('佑灵灼火', 0):
        team['佑灵灼火'] -= 1
        v.give('免异常', 1, removable=False)
        b.inflict(v, u, '烧伤')


HOOKS = {
    393: dict(defeated=defeated),
    912: dict(start=start, use=use, damage_bonus=damage_bonus),
    1081: dict(enter=enter, start=start, before_impact=before_impact, lethal_damage=lethal_damage),
    1229: dict(enter=enter, start=start, use=use, on_attack=on_attack),
    1257: dict(blocks_status=blocks_status, incoming_damage=incoming_damage, used=used),
    1258: dict(
        enter=enter, selected=selected, prepare=prepare, used=used, damage_bonus=damage_bonus, defeated=defeated
    ),
    1340: dict(start=start, incoming_damage=incoming_damage, used=used, finish=finish),
    1664: dict(
        enter=enter,
        start=start,
        opponent_use=opponent_use,
        blocks_status=blocks_status,
        skip_pp_cost=skip_pp_cost,
        priority_cap=priority_cap,
        used=used,
        finish=finish,
        leave=leave,
        defeated=defeated,
    ),
    1685: dict(
        start=start,
        use=use,
        prepare=prepare,
        used=used,
        on_attack=on_attack,
        extra_attack_reduction=extra_attack_reduction,
        damage_bonus=damage_bonus,
        priority_bonus=priority_bonus,
    ),
    1710: dict(start=start, use=use, used=used, finish=finish),
    1816: dict(enter=enter, opponent_use=opponent_use, damage_bonus=damage_bonus, finish=finish),
    1819: dict(enter=enter, start=start),
    1833: dict(start=start, used=used, opponent_use=opponent_use, defeated=defeated),
    1863: dict(use=use, used=used, opponent_use=opponent_use, extra_attack_reduction=extra_attack_reduction),
    1936: dict(use=use, opponent_use=opponent_use, finish=finish, on_attack=on_attack),
    1939: dict(start=start, sure_hit=sure_hit, used=used, opponent_used=opponent_used, post_ko=post_ko),
}
