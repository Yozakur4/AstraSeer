"""Rule 11. Shared side marks, consumables and actual HP-loss reactions."""

from . import field_rules
from .soul_turns import next_priority

MARKS = {
    744: (
        3430,
        1029,
        (30, 80, 30, 1),
        "按本次技能类别获得次回合物理或特殊技能免疫，异常状态减伤，低体力用招后秒杀清气消回合",
        "低体力和异常的条件是否独立待核",
    ),
    777: (
        3460,
        1059,
        (35, 15, 65, 50, 100),
        "累计回合从35%至65%减伤，攻击按暴击与否回复实损100%或50%",
        "叠加跨下场及反伤先后待核",
    ),
    1711: (
        4496,
        2099,
        (300, 1, 3, 300, 1, 3, 1),
        "实受攻击或粉伤达到300且存活触发对应反制；均未受伤时消强消回合及附异常",
        "多段伤害逐段判断和同刻战阶顺序待核",
    ),
    1881: (
        4682,
        2279,
        (50, 3, 1, 1),
        "回合初按体力奇偶增伤或禁攻击附加，双方用招后未造成攻击伤害则附伤或清气",
        "技能未命中和零PP随机候选池待核",
    ),
    2018: (
        4828,
        2443,
        (1, 0),
        "双方和平对抗按417结算，对B-ROBO免攻伤，受真伤后得盾罩并清两招气",
        "B-ROBO范围、同刻到期及不足两项的选择待核",
    ),
    2103: (
        4887,
        2494,
        (80, 15, 200, 5, 500, 1),
        "自身正先制封顶，死后对手先制归零，按对手先制动态限伤、回复、攻击保底与附伤",
        "多段收益、被免疫时回血以及负先制与先制大于5待核",
    ),
    2127: (
        4932,
        2537,
        (1, 0),
        "登场、击败与阵亡禁对方体力药剂回血，使用药剂后战阶末按标称值两倍真伤",
        "复合药剂和反转效果的优先级待核",
    ),
    2133: (
        4938,
        2543,
        (1, 0),
        "回合初小概率麻痹，否则永久递增六维，累计50次停止",
        "概率受免控和等价加成后是否计数待核",
    ),
    2145: (
        4945,
        1383,
        (0, 50, 500, 0, 50, 500, 0, 1),
        "战阶末本回合用过攻击或属性各判定一次半概率附伤、恢复",
        "使用失败和额外行动是否重复判定待核",
    ),
    2161: (4924, 2563, (1, 0), "登场时对方上限全队最高则同步己方六维面板", "体力同步当前值与返场覆写待核"),
    2168: (
        4969,
        2569,
        (100, 28, 25, 100, 25, 100, 3, 1),
        "按体力比较先制或束缚、先手记录累积增攻与闪避、未受攻伤恢复，主动下场给予帽子",
        "帽子是否包括无可换队友、双方先手奖励时点待核",
    ),
    2169: (
        3592,
        2572,
        (1, 0),
        "已损体力分档加先制、增减攻击伤害，开局登场奈落伏尸、手动发动和清气后吸取、换下结转",
        "同次清多招、伏尸耗尽后的触发和后排恢复时点待核",
    ),
}

ROBOTS = frozenset((4825, 4826, 4827, 4829, 4830, 4831, 4833))


def initialize(b, u, v):
    b.party[u.side]['奈落伏尸'] = 6


def enter(b, u, v):
    if u.soul == 2127:
        v.give('体力药剂失效', 5, removable=False)
    elif u.soul == 2018:
        for team in b.party:
            team['和平对抗'] = 4
    elif u.soul == 2169:
        initialize(b, u, v)
    elif u.soul == 2161 and v.maxhp == max(p.maxhp for p in b.members(v.side)):
        for key in u.base:
            u.base[key] = v.maxhp
        b.adjust_hp_stat(u, v.maxhp - u.maxhp, '瑟尼瑟斯')


def start(b, u, v):
    if u.soul == 1881:
        if u.hp % 2:
            u.temp['星徒增伤'] = 1
        else:
            v.give('攻击命中失效', 1, removable=False)
    elif u.soul == 744:
        if u.status:
            u.temp['星域减伤'] = 8 if u.hp < v.hp else 3
        if u.hp * 10 < u.maxhp * 3:
            u.temp['星域秒杀'] = 1
    elif u.soul == 777:
        u.charges['幻境减伤'] = min(65, u.charges['幻境减伤'] + 15 if u.charges['幻境减伤'] else 35)
    elif u.soul == 2133 and u.memory['塞壬增加'] < 50:
        if not b.inflict(u, u, '麻痹', chance=0.01):
            u.memory['塞壬增加'] += 1
            n = u.memory['塞壬增加']
            for key in u.base:
                u.base[key] += n
            b.adjust_hp_stat(u, n, '塞壬增加')
    elif u.soul == 2168:
        u.temp['闪避'] += u.charges['米铃闪避'] / 4


def _ratio(u, v):
    return max(0, v.temp.get('精灵先制', v.temp['本招先制']))


def _scale(u):
    return 1 + (u.maxhp - u.hp) * 5 // (2 * u.maxhp)


def priority_bonus(b, u, mid):
    return max(0, 3 - (u.maxhp - u.hp) * 5 // u.maxhp)


def damage_bonus(b, u, v, c):
    if u.soul == 2169:
        return _scale(u) * 0.3
    if u.soul == 2168:
        return u.memory['米铃先攻'] / 4
    return u.temp['星徒增伤'] / 2


def use(b, u, v, c):
    if u.soul == 2103 and c.move.attack:
        c.floor = max(c.floor, v.maxhp * (40 + 5 * _ratio(u, v)) // 100)
    elif u.soul == 2145:
        u.temp['米蒂欧攻击' if c.move.attack else '米蒂欧属性'] = 1


def _random_zero(b, p, n):
    pool = [mid for mid, pp in p.pp.items() if pp]
    if pool:
        b.pp(p, -99, b.rng.sample(pool, min(n, len(pool))))


def opponent_used(b, u, c):
    if u.soul == 2168 and c.first:
        u.charges['米铃闪避'] = min(4, u.charges['米铃闪避'] + 1)
    elif u.soul == 1881 and not c.damage:
        _random_zero(b, c.user, 1)


def used(b, c):
    u, v = c.user, c.target
    if u.soul == 1881 and not c.damage:
        b.damage(u, v, v.maxhp // 3, '百分比')
    elif u.soul == 744:
        u.give('星域免物理' if c.move.attack else '星域免特殊', 1, later=True, removable=False)
        if u.temp['星域秒杀']:
            b.ko(u, v, instant=True)
            b.pp(u, -99)
            b.purge(u)
    elif u.soul == 777:
        b.heal(u, c.damage if c.crit else c.damage // 2, skill=False)
    elif u.soul == 2169:
        before = v.hp
        consume_corpse(b, v)
        if v.hp == before:
            b.inflict(u, v, '麻痹')
    elif u.soul == 2168 and c.first:
        u.memory['米铃先攻'] = min(4, u.memory['米铃先攻'] + 1)


def incoming_damage(b, u, v, kind, amount, c):
    if kind != '攻击':
        return amount
    if u.soul == 2103 and not (c and getattr(c, 'uncapped', False)):
        from .soul_group_b_early import _bypasses_cap

        if not _bypasses_cap(b, v, c):
            return min(amount, u.maxhp * max(0, 80 - 15 * _ratio(u, v)) // 100)
    if u.soul == 2018 and v.uid in ROBOTS and not b.attack_immunity_disabled(u):
        return 0
    if u.soul == 744:
        return amount * (10 - u.temp['星域减伤']) // 10
    if u.soul == 777:
        return amount * (100 - u.charges['幻境减伤']) // 100
    if u.soul == 2169:
        return amount * (10 - 3 * _scale(u)) // 10
    return amount


def dealt_damage(b, u, v, kind, loss, c):
    if kind == '攻击' and loss and v.hp:
        b.damage(u, v, 500 * (40 + 5 * _ratio(u, v)) // 100, '固定')


def received(b, u, v, kind, loss, c):
    if u.soul == 2018 and kind == '真实':
        u.shield += loss
        u.cover += loss
        _random_zero(b, v, 2)
    elif u.soul == 2103 and kind == '攻击':
        b.heal(u, 2 * (200 - max(0, 80 - 15 * _ratio(u, v))), skill=False)
    elif u.soul == 1711 and kind in ('攻击', '固定', '百分比'):
        u.temp['箫澈受伤'] = 1
        if loss >= 300:
            if kind == '攻击':
                u.charges['哀霆之声'] += 1
                b.damage(u, v, v.maxhp // 3, '百分比')
            else:
                b.grant_attack_immunity(u, 1)
                b.heal(u, u.maxhp // 3, skill=False)


def finish(b, u, v):
    if u.soul == 2127:
        if amount := v.temp['体力药剂标称值']:
            b.damage(u, v, 2 * amount, '真实')
    elif u.soul == 1711 and not u.temp['箫澈受伤']:
        purged = b.purge(v)
        if b.clear_stages(v) or purged:
            b.inflict(u, v, b.rng.choice(('麻痹', '害怕')))
    elif u.soul == 2168:
        if u.hp < v.hp:
            next_priority(b, u)
        elif u.hp > v.hp:
            b.inflict(u, v, '束缚')
    elif u.soul == 2145:
        if u.temp['米蒂欧攻击'] and b.chance(0.5):
            b.damage(u, v, 500, '固定')
        if u.temp['米蒂欧属性'] and b.chance(0.5):
            b.heal(u, 500, skill=False)


def after_turn(b, u, v):
    if not u.temp['实受攻击伤害']:
        b.heal(u, u.maxhp // 3, skill=False)


def leave(b, u, v, reason):
    if reason == '主动':
        side = b.party[u.side]
        side['帽子'] = min(4, side.get('帽子', 0) + 2)


def defeated(b, u, v):
    v.give('失先', 1, missed_window=True, removable=False)


def hat(b, dst):
    team = b.party[dst.side]
    if not team.get('帽子') or dst is not b.front(dst.side) or b.attack_immunity_disabled(dst):
        return False
    if (
        dst.value('禁换')
        or b.ghost_prison(dst)
        or {'瘫痪', '凝滞'}.intersection(dst.status)
        or not field_rules.can_switch(dst, b.enemy(dst))
    ):
        team['帽子'] -= 1
        return True
    return False


def consume_corpse(b, v):
    u = b.enemy(v)
    side = b.party[u.side]
    if not (side.get('奈落伏尸') and v is b.front(v.side) and u.hp and v.hp):
        return
    side['奈落伏尸'] -= 1
    v.charges['伏尸损失'] += b.drain(u, v, v.maxhp // 6, skill=False)


def successor(b, u, team):
    if debt := team.pop('伏尸结转', 0):
        owner = next((p for p in b.members(1 - u.side) if p.soul == 2169 and p.hp), None)
        if owner:
            b.drain(owner, u, debt, skill=False)


def peace_end(b):
    clocks = [team.get('和平对抗', 0) for team in b.party]
    for team, n in zip(b.party, clocks):
        if n:
            team['和平对抗'] = n - 1
    for side, n in enumerate(clocks):
        if n == 1 and clocks[1 - side] > 1:
            p = b.front(side)
            for target in tuple(b.members(side)):
                if target.hp:
                    loss = min(300, target.hp - int(target is not p))
                    if loss:
                        b.damage(b.front(1 - side), target, loss, '真实')


HOOKS = {
    744: dict(start=start, used=used, incoming_damage=incoming_damage),
    777: dict(start=start, incoming_damage=incoming_damage, used=used),
    1711: dict(received=received, finish=finish),
    1881: dict(start=start, used=used, opponent_used=opponent_used, damage_bonus=damage_bonus),
    2018: dict(enter=enter, received=received, incoming_damage=incoming_damage),
    2103: dict(
        use=use,
        received=received,
        dealt_damage=dealt_damage,
        incoming_damage=incoming_damage,
        defeated=defeated,
    ),
    2127: dict(enter=enter, post_ko=enter, defeated=enter, finish=finish),
    2133: dict(start=start),
    2145: dict(use=use, finish=finish),
    2161: dict(enter=enter),
    2168: dict(
        start=start,
        used=used,
        opponent_used=opponent_used,
        damage_bonus=damage_bonus,
        after_turn=after_turn,
        finish=finish,
        leave=leave,
    ),
    2169: dict(
        initialize=initialize,
        enter=enter,
        priority_bonus=priority_bonus,
        incoming_damage=incoming_damage,
        damage_bonus=damage_bonus,
        used=used,
    ),
}
