"""Team-wide five-element marks and their entry, switch and defeat triggers."""
from . import primitives as fx
from .peak_terms import params
from .terms import status_name

GOLD, WOOD, WATER, ROCK = MARKS = ('金之肃革', '木之伸曲', '水之掩藏', '火土之烈岩')

_WEAK_CHANCE, _WEAK = params(38483, 2530)
_BIND_TURNS, _BIND = params(29419, 2529)
BIND_STATUS = status_name(_BIND)
_CHANCE, _SUBMIT, _PP = params(29419, 2533)
NEXT_STATUS = status_name(*params(29419, 2162))
_SWITCH_TURNS, _SWITCH_CHANCE, _SWITCH_STATUS = params(38485, 2040)
SWITCH_CHANCE, SWITCH_STATUS = _SWITCH_CHANCE/100, status_name(_SWITCH_STATUS)
_BOOST, = params(29420, 893)

HITS = {
    38483: (fx.inflict(status_name(_WEAK), _WEAK_CHANCE/100).otherwise(fx.cleanse()),
            fx.purge().then(fx.heal()),
            fx.clear().then(fx.inflict(status_name(*params(38483, 453)))),
            fx.undebuff().then(fx.charges('免异常', *params(38483, 1700)))),
    29419: (fx.give('弹控', *params(29419, 191), start=fx.ON_ACTION),
            fx.give('弹粉', *params(29419, 1818), start=fx.ON_ACTION),
            fx.give('五门', _BIND_TURNS, start=fx.ON_ACTION),
            fx.inflict(status_name(_SUBMIT), _CHANCE/100).otherwise(fx.pp(_PP)),
            fx.charges('继任臣服', 1)),
    29420: (fx.full().then(fx.change(2*_BOOST)).otherwise(fx.change(_BOOST)),
            fx.LIFESTEAL, fx.give('五影', *params(29420, 1027)),
            fx.charges('穿免攻', *params(29420, 1926)),
            fx.give('先制', *params(29420, 843), start=fx.NEXT)),
}


def active(b, side, key):
    return b.party[side].get(key, 0) >= b.turn


def mark(b, side, key, *, entry_turn=None):
    owner = side if key in (GOLD, ROCK) else 1-side
    if any(u.uid == 4930 for u in b.members(owner)):
        # 2125, glossary 355. A replacement can enter on the next turn while
        # the battle is still closing this one. A second trigger cannot shorten it.
        start = entry_turn if b.rules_version >= 14 and entry_turn is not None else b.turn
        previous = b.party[side].get(key, 0)
        expires = max(previous, start + 4) if b.rules_version >= 14 else start + 4
        if previous != expires:
            b.party[side][key] = expires
            b.note(b.front(side), '阵营获得'+key)


def count(b):
    return sum(any(active(b, side, k) for side in (0, 1)) for k in MARKS)


def resistance(b, u, status):
    if active(b, u.side, ROCK):
        stats = {key: n for key, n in u.resist.items() if key not in ('固定', '百分比', '暴击')}
        if stats and stats.get(status, 0) > 0:
            top = max(stats.values())
            if u.resist[status] == top and list(stats.values()).count(top) == 1:
                return 100
    return u.resist[status]


def enter(b, u):
    v = b.enemy(u)
    for key in MARKS:
        mark(b, u.side if key in (GOLD, ROCK) else v.side, key, entry_turn=u.turn)
    # 2125 的“每未触发 1 种”暂按本次登场内累加，跨次登场不叠加，待实战核对。
    failures = 0
    for op in (lambda: b.purge(v), lambda: b.clear_stages(v), lambda: b.cleanse(u))[:count(b)]:
        if not op():
            b.heal(u, 100, skill=False)
        elif not b.inflict(u, v, b.rng.choice(('麻痹', '感染', '冰封', '焚烬', '石化'))):
            failures += 1
    if failures:
        v.give('技能无效', 1 if b.legacy_replay else failures, later=v.acted, removable=False)


def start(b, u):
    if u.memory.pop('降魔回体', 0):
        divisor, percent = params(38485, 2528)
        u.charges['降魔附伤'] = b.heal(u, u.maxhp//divisor)*percent//100


def hit(b, c):
    if fx.hit(b, c, HITS):
        return True
    u, v, sid = c.user, c.target, c.id
    if sid == 38484:
        u.give('五圣', *params(38484, 2316), later=v.acted)
        amount, = params(38484, 2171)
        levels = sum(-x for x in u.stages.values() if x < 0)
        b.drain(u, v, levels*amount*(2 if v.up else 1), '固定')
    elif sid == 38485:
        side = b.party[u.side]
        step, amount, cap = params(38485, 2532)
        n = min(v.maxhp*cap//100, side.get('场下受伤', 0)//step*amount, v.hp)
        if n:
            b.set_hp(v, v.hp-n, '扣除体力', src=u)
            if not v.hp:
                b.blessing(v)
            for p in b.teams[u.side]:
                if p is not u:
                    b.heal(p, n)
        per, duration = params(38485, 2527)
        remaining = sum(max(0, party.get(k, 0)+1-b.turn) for party in b.party for k in MARKS)
        rounds = remaining//per*duration
        if rounds:
            side['五行免粉'] = b.turn+rounds-1
        b.party[v.side]['切换臣服'] = b.turn+_SWITCH_TURNS
    else:
        return False
    return True


def used(b, c):
    u, v = c.user, c.target
    if c.id == 29419 and c.invalid:
        turns = 2 + (u.hp*2 > u.maxhp)
        b.heal(u, u.maxhp*(2 if u.low else 1)//3)
        v.give('封属' if b.legacy_replay else '属性命中失效', turns, missed_window=v.acted)
    if u.value('吸取') and u.hp == u.maxhp:
        for p in b.teams[u.side]:
            if p is not u:
                b.heal(p, 100)
    if u.value('五影') and not u.up:
        b.damage(u, v, u.value('五影'), '固定')
    if c.move.attack:
        b.damage(u, v, u.charges.pop('降魔附伤', 0), '百分比')


def verdict(b, c, ko):
    if ko:
        if c.user.spend('继任臣服'):
            b.party[c.target.side]['继任臣服'] = True
        if c.id == 38485 and c.allows(2528):
            c.user.memory['降魔回体'] = 1
