"""Rule 11. Shared moons (531/532), timed domains and ailment-based passives."""

from .catalog import effectiveness
from .oracle import draw
from .soul_turns import next_priority
from .state import CONTROL, RESTRICT, WEAK, control_names
from .trial_extra_c_common import FEMALE


MARKS = {
    750: (
        3434,
        1034,
        (50, 3, 1, 3, 150, 1),
        "起手随机异常，失败时阶段末回复和先制，高体重设异常时长，按异常数吸取",
        "随机异常池及附加状态计数待核",
    ),
    1091: (
        3816,
        1399,
        (40, 80, 50, 3, 15, 1, 1),
        "攻击暴击率逐次提升至80%，双方攻击分开判睡眠并叠加失败补偿",
        "反弹睡眠及概率跨出场保留待核",
    ),
    1577: (
        4353,
        1937,
        (100, 2, 3, 1, 1, 1),
        "按双方先手限制次回合先制，己方先手增伤与命中前吸取，低体强化与先制",
        "只换人一方的出手顺序、属性技能未命中待核",
    ),
    1580: (
        4184,
        1935,
        (2, 1, 500, 500, 20, 500, 500, 1),
        "按对方500体力激活机械或次元领域，主动入场耗气20倍、出手前扣气，阶段末先制或吸血，届满双盾",
        "双领域、强行重开与战阶末或回合末触发点待核",
    ),
    1606: (
        4387,
        1970,
        (1, 1, 3, 3, 100, 1),
        "有异常先制加一，否则减气。回合末按零PP槽数恢复附伤或消回合沉默",
        "封印技能的空槽计数待核",
    ),
    1725: (
        4511,
        2114,
        (1, 60, 100, 30, 6, 300, 1),
        "登场双方强化，等级差时命中前复制并凝滞、攻后加罩，阶段末按盾增伤、扣盾与诛罚",
        "吸收盾来源及先制相互封顶待核",
    ),
    1763: (
        4553,
        2157,
        (3, 1, 60, 5, 1, 1, 1),
        "登场双方混乱、记录并转换下次异常，攻击后回放，按总时长回复、春啼清除弱化与换人异常",
        "多个异常先后顺序和非限制类随机池待核",
    ),
    1838: (
        4632,
        2233,
        (10, 1, 4, 30, 1, 1),
        "回合初解除异常提升体力上限与全属性，使用技能后血差附伤或异常",
        "上限递增基数、第四次后解控及重置待核",
    ),
    1895: (
        4693,
        2295,
        (1, 33, 1, 1, 100, 1000, 1),
        "首登一次攻击免疫、火系解除，按双方异常数减伤与尝试异常，未触发提升血量上限",
        "混合火属性及减伤上限、叠加抗性待核",
    ),
    2006: (
        4814,
        2431,
        (1, 0),
        "非雌性对手的粉伤减免，克制关系触发除法、回气、反转、流血、回血，保护场下不满血成员",
        "零倍数、临时系别和强制体力变更待核",
    ),
    2019: (
        4829,
        2441,
        (30, 50, 3, 10, 1),
        "登场麻痹免疫，免疫时消回合清强，回合初先制、增伤与回复。按免疫及转换次数叠加吸取",
        "属性替代异常和同时免疫的计数待核",
    ),
    2110: (
        4147,
        2522,
        (1, 0),
        "双月按回合初低体、回合末高体转移，同侧各暂停三回合。攻后吸取与冰封、先制压制和血差分档",
        "同体保留原主、双方月冕及场下效果目标例外待核",
    ),
}


def initialize(b, u, v):
    if u.soul == 2110:
        # One pair per battle, even with two issuers. No team owns either on creation.
        for party in b.party:
            party.setdefault('双月', 1)
    if u.soul == 2006:
        b.party[u.side]['娜诺'] = u.slot + 1


def owns(b, side, name):
    return bool(b.party[side].get(name))


def move_moon(b, name):
    if not b.party[0].get('双月') or b.party[0].get('双月锁定'):
        return
    front = [b.front(i) for i in (0, 1)]
    if not all(p.hp for p in front) or front[0].hp == front[1].hp:
        return
    if b.party[0].get(name + '停转', 0) >= b.turn:
        return
    destination = int(front[1].hp < front[0].hp) if name == '寒月' else int(front[1].hp > front[0].hp)
    b.party[1 - destination].pop(name, None)
    b.party[destination][name] = 1
    b.note(front[destination], '获得' + name)
    if owns(b, destination, '寒月') and owns(b, destination, '血月'):
        b.party[0][name + '停转'] = b.turn + 3


def bench_guard(b, u):
    slot = b.party[u.side].get('娜诺', 0)
    if slot and u is not b.front(u.side) and 0 < u.hp < u.maxhp:
        p = b.teams[u.side][slot - 1]
        return p.hp > 0 and not p.memory['消逝']
    return False


def domain(u):
    return u.value('机械领域') or u.value('次元领域')


def enter(b, u, v):
    if u.soul == 1580:
        u.effects.pop('机械领域', None)
        u.effects.pop('次元领域', None)
        u.give('机械领域' if v.hp > 500 else '次元领域', 3, removable=False)
    elif u.soul == 1763:
        u.marks.pop('春啼记录', None)
        b.inflict(u, u, '混乱', 2)
        b.inflict(u, v, '混乱', 2)
        u.charges['春啼待录'] = 1
    elif u.soul == 1895 and u.entries == 1:
        u.charges['孢子守护'] = 1
    elif u.soul == 1725:
        b.change(u, 1)
        b.change(v, 1)
    elif u.soul == 2019 and (turns := u.hp * 10 // (3 * u.maxhp)):
        u.give('绝缘', turns, removable=False)


def start(b, u, v):
    if u.soul == 2110:
        u.temp['月冕初体'] = u.hp
    elif u.soul == 2006 and v.uid not in FEMALE:
        u.temp['娜诺抗性'] = 60 if v.up else 30
    elif u.soul == 1838 and u.memory['卡威治'] < 4 and b.cleanse(u):
        u.memory['卡威治'] += 1
        b.adjust_hp_stat(u, u.maxhp // 10, '卡威治', raise_current=False)
        b.change(u, 1)
    elif u.soul == 1895:
        u.temp['孢子减伤'] = min(100, 33 * len(v.status))
        for _ in range(len(u.status)):
            if not b.inflict(u, v, b.rng.choice(('中毒', '寄生', '感染'))) and u.memory['孢子上限'] < 10:
                u.memory['孢子上限'] += 1
                b.adjust_hp_stat(u, 100, '孢子', raise_current=False)
    elif u.soul == 2019:
        u.temp['甲虫增伤'] = int(not v.up)
        u.temp['甲虫先制'] = int(
            not any(e.removable and e.start <= v.turn < e.stop for e in v.effects.values())
        )
    elif u.soul == 1606:
        if v.status:
            u.temp['坦普瑞先制'] = 1
        else:
            b.pp(v, -1)
    elif u.soul == 750:
        if not (b.chance(0.5) and b.inflict(u, v, draw(b, u, CONTROL + tuple(sorted(WEAK)), 1)[0])):
            u.temp['奥丁失败'] = 1


def priority_bonus(b, u, mid):
    return u.temp['坦普瑞先制'] if u.soul == 1606 else u.temp['甲虫先制']


def priority_cap(b, u, v, own_priority):
    if u.value('不破诛罚'):
        return own_priority


def damage_bonus(b, u, v, c):
    if u.soul == 1577:
        return int(c.first)
    if u.soul == 1725:
        return u.value('南霜增伤')
    return 0.5 * u.temp['甲虫增伤']


def extra_attack_reduction(b, u, v, c):
    if u.soul == 1763:
        return 0 if u.marks.get('春啼记录') else 0.3
    return u.temp['孢子减伤'] / 100


def machine_cap(b, u, v, amount, c, percent):
    """Glossary 126. Both Bedivere marks limit attack damage during the domain."""
    from .soul_group_b_early import _bypasses_cap

    if b.rules_version >= 14 and _bypasses_cap(b, v, c):
        return amount
    return min(amount, u.maxhp * percent // 100)


def incoming_damage(b, u, v, kind, amount, c):
    if kind == '攻击':
        if u.soul == 1580 and u.value('机械领域'):
            return machine_cap(b, u, v, amount, c, 40)
        if u.soul == 2110 and not owns(b, u.side, '血月') and c and c.move.priority > 0:
            return amount // 2
    return amount


def before_extra_damage(b, u, v, kind, amount):
    if kind in ('固定', '百分比'):
        return amount * (100 - u.temp['娜诺抗性']) // 100


def blocks_status(b, u, v, status):
    return bool((status == '麻痹' and u.value('绝缘')) or u.charges['甲虫计数'] >= 4)


def status_immunity(b, u, v, status):
    u.charges['甲虫计数'] = min(4, u.charges['甲虫计数'] + 1)
    if status == '麻痹' and u.value('绝缘'):
        b.purge(v)
        b.clear_stages(v)
    return True


def _sleep(b, u, v, own):
    key = '噬梦出手' if own else '噬梦受攻'
    bonus = u.charges.pop(key, 0)
    if not b.inflict(u, v, '睡眠', chance=min(1, (50 + bonus) / 100)):
        u.charges[key] = min(50, bonus + 15)
        if own:
            b.drain(u, v, v.maxhp // 3, skill=False)
        else:
            b.change(v, -1)


def use(b, u, v, c):
    if u.soul == 1580:
        if c.first:
            b.pp(v, -2)
        elif choices := [m for m, value in v.pp.items() if value]:
            b.pp(v, -99, [b.rng.choice(choices)])
    elif u.soul == 2006 and effectiveness(u.element, v.element) == 1:
        if not b.inflict(u, v, '流血'):
            b.purge(v)
    elif u.soul == 1091 and c.move.attack:
        u.temp['噬梦暴击'] = min(80, 40 + 10 * u.charges['噬梦次数'])
        u.charges['噬梦次数'] = min(4, u.charges['噬梦次数'] + 1)
        _sleep(b, u, v, True)
    elif u.soul == 750 and c.move.attack and v.status:
        b.drain(u, v, 150 * len(v.status), skill=False)


def opponent_use(b, u, v, c):
    if u.soul == 1577 and c.first:
        v.give('花寅失先', 1, later=True, removable=False)
    elif u.soul == 1091 and c.move.attack:
        _sleep(b, u, v, False)
    elif u.soul == 1895 and c.move.attack and '火' in c.move.element:
        u.charges.pop('孢子守护', None)


def before_impact(b, u, v, c):
    if u.soul == 1577:
        if c.first and 2 * v.hp > v.maxhp:
            b.drain(u, v, v.maxhp // 3, skill=False)
    elif c.move.attack and u.stages != v.stages:
        u.temp['南霜复制'] = c.id
        changed = False
        for k, n in v.stages.items():
            if n > 0:
                changed |= b.change(u, n, (k,))
        if changed:
            b.inflict(u, u, '凝滞')
            b.inflict(u, v, '凝滞')


def used(b, c):
    u, v = c.user, c.target
    if u.soul == 1838:
        if u.hp > v.hp:
            b.damage(u, v, (u.hp - v.hp) * 3 // 10, '百分比')
        elif v.hp > u.hp:
            b.inflict(u, v, b.rng.choice(('烧伤', '冻伤', '中毒')))
    elif not c.move.attack:
        return
    elif u.soul == 2110:
        if owns(b, u.side, '血月'):
            b.drain(u, v, v.maxhp * 3 // 10, skill=False)
        if owns(b, u.side, '寒月'):
            b.inflict(u, v, '冰封')
    elif u.soul == 2019:
        b.drain(u, v, v.maxhp * (2 + u.charges['甲虫计数']) // 10, skill=False)
    elif u.soul == 1763 and u.marks.get('春啼记录'):
        if not b.inflict(u, v, u.marks['春啼记录']):
            v.give('封属', 2, missed_window=v.acted, removable=False)
    elif u.soul == 1725 and u.temp.pop('南霜复制', None) == c.id:
        u.cover += 60 * sum(max(0, n) for n in v.stages.values())


def _bird(b, u, v):
    turns = sum(max(0, stop - p.turn) for p in (u, v) for stop in p.status.values())
    if turns:
        b.heal(u, turns * 60, skill=False)
    if turns > 5:
        n = b.cleanse(u) + b.cleanse(v)
        b.change(v, -n)
        u.charges['春啼回合'] = b.turn + 1
        u.charges['春啼数量'] = n


def enemy_entry(b, u, v):
    if u.charges.get('春啼回合') == b.turn:
        pool = sorted((set(CONTROL) | WEAK) - RESTRICT)
        n = min(len(pool), u.charges.pop('春啼数量', 0))
        for name in draw(b, u, pool, n):
            if b.inflict(u, v, name) and (record := u.marks.pop('春啼记录', None)):
                b.inflict(u, v, record)


def finish(b, u, v):
    if u.soul == 2110:
        original = u.temp.get('月冕初体', u.hp)
        if u.hp > original:
            b.cleanse(u)
            b.change(u, 1)
        elif u.hp < original:
            b.inflict(u, v, '渐冻')
            u.give('先制', 1, 1, later=True, removable=False)
        else:
            b.pp(u, 1)
    elif u.soul == 2006 and effectiveness(u.element, v.element) > 1:
        b.pp(u, 2)
        b.reverse_up(v)
    elif u.soul == 1577 and u.hp < v.hp:
        b.change(u, 1)
        next_priority(b, u)
    elif u.soul == 1580 and domain(u):
        if u.temp['实受攻击伤害']:
            if u.value('机械领域'):
                u.give('先制', 1, 2, later=True, removable=False)
            else:
                b.drain(u, v, v.maxhp // 3, skill=False)
        if any(u.value(k) and u.effects[k].stop == u.turn + 1 for k in ('机械领域', '次元领域')):
            u.shield += 500
            u.cover += 500
    elif u.soul == 1763:
        _bird(b, u, v)
    elif u.soul == 1725:
        n = v.shield
        if n >= 30:
            u.give('南霜增伤', 1, n // 30 * 6 / 100, later=True, removable=False)
        if n >= 300:
            b.consume_shield(v)
            v.shield += n - 300
            u.give('不破诛罚', 1, later=True, removable=False)
            b.cleanse(u, control_names(b))
            u.give('免控制类异常', 2, removable=False)
    elif u.soul == 2019 and u.temp['甲虫增伤'] and u.temp['甲虫先制']:
        b.heal(u, u.maxhp // 3, skill=False)
    elif u.soul == 750:
        if u.temp['奥丁失败']:
            b.heal(u, u.maxhp // 3, skill=False)
            u.give('先制', 1, later=True, removable=False)
        if u.hp > v.hp:
            for name in v.status:
                v.status[name] = v.turn + 3


def turn_end(b, u, v):
    empty = sum(n == 0 for n in u.pp.values())
    if empty:
        b.pp(u, 1)
        b.damage(u, v, b.heal(u, u.maxhp // 3, skill=False), '百分比')
        if empty >= 3:
            b.purge(v)
            b.inflict(u, v, '沉默')


def after_turn(b, u, v):
    if effectiveness(u.element, v.element) < 1:
        b.heal(u, u.maxhp // 3, skill=False)


HOOKS = {
    750: dict(start=start, finish=finish, use=use),
    1091: dict(use=use, opponent_use=opponent_use),
    1577: dict(
        opponent_use=opponent_use, damage_bonus=damage_bonus, before_impact=before_impact, finish=finish
    ),
    1580: dict(enter=enter, use=use, incoming_damage=incoming_damage, finish=finish),
    1606: dict(start=start, priority_bonus=priority_bonus, turn_end=turn_end),
    1725: dict(
        enter=enter,
        before_impact=before_impact,
        used=used,
        finish=finish,
        priority_cap=priority_cap,
        damage_bonus=damage_bonus,
    ),
    1763: dict(
        enter=enter,
        extra_attack_reduction=extra_attack_reduction,
        used=used,
        finish=finish,
        enemy_entry=enemy_entry,
    ),
    1838: dict(start=start, used=used),
    1895: dict(
        enter=enter, start=start, extra_attack_reduction=extra_attack_reduction, opponent_use=opponent_use
    ),
    2006: dict(
        start=start,
        before_extra_damage=before_extra_damage,
        after_turn=after_turn,
        finish=finish,
        use=use,
        initialize=initialize,
    ),
    2019: dict(
        enter=enter,
        start=start,
        blocks_status=blocks_status,
        status_immunity=status_immunity,
        finish=finish,
        used=used,
        priority_bonus=priority_bonus,
        damage_bonus=damage_bonus,
    ),
    2110: dict(initialize=initialize, start=start, finish=finish, incoming_damage=incoming_damage, used=used),
}
