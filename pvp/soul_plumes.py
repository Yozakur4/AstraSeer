"""Rule 11. Snapshot full PP before costs and resolve team grants on actual switches."""

from .catalog import effectiveness, same_type
from .soul_fire import matches_status
from .soul_turns import next_priority
from .state import CONTROL, WEAK

MARKS = {
    871: (
        3567,
        1154,
        (1, 100, 3, 1),
        "体力比较弱化、按用招时弱化状态增伤或延迟吸取",
        "多次使用攻击的累计方式待核",
    ),
    1570: (
        4345,
        1929,
        (3, 2, 3, 1, 1, 600, 1),
        "按对方有无使用攻击给盾、回复、强化、先制或封属；高盾主动下场交接强化",
        "盾量取较大值及主动换下取样点待核",
    ),
    1581: (
        3631,
        1936,
        (300, 3, 100, 19, 1, 3, 1),
        "抵暴反弹百分比伤害，附真伤、回复、先制；被消强反制和强化吸取",
        "多段暴击逐段还是整招判定待核",
    ),
    1600: (
        4376,
        1961,
        (100, 300, 50, 1, 100, 1),
        "免弱化和异系伤害，攻击享有本系加成，技能不扣气，连续同类技能奖励",
        "风神与圣光庇护按常驻处理，间隔停手后是否断连待核",
    ),
    1720: (
        4507,
        2112,
        (1, 0),
        "入场按血量免异常或回血，攻击伤害以250为界决定次回合收益",
        "攻击无效时是否计入低伤待核",
    ),
    1729: (
        4517,
        2124,
        (1, 1, 5, 100, 300, 1, 500, 1),
        "每回合扣双方气生成盾罩，战阶末看烧伤和流血获得后续收益",
        "同时存在两种异常的触发和禁疗结算待核",
    ),
    1783: (
        4574,
        2177,
        (20, 50, 1, 1),
        "回合初满体力、克制和各技能满气快照，影响吸取、增伤、先制及扣气",
        "双方换属性后天敌取样点待核",
    ),
    1842: (
        4635,
        2240,
        (2, 1, 20, 1, 1, 1, 4, 1),
        "入场寄生流血并按回气回血，按异常种类减伤，控制缩时和枫落殇思",
        "濒死目标计数、异常同刻缩时和穿免范围待核",
    ),
    1864: (
        4589,
        2259,
        (1, 1, 200, 1),
        "入场烧伤，按双方烧伤锁强化或抵挡回复，攻击后附异常并吸取",
        "多段抵挡与吸取是否按种类独立待核",
    ),
    1867: (
        4663,
        2262,
        (100, 40, 40, 120, 1),
        "按在场攻击次数叠加增伤；战阶末判断实受攻击伤害，焚烬或次回合先制烧伤",
        "达到上限当次是否开始增加概率待核",
    ),
    1920: (
        4716,
        2336,
        (1, 0),
        "登场首回合限粉，按满气数先制；主动换下回体及后排回气，命中神祭和回合末超频",
        "超频合并时长、回气第一回合和麻痹判定次数待核",
    ),
    2024: (
        4834,
        2448,
        (1, 0),
        "攻击命中强化、必暴或减粉回复，暴击吸取和无效时额外反制",
        "无效且没有实际暴击判定时的结算待核",
    ),
}


def full(u):
    return tuple(mid for mid, pp in u.pp.items() if u.skills[mid].pp == pp and pp)


def enter(b, u, v):
    if u.soul == 1720:
        if u.hp == u.maxhp:
            u.give('免异常', 2, removable=False)
        else:
            b.heal(u, u.maxhp // 3, skill=False)
    elif u.soul == 1920:
        u.give('长老限粉', 1, removable=False)
        u.memory.pop('长老回气', None)
        if n := len(full(u)):
            # 1920 is an entry passive. Keep its clock separate from the
            # removable skill bonus of 28958 (843, glossary 313).
            u.give('登场先制' if b.rules_version >= 14 else '先制', n, removable=False)
    elif u.soul == 1864 and v.hp == v.maxhp:
        b.inflict(u, v, '烧伤', 1 + len(full(v)))
    elif u.soul == 1842:
        duration = 2 + sum(not p.hp for team in b.teams for p in team)
        for k in ('寄生', '流血'):
            b.inflict(u, u, k, duration)
        for p in (u, v):
            b.heal(p, max(0, b.pp(p, 99)) * 50, skill=False)


def leave(b, u, v, reason):
    if reason != '主动':
        return
    if u.soul == 1920:
        b.heal(u, u.shield + u.cover, skill=False)
        u.memory['长老回气'] = sum(pp == 0 for pp in u.pp.values())
    elif u.shield > 600:
        b.party[u.side]['圣心交接'] = {k: n for k, n in u.stages.items() if n > 0}


def team_after_turn(b, u, v):
    if u is not b.front(u.side) and u.hp and u.memory['长老回气']:
        u.memory['长老回气'] -= 1
        b.pp(u, 1)


def start(b, u, v):
    if u.soul == 1581:
        u.temp['狂剑吸取'] = bool(u.up)
    elif u.soul == 871 and u.hp < v.hp:
        b.change(v, -1)
    elif u.soul == 1783:
        u.temp['寂娆满气'] = full(u)
        if u.hp == u.maxhp:
            u.temp['寂娆吸取'] = 2 if effectiveness(v.element, u.element) > 1 else 1
        if v.hp == v.maxhp:
            u.temp['寂娆增伤'] = 2 if effectiveness(u.element, v.element) > 1 else 1
    elif u.soul == 1729:
        for p in (u, v):
            b.pp(p, -1)
        n = sum(max(0, p.skills[mid].pp - pp) for p in (u, v) for mid, pp in p.pp.items())
        for key in ('shield', 'cover'):
            old = getattr(u, key)
            setattr(u, key, max(old, min(500, old + 5 * n)))
    elif u.soul == 2024:
        b.change(u, 1, ('atk', 'acc'))
        if u.up:
            u.give('必暴', 1, removable=False)
        else:
            u.temp['重装抵御'] = 1


def immune(b, u, v, kind):
    return kind == '弱化'


def prevent_removal(b, u, v, kind):
    return kind == '强化' and matches_status(b, v, '烧伤')


def priority_bonus(b, u, mid):
    if u.soul == 1570:
        return 2 * int(bool(u.value('圣心先制')) and mid in u.skills and not u.skills[mid].attack)
    return int(mid in u.temp.get('寂娆满气', ()))


def skip_pp_cost(b, u, v, mid):
    return u.soul == 1600 or ('寂娆满气' in u.temp and mid not in u.temp['寂娆满气'])


def allow_zero_pp(b, u, v, mid):
    return u.value('枫落殇思')


def damage_bonus(b, u, v, c):
    if u.soul == 871:
        return int(bool(u.temp['魔钰强攻']))
    if u.soul == 1720:
        return u.value('拉托强攻')
    if u.soul == 1783:
        return u.temp['寂娆增伤'] / 2
    if u.soul == 1729:
        return u.value('铃熙强攻')
    return u.charges['凌虎增伤'] * 2 / 5


def boosts_cleared(b, u, v, removed):
    if not b.inflict(u, v, '瘫痪'):
        b.purge(v)
        b.party[v.side]['己方下次攻击必暴'] = 1


def incoming_damage(b, u, v, kind, amount, c):
    if u.soul == 1920 and kind in ('固定', '百分比') and u.value('长老限粉'):
        return min(amount, 70)
    if u.soul == 2024 and kind in ('固定', '百分比') and u.temp['重装抵御']:
        return amount * 3 // 10
    if kind in ('攻击', '固定', '百分比'):
        if u.soul == 1842:
            return amount * max(0, 5 - len(u.status)) // 5
        if u.soul == 1600 and u.value('风神减伤'):
            amount //= 2
    if kind == '攻击' and not b.attack_immunity_disabled(u):
        if u.soul == 1581 and c and c.crit:
            b.damage(u, v, amount, '百分比', reflected=True)
            b.damage(u, v, 300, '真实')
            b.heal(u, 300, skill=False)
            u.give('先制', 1, 3, later=True, removable=False)
            return 0
        if u.soul == 1864 and matches_status(b, u, '烧伤'):
            if u.hp < v.hp:
                b.heal(u, amount, skill=False)
            return 0
        if u.soul == 1600 and c and not same_type(v.element, c.move.element):
            return 0
    return amount


def opponent_use(b, u, v, c):
    if c.move.attack:
        u.temp['圣心受攻'] = 1
    return True


def use(b, u, v, c):
    if u.soul == 1600:
        kind = 1 if c.move.attack else 2
        u.temp['岚单次'] = u.charges['岚上招'] != kind
        u.charges['岚上招'] = kind
        if not u.temp['岚单次']:
            if kind == 2:
                u.give('风神减伤', 1, later=True, removable=False)
                u.give('先制', 1, later=True, removable=False)
            elif not b.inflict(u, v, '睡眠'):
                b.purge(v)
                b.drain(u, v, 300, skill=False)
    elif c.move.attack:
        if u.soul == 1581 and u.temp['狂剑吸取']:
            b.drain(u, v, v.maxhp // 3, skill=False)
        elif u.soul == 871:
            u.temp['魔钰强攻'] = bool(v.down)
            if not v.down:
                u.temp['魔钰吸取'] += 1
        elif u.soul == 1842 and u.value('枫落殇思'):
            c.thorn = c.uncapped = True
        elif u.soul == 1867:
            u.charges['凌虎增伤'] = min(3, u.charges['凌虎增伤'] + 1)
            if u.charges['凌虎增伤'] == 3:
                u.memory['凌虎焚烬'] = min(5, u.memory['凌虎焚烬'] + 1)
            if u.value('凌虎烧伤'):
                b.inflict(u, v, '烧伤')


def _offering(b, u, v, c):
    if c.invalid or c.missed or c.interrupted:
        return
    key = c.original_id or c.id
    if key not in u.pp or b.pp(u, -1, [key]) >= 0:
        return
    chance = min(1, max(0, u.skills[key].pp - u.pp[key]) / 5)
    if b.chance(chance):
        if '麻痹' in u.status:
            u.status['麻痹'] += 1
        else:
            b.inflict(u, u, '麻痹', 3)
        if not b.inflict(u, v, '麻痹', 3):
            b.damage(u, v, 70, '固定')
    else:
        b.damage(u, v, 70, '固定')


def used(b, c):
    u, v = c.user, c.target
    if u.soul == 1920:
        _offering(b, u, v, c)
        if u.value('登神日'):
            # Stop on failed PP debit. A PP floor cannot create an infinite loop.
            for _ in range(u.pp.get(c.pp_slot, 0)):
                before = u.pp[c.pp_slot]
                if not (u.hp and v.hp and before):
                    break
                _offering(b, u, v, c)
                if u.pp[c.pp_slot] >= before:
                    break
    elif c.move.attack:
        if u.soul == 1720:
            if u.value('拉托强攻'):
                b.inflict(u, v, '瘫痪')
            if u.value('拉托吸取'):
                b.drain(u, v, 250, skill=False)
            if c.damage < 250:
                u.give('拉托强攻', 1, later=True, removable=False)
            else:
                u.give('攻击先制', 1, later=True, removable=False)
                u.give('拉托吸取', 1, later=True, removable=False)
        elif u.soul == 1783:
            b.drain(u, v, v.maxhp * u.temp['寂娆吸取'] // 5, skill=False)
        elif u.soul == 1864:
            b.inflict(u, v, '失明' if matches_status(b, v, '烧伤') else '烧伤')
            if not c.damage or matches_status(b, u, '烧伤'):
                b.inflict(u, v, '焚烬')
            b.drain(u, v, 200 * len(v.status), skill=False)
        elif u.soul == 1729 and u.value('铃熙流血'):
            b.damage(u, v, 300, '固定')
        elif u.soul == 2024 and c.crit:
            b.drain(u, v, (v.maxhp // 3) * (2 if c.invalid else 1), skill=False)
            if c.invalid:
                b.party[v.side]['下一攻击无效'] = 1


def finish(b, u, v):
    if u.soul == 871:
        for _ in range(u.temp['魔钰吸取']):
            b.drain(u, v, v.maxhp // 3, skill=False)
    elif u.soul == 1729:
        burn = matches_status(b, v, '烧伤')
        if burn:
            u.give('铃熙强攻', 1, later=True, removable=False)
        if '流血' in v.status:
            u.give('铃熙流血', 1, later=True, removable=False)
        if not burn and '流血' not in v.status:
            v.give('禁疗', 2)
            # The formatted 1729 clause names the opponent for both effects.
            b.change(v if b.rules_version >= 14 else u, 1, ('def', 'spd', 'spe'))
    elif u.soul == 1842:
        weak = sum(k in WEAK for k in u.status)
        for k in tuple(u.status):
            if k in CONTROL:
                u.status[k] = max(u.turn + 1, u.status[k] - weak)
        if len(u.status) >= 4:
            b.purge(v)
            b.cleanse(u)
            u.give('枫落殇思', 1, later=True, removable=False)
    elif u.soul == 1570:
        if u.temp['圣心受攻']:
            u.shield = max(u.shield, u.maxhp // 3)
            b.heal(u, u.maxhp // 3, skill=False)
            u.give('圣心先制', 1, later=True, removable=False)
        else:
            u.shield = max(u.shield, v.maxhp // 3)
            b.change(u, 1, ('def', 'spd'))
            v.give('封属', 1, later=True, removable=False)
    elif u.soul == 1600 and u.temp['岚单次']:
        b.damage(u, v, 100, '真实')
    elif u.soul == 1867 and not v.temp['实受攻击伤害']:
        if not b.inflict(u, v, '焚烬', chance=0.5 + u.memory['凌虎焚烬'] / 10):
            next_priority(b, u)
            u.give('凌虎烧伤', 1, later=True, removable=False)


def turn_end(b, u, v):
    if u.temp['重装抵御']:
        b.heal(u, u.maxhp // 3, skill=False)


def after_turn(b, u, v):
    if '麻痹' in u.status or '超频' in u.status:
        turns = sum(u.remaining(stop) for stop in u.status.values())
        if turns:
            b.cleanse(u)
            b.inflict(u, u, '超频', turns)
            if '超频' in u.status:
                b.damage(u, u, min(max(0, u.hp - 1), 70 * u.remaining(u.status['超频'])), '真实')


HOOKS = {
    871: dict(start=start, use=use, finish=finish, damage_bonus=damage_bonus),
    1570: dict(opponent_use=opponent_use, finish=finish, leave=leave, priority_bonus=priority_bonus),
    1581: dict(incoming_damage=incoming_damage, boosts_cleared=boosts_cleared, start=start, use=use),
    1600: dict(
        immune=immune, skip_pp_cost=skip_pp_cost, incoming_damage=incoming_damage, use=use, finish=finish
    ),
    1720: dict(enter=enter, used=used, damage_bonus=damage_bonus),
    1729: dict(start=start, finish=finish, used=used, damage_bonus=damage_bonus),
    1783: dict(
        start=start,
        used=used,
        damage_bonus=damage_bonus,
        priority_bonus=priority_bonus,
        skip_pp_cost=skip_pp_cost,
    ),
    1842: dict(
        enter=enter, finish=finish, incoming_damage=incoming_damage, allow_zero_pp=allow_zero_pp, use=use
    ),
    1864: dict(enter=enter, incoming_damage=incoming_damage, prevent_removal=prevent_removal, used=used),
    1867: dict(use=use, damage_bonus=damage_bonus, finish=finish),
    1920: dict(
        enter=enter,
        incoming_damage=incoming_damage,
        leave=leave,
        team_after_turn=team_after_turn,
        used=used,
        after_turn=after_turn,
    ),
    2024: dict(start=start, incoming_damage=incoming_damage, turn_end=turn_end, used=used),
}
