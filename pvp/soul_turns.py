"""Rule 11. Entry, choice and turn clocks, reviewed against the pinned soul descriptions."""

from .catalog import STAGES

NEXT_PRIORITY = '魂印下回合先制'


def next_priority(b, u, *, removable=False):
    """A one-turn soul bonus must not replace the two skill turns of 843."""
    key = NEXT_PRIORITY if b.rules_version >= 14 else '先制'
    u.give(key, 1, later=True, removable=removable)


MARKS = {
    836: (
        3529,
        1121,
        (2, 3, 2, 1, 35, 50, 350, 1),
        "低血攻击吸取，高血属性先制和减伤，战阶末检查、回合结束后扣至350",
        "低体判定后对手更换与血量变化时机待核",
    ),
    1067: (
        3791,
        1366,
        (20, 30, 30, 50, 100, 3, 1),
        "攻击递增吸取与属性技能递增增伤，击败时消强、害怕或附伤",
        "增幅跨出场保留、缚神结界异常转换次序待核",
    ),
    1427: (
        4208,
        1798,
        (400, 400, 2, 100, 3, 2, 3, 1),
        "400攻伤上下两档失效、半血上下两档束缚、百分比伤害及恢复",
        "多段时按总伤害处理，恰好400暂不触发",
    ),
    1433: (
        4215,
        1804,
        (300, 300, 3, 1, 120, 100, 1, 1),
        "登场双盾与回血或弱化，首阶段任一盾消失焚烬，高威攻击触发烧伤、必暴和失败减PP",
        "叠盾来源区分与动态威力待核",
    ),
    1598: (
        4373,
        1959,
        (1, 50, 1, 3, 2, 1, 3, 1),
        "奇偶次选择攻击的先制、增伤与吸取，上回合未用攻击则免异常并按免疫次数在战阶末恢复",
        "切下后序号重置、其他免疫并存时的归属待核",
    ),
    1626: (
        4408,
        2012,
        (100, 1, 50, 1),
        "战阶末互换体力，较高时解除异常并沉默，较低时次回合先制与减伤",
        "交换超过双方上限时的截断及真伤例外待核",
    ),
    1719: (
        4505,
        2110,
        (1, 0),
        "削命中后按净能力变化触发寄生、拷贝、重置与阶段末吸取",
        "强化和弱化同时存在时净变化量口径待核",
    ),
    1733: (
        4521,
        2129,
        (50, 100, 50, 3, 1, 1),
        "攻击造成伤害前分别尝试害怕与冰封，失败强化下一次概率及本次伤害或吸取，击败异常目标累加先制",
        "多段和击败时异常已解除的时序待核",
    ),
    1747: (
        4535,
        2138,
        (1, 50, 3, 4, 1),
        "登场消强、害怕或束缚，主动换人后诡符、未强化减伤及强化回血",
        "双换时诡符目标及致命增伤乘区待核",
    ),
    1873: (
        4671,
        2273,
        (4, 1, 2, 1, 3, 1),
        "前后回合初血量比较，先制与必中或吸取。攻击命中吸取四项能力，属性命中按各槽吸取PP",
        "首回合比较、异长技能栏及同回合多次出招待核",
    ),
    2170: (
        3396,
        2573,
        (1, 0),
        "登场弱化成功时免弱化并封锁对方解除，失败时双方最优系别结算。高体先制增伤及失血过半恢复附伤",
        "弱化反转和成功登场后对方换人交互待核",
    ),
}


def inscribe(v, count=1):
    before = v.memory['诡符']
    v.memory['诡符'] = min(4, before + count)
    return before != v.memory['诡符']


def enter(b, u, v):
    if u.soul == 1747:
        if not (b.clear_stages(v) and b.inflict(u, v, '害怕')):
            b.inflict(u, v, '束缚')
    elif u.soul == 1433:
        u.shield += 300
        u.cover += 300
        u.charges['双盾入场'] = 1
        if u.hp == u.maxhp:
            b.change(v, -1)
        else:
            b.heal(u, u.maxhp // 3)
    elif u.soul == 2170:
        if b.change(v, -1):
            u.charges['厄难封锁'] = 1
        else:
            u.charges['厄难择系'] = 1


def immune(b, u, v, kind):
    return kind == '弱化' and u.charges['厄难封锁']


def selected(b, u, v, mid, other):
    if mid in u.skills and u.skills[mid].attack:
        u.charges['轮舞次数'] += 1
        u.temp['轮舞序号'] = u.charges['轮舞次数']


def start(b, u, v):
    if u.soul == 1873:
        u.temp['疾袭先制'] = int(u.hp >= u.memory.get('疾袭前体', u.hp))
        u.memory['疾袭前体'] = u.hp
    elif u.soul == 1598:
        if u.charges.get('轮舞攻击') != b.turn - 1:
            u.give('免异常', 1, removable=False)
            u.temp['轮舞免疫'] = 1
    elif u.soul == 1747:
        u.temp['诡魅削减'] = int(not u.up)
    elif u.soul == 2170:
        u.temp['厄难高体'] = int(u.hp > v.hp)
        u.temp['厄难初体'] = u.hp
    elif u.soul == 1719:
        b.change(v, -2, ('acc',))
        n = abs(sum(v.stages.values()))
        if n >= 2:
            b.inflict(u, v, '寄生')
        if n >= 6:
            direction = 1 if min(v.stages.values()) > 0 else -1 if max(v.stages.values()) < 0 else 0
            if direction:
                b.change(v, direction)
                for k in STAGES:
                    b.change(u, v.stages[k] - u.stages[k], (k,))
        if n >= 12:
            u.temp['可重置'] = 1
    elif u.soul in (836, 1427):
        u.temp['半血档'] = int(2 * u.hp > u.maxhp) - int(2 * u.hp < u.maxhp)
        u.temp['满体档'] = int(u.hp == u.maxhp)


def sure_hit(b, u, v, c):
    return bool(u.temp['疾袭先制'])


def status_immunity(b, u, v, status):
    if u.temp['轮舞免疫'] and u.value('免异常'):
        u.temp['免疫计数'] += 1
        return True


def priority_bonus(b, u, mid):
    m = u.skills.get(mid)
    if not m:
        return 0
    if u.soul == 1747:
        return u.charges['诡魅先制'] if m.attack else 0
    if u.soul == 1598 and m.attack:
        n = u.temp['轮舞序号'] or (u.charges['轮舞次数'] + 1)
        return -1 if n % 2 else 1
    if u.soul == 1733:
        return u.memory['涡锋先制']
    if u.soul == 836:
        return int(not m.attack and u.temp['半血档'] == 1)
    if u.soul == 1626:
        return int(m.attack and bool(u.value('魂换减伤')))
    if u.soul == 2170:
        return u.temp['厄难高体']
    return u.temp['疾袭先制']


def damage_bonus(b, u, v, c):
    return 0.5 * u.temp['厄难高体']


def extra_attack_reduction(b, u, v, c):
    if u.soul == 1747:
        return 0.5 * u.temp['诡魅削减']
    if u.temp['半血档'] > 0:
        return 0.5 if u.temp['满体档'] else 0.35
    return 0


def incoming_damage(b, u, v, kind, amount, c):
    if u.value('魂换减伤') and kind in ('攻击', '百分比', '固定'):
        return amount // 2
    return amount


def _priest(b, u, v, attack):
    if attack:
        rate = min(30, 20 + 5 * u.memory['祭司吸取'])
        u.memory['祭司吸取'] = min(2, u.memory['祭司吸取'] + 1)
        b.drain(u, v, v.maxhp * rate // 100, skill=False)
    else:
        rate = min(50, 30 + 10 * u.memory['祭司增伤'])
        u.memory['祭司增伤'] = min(2, u.memory['祭司增伤'] + 1)
        u.give('祭司下回合', 1, rate, later=True, removable=False)


def use(b, u, v, c):
    if u.soul == 1067:
        _priest(b, u, v, c.move.attack)
    elif c.move.attack:
        if u.soul == 1598:
            u.charges['轮舞攻击'] = b.turn
            if u.temp['轮舞序号'] % 2:
                c.multiplier *= 1.5
        elif u.soul == 836 and u.temp['半血档'] < 0:
            b.drain(u, v, v.maxhp // 3, skill=False)
        elif u.soul == 1427 and u.temp['半血档'] > 0:
            if not b.inflict(u, v, '束缚'):
                b.damage(u, v, v.maxhp // 3, '百分比')


def opponent_use(b, u, v, c):
    if c.move.attack and c.power > 120:
        if not b.inflict(u, v, '烧伤') and c.id in v.pp:
            b.pp(v, -1, [c.id])
        u.give('必暴', 2, removable=False)
        return True


def _reset(b, u, v):
    if u.temp['可重置']:
        for positive in (True, False):
            u.temp['重置等级'] += sum(b.clear_stages(v, positive).values())


def opponent_used(b, u, c):
    _reset(b, u, c.user)


def used(b, c):
    u, v = c.user, c.target
    if u.soul == 1719:
        _reset(b, u, v)
    elif u.soul == 1598 and c.move.attack and u.temp['轮舞序号'] and not u.temp['轮舞序号'] % 2:
        b.drain(u, v, v.maxhp // 3, skill=False)
    elif u.soul == 1873:
        if not (c.invalid or c.missed or c.interrupted or (c.hit_muted and not c.bypass)):
            if c.move.attack:
                keys = b.rng.sample(STAGES, 4)
                for k in keys:
                    if b.change(v, -1, (k,)):
                        b.change(u, 1, (k,))
            else:
                old = list(v.pp.values())
                b.pp(v, -2)
                for sid, before, now in zip(u.pp, old, v.pp.values()):
                    b.pp(u, before - now, [sid])
        if u.temp.get('疾袭先制') == 0:
            b.drain(u, v, v.maxhp // 3, skill=False)


def on_attack(b, u, v, c):
    if c.damage > 0 and c.damage != 400:
        v.give('封属' if c.damage < 400 else '封攻', 1, later=True, removable=False)
        return True


def before_impact(b, u, v, c):
    if u is c.user:
        if not b.inflict(u, v, '害怕', chance=1 if u.spend('涡锋害怕') else 0.5):
            u.charges['涡锋害怕'] = 1
            c.multiplier *= 2
            c.raw *= 2
    elif not b.inflict(u, v, '冰封', chance=1 if u.spend('涡锋冰封') else 0.5):
        u.charges['涡锋冰封'] = 1
        b.drain(u, v, v.maxhp // 3, skill=False)


def post_ko(b, u, v):
    if v.status:
        u.memory['涡锋先制'] += 1


def defeated_at(b, u, v):
    if (
        v.hp
        and not u.memory['消逝']
        and not u.temp['主动退场']
        and not (b.clear_stages(v) and b.inflict(u, v, '害怕'))
    ):
        b.damage(u, v, u.maxhp // 3, '固定')


def finish(b, u, v):
    if u.soul == 1747:
        if u.up:
            b.heal(u, u.maxhp // 3)
        if v.temp['已切换']:
            inscribe(v)
    elif u.soul == 1598 and u.temp['轮舞免疫']:
        if n := u.temp['免疫计数']:
            b.heal(u, u.maxhp * n // 3)
        else:
            b.pp(u, 2, [m.id for m in u.skills.values() if m.attack])
    elif u.soul == 1719 and u.temp['重置等级']:
        b.drain(u, v, u.temp.pop('重置等级') * 100, skill=False)
    elif u.soul == 2170 and 2 * u.hp < u.temp['厄难初体']:
        b.damage(u, v, b.heal(u, u.maxhp // 3), '百分比')
    elif u.soul == 1433 and u.spend('双盾入场') and not (u.shield and u.cover):
        b.inflict(u, v, '焚烬')
    elif u.soul == 836 and u.hp < v.hp and v.hp > 350:
        u.temp['幻世待扣'] = v.slot + 1
    elif u.soul == 1427 and u.temp['半血档'] < 0:
        b.damage(u, v, b.heal(u, u.maxhp // 3), '百分比')
    elif u.soul == 1626 and v.hp:
        a, d = u.hp, v.hp
        b.set_hp(u, min(u.maxhp, d), '体力交换', src=u, reason='派利尔')
        b.set_hp(v, min(v.maxhp, a), '体力交换', src=u, reason='派利尔')
        if u.hp > v.hp:
            b.inflict(u, v, '沉默')
            b.cleanse(u)
        elif u.hp < v.hp:
            u.give('魂换减伤', 1, later=True, removable=False)


def after_turn(b, u, v):
    if u.temp.pop('幻世待扣', 0) == v.slot + 1 and v.hp > 350:
        b.set_hp(v, 350, '直接扣除', src=u, reason='幻世')


def priest_bonus(b, u, v, c):
    return u.value('祭司下回合') / 100


HOOKS = {
    836: dict(
        start=start,
        priority_bonus=priority_bonus,
        extra_attack_reduction=extra_attack_reduction,
        use=use,
        finish=finish,
        after_turn=after_turn,
    ),
    1067: dict(use=use, defeated_at=defeated_at, damage_bonus=priest_bonus),
    1427: dict(start=start, on_attack=on_attack, use=use, finish=finish),
    1433: dict(enter=enter, opponent_use=opponent_use, finish=finish),
    1598: dict(
        selected=selected,
        start=start,
        priority_bonus=priority_bonus,
        use=use,
        used=used,
        finish=finish,
        status_immunity=status_immunity,
    ),
    1626: dict(finish=finish, priority_bonus=priority_bonus, incoming_damage=incoming_damage),
    1719: dict(start=start, used=used, opponent_used=opponent_used, finish=finish),
    1733: dict(before_impact=before_impact, post_ko=post_ko, priority_bonus=priority_bonus),
    1747: dict(enter=enter, start=start, extra_attack_reduction=extra_attack_reduction, finish=finish),
    1873: dict(start=start, priority_bonus=priority_bonus, sure_hit=sure_hit, used=used),
    2170: dict(
        enter=enter,
        start=start,
        priority_bonus=priority_bonus,
        damage_bonus=damage_bonus,
        finish=finish,
        immune=immune,
    ),
}
