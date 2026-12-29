"""Signed threshold and party listeners for marks 976, 1605 and 1751."""

from .soul_turns import next_priority
from .trial_extra_i_common import acted

MARKS = {
    976: (
        3697,
        1272,
        (1, 5, 50, 1, 50, 100, 1, 1),
        '速度学习力及额外速度折算体力，阵亡数提高先制，高血免异常低血减攻固伤并尝试弱化',
        '面板已含体力时保持原值。速度受性格修正时取整及非刻印额外速度来源待核',
    ),
    1605: (
        4386,
        1963,
        (1, 3, 1),
        '幻境浪潮每十回合分精灵累计缔结印记，分档双倍耗气、降低输出和禁疗转伤。高低血线和回合前后体力比较',
        '中途阵亡或复活的累计窗口、体力变化与其他战阶末效果的先后待核',
    ),
    1751: (
        4541,
        2142,
        (300, 2, 1, 200, 1),
        '登场护罩存续时免异常，受攻降速并束缚或强化，未击败弱化对象则害怕，击败追加护罩和抵挡',
        '额外护罩和初始护罩的扣除顺序、击败追加量及与换人的先后待核',
    ),
}


def speed(b, u, v):
    if gain := u.speed_hp:
        b.adjust_hp_stat(u, gain, '速度修正体力')


def wind_start(b, u, v):
    if u.hp == v.hp:
        return
    if u.hp > v.hp:
        u.give('免异常', 1, removable=False)
        if not b.chance(0.5):
            return
    else:
        u.give('减伤', 1, 0.5, removable=False)
        u.give('擎空固减', 1, removable=False)
    b.change(v, -1)


def priority(b, u, mid):
    return min(5, sum(int(not p.hp and not p.reserve) + p.memory['咽咎尸骸'] for p in b.members(u.side)))


def wind_reduction(b, u, v, kind, amount):
    if kind == '固定' and u.value('擎空固减'):
        return amount // 2


def tide_count(b, u, v):
    # Every slot gets the same ten-turn accounting period. Bench time is zero.
    state = b.party[u.side]
    if state.get('浪潮上次记账') == b.turn:
        return
    state['浪潮上次记账'] = b.turn
    if u.hp:
        v.memory['浪潮在场'] += 1
    if b.turn % 10 == 0:
        for p in b.members(v.side):
            n = p.memory.pop('浪潮在场', 0)
            p.memory['缔结印记'] = n if u.hp else 0


def tide_start(b, u, v):
    u.temp['缔笙对方体力'] = v.hp
    u.temp['缔笙观察'] = (v.slot, v.entries)
    n = v.memory['缔结印记']
    if n:
        v.give('耗竭双倍', 1)
    if n >= 3:
        v.give('浪潮减伤', 1, n, removable=False)
    if n >= 7:
        v.give('印记转伤', 1, 3, removable=False)
    u.give('免异常' if u.hp == u.maxhp else '无视强化', 1, removable=False)


def tide_finish(b, u, v):
    if u.temp['缔笙观察'] != (v.slot, v.entries):
        return
    if v.hp <= u.temp['缔笙对方体力']:
        next_priority(b, u)
    if v.hp >= u.temp['缔笙对方体力']:
        b.heal(u, u.maxhp // 3, skill=False)


def shield(b, u, v):
    u.cover += MARKS[1751][2][0]
    u.charges['原护罩'] = 1


def shield_broken(b, u, v, kind):
    if kind == '罩':
        u.charges.pop('原护罩', None)


def guard_start(b, u, v):
    if u.cover and u.charges['原护罩']:
        u.give('免异常', 1, removable=False)
        u.give('原护罩反制', 1, removable=False)


def opponent_used(b, u, c):
    v = c.user
    if not c.bonus and c.move.attack and v.hp and u.value('原护罩反制'):
        b.change(v, -2, ('spe',))
        if any(e.removable and v.value(k) for k, e in v.effects.items()):
            b.change(u, 1)
        else:
            b.inflict(u, v, '束缚')


def verdict(b, c, ko):
    u, v = c.user, c.target
    if not ko and v.hp and v.down and b.enemy(u) is v:
        b.inflict(u, v, '害怕', later=acted(v))


def victory(b, u, v):
    shield(b, u, v)
    u.charges['免攻'] = 1


HOOKS = {
    976: dict(initialize=speed, start=wind_start, before_extra_damage=wind_reduction, priority_bonus=priority),
    1605: dict(team_after_turn=tide_count, start=tide_start, finish=tide_finish),
    1751: dict(
        enter=shield,
        shield_broken=shield_broken,
        start=guard_start,
        opponent_used=opponent_used,
        verdict=verdict,
        post_ko=victory,
    ),
}
