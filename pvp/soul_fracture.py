"""1746. Glossary 391–398 distinguishes the slot counter from the pet counter."""

from .soul_turns import next_priority

MARKS = {
    1394: (
        4169,
        1746,
        (1, 2),
        '首次散布致命印记并按技能消费，致命裂痕随队友阵亡增加，逐层影响非真实伤害、先制与登场免疫，战阶末比较体力',
        '散布概率分布、同一招三枚时是否同时扣气、多种增减伤相乘先后及不在场存续待核',
    )
}


def scatter(b, targets, count):
    slots = [(p, f'致命印记·{mid}') for p in targets if p.hp for mid in p.skills]
    totals = {p.slot: sum(p.memory[f'致命印记·{m}'] for m in p.skills) for p in targets}
    added = 0
    for _ in range(count):
        slots = [(p, k) for p, k in slots if totals[p.slot] < 5 and p.memory[k] < 3]
        if not slots:
            break
        p, k = b.rng.choice(slots)
        p.memory[k] += 1
        totals[p.slot] += 1
        added += 1
        b.note(p, f'{k} +1')
    return bool(added)


def enter(b, u, v):
    if u.entries == 1:
        team = [p for p in b.members(v.side) if p.hp]
        scatter(b, team, 15 if len(team) > 3 else 5)
    n = v.memory['致命裂痕']
    for name in ('免异常', '免弱化', '免暴伤', '免攻击')[: 2 + min(2, n)]:
        u.give(name, 1, removable=False)
    if n >= 3:
        v.give('封攻', 1, removable=False)


def start(b, u, v):
    u.temp['弑序初始体力'] = u.hp


def finish(b, u, v):
    initial = u.temp['弑序初始体力']
    if initial and u.hp > initial:
        u.give('锁回合', 2, removable=False)
    if u.hp < initial:
        next_priority(b, u)
    if u.low:
        for name in ('免固定', '免百分比'):
            u.give(name, 1, later=True, removable=False)


def defeat(b, u):
    u.memory.pop('致命裂痕', None)
    for mid in u.skills:
        u.memory.pop(f'致命印记·{mid}', None)
    v = b.enemy(u)
    if not v.hp or u.temp['主动退场']:
        return
    if any(p is not u and p.soul == 1394 and p.uid == 4169 and p.soul_eid == 1746 for p in b.members(u.side)):
        v.memory['致命裂痕'] = min(3, v.memory['致命裂痕'] + 1)
        b.note(v, '致命裂痕 +1')


def spend(b, u, mid):
    n = u.memory.pop(f'致命印记·{mid}', 0)
    if n == 2:
        b.pp(u, -1, [mid])
    return n


def after(b, c):
    u = c.user
    if c.fatal and u.hp and u.entries == c.user_entry and u is b.front(u.side):
        b.damage(c.target, u, u.maxhp // (7 - c.fatal), '真实', reason='致命印记')


HOOKS = {1394: dict(enter=enter, start=start, finish=finish)}
