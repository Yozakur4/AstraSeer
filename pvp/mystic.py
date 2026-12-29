"""神觉·米斯蒂克. Locks are carried by the opponent, not the field slot."""
from .catalog import STAGES
from .peak_terms import params, stage_change
from .terms import skill_args, status_name

_DREAM_TURNS, DREAM_POWER, _DREAM_CODE = params(37509, 2212)
DREAM_STATUS = status_name(_DREAM_CODE)
_DECAY_CHANCE, _DECAY_TURNS, *_DECAY = params(28808, 1428)
DECAY_AMOUNT, DECAY_KEYS = stage_change(_DECAY)
_DRAIN_TURNS, _DRAIN_DIVISOR, DRAIN_THRESHOLD, RESERVE_HEAL = params(28809, 2076)


def add_lock(b, v, n, turns=0, penalty=0):
    count = v.memory['蚩庸之锁']+n
    v.memory['蚩庸之锁'] = min(3, count)
    b.note(v, f'蚩庸之锁 {min(3,count)} 层')
    if count > 3 and turns:
        v.give('降先制', turns, penalty, later=True)


def enter(b, u):
    v = b.enemy(u)
    v.give('迷梦', 2, later=v.acted, removable=False)


def locked(u):
    return u.memory['蚩庸之锁'] and (not u.rival or u.rival.uid != 4676)


def respond(b, c):
    u, v = c.user, c.target
    if not b.change(u, -1, b.rng.sample(STAGES, 2)):
        v.temp['心盾'] = 1
    if c.move.attack:
        # 1878 and 28809/843 have separate durations. Use the engine's
        # independent, non-removable on-field bonus slot (4676 has no
        # entry bonus). The trigger is the opposing attack, not entry.
        v.give('登场先制' if b.rules_version >= 14 else '先制', 1, later=True, removable=False)
        v.give('必中', 1, later=True, removable=False)
    else:
        b.damage(v, u, u.maxhp//3, '百分比')
        u.charges['下击易伤'] = 1


def after_turn(b, u, v):
    if u.stay == 1 and not v.temp['选择技能']:
        add_lock(b, v, 2)


def hit(b, c):
    u, v, sid = c.user, c.target, c.id
    if sid == 24833:
        b.pp(v, -1)
        b.pp(u, 1)
        v.give('耗竭', 3, 2, missed_window=v.acted)
    elif sid == 24834:
        u.give('圣甲气魄', *skill_args(24834, 60, 2))
        u.give('免弱化', 4, missed_window=v.acted)
        u.give('穿限', 3, later=True)
    elif sid == 24835:
        b.change(u, 1, ('spa','spe','acc'))
        u.give('用招回复', 4, u.maxhp//3)
        u.give('免异常', 4, missed_window=v.acted)
    elif sid in (19473, 37510):
        party = b.party[u.side]
        cleared = b.purge(v)
        if sid == 37510:
            if cleared:
                b.inflict(u, v, status_name(*params(37510, 889)))
            percent, = params(37510, 2213)
            party['后继护盾'] = party['后继护罩'] = u.hp*percent//100
            add_lock(b, v, *params(37510, 2211))
            party['免异常次数'], = params(37510, 2148)
        else:
            party['免异常次数'], party['后继护盾'], party['后继封属'] = skill_args(19473, 904, 3)
        b.note(u, f'消耗剩余 {u.hp} 点体力，为后继精灵提供保护')
        b.sacrifice(u)
    elif sid == 19474:
        if b.clear_stages(v):
            v.give('禁疗', 3, missed_window=v.acted)
        u.give('免大伤', 2, 300, missed_window=v.acted)
        u.give('增伤', 2, 1, later=True)
    elif sid == 24836:
        if v.down:
            b.pp(v, -99, [b.rng.choice(list(v.pp))])
        b.change(v, -1)
        u.give('免异常', 5, missed_window=v.acted)
        u.give('先制', 2, 2, later=True)
    elif sid == 19475:
        b.inflict(u, v, '麻痹', chance=.3)
        b.inflict(u, v, '烧伤', chance=.2)
        if b.chance(.1):
            b.damage(u, v, 444, '固定')
        u.give('用招回复', 2, 250)
    elif sid == 24837:
        b.change(u, 1)
        u.give('摄魂', 4)
        u.give('属惫', 4, .75, missed_window=v.acted)
    elif sid == 19476:
        b.damage(u, v, v.maxhp*min(4,1+u.uses[sid])//10, '百分比')
        v.give('降先制', 1, 1, later=True)
    elif sid == 37509:
        chance, status, divisor = params(37509, 1471)
        if not (b.clear_stages(v) and b.inflict(u, v, status_name(status), chance=chance/100)):
            b.heal(u, u.maxhp//divisor)
        u.give('溃梦', _DREAM_TURNS, later=v.acted)
        u.give('增伤', *params(37509, 776), later=True)
    elif sid == 28808:
        u.give('弹控', *params(28808, 191), missed_window=v.acted)
        u.give('免弱化', *params(28808, 47), missed_window=v.acted)
        if v.down:
            chance, status = params(28808, 449)
            b.inflict(u, v, status_name(status), chance=chance/100)
        v.give('锁弱化', *params(28808, 1684), missed_window=v.acted)
        if b.chance(_DECAY_CHANCE/100):
            b.change(v, -1)
        u.give('心朽', _DECAY_TURNS)
    elif sid == 28809:
        boost, = params(28809, 1338)
        b.change(u, boost*(2 if v.down else 1))
        u.give('吸取', _DRAIN_TURNS, _DRAIN_DIVISOR)
        u.give('先制', *params(28809, 843), later=True)
        add_lock(b, v, *params(28809, 2211))
    elif sid == 37511:
        if b.purge(v):
            b.pp(v, -99, b.rng.sample(list(v.pp), *params(37511, 1114)))
        if b.reverse_down(u):
            b.pp(v, -99, b.rng.sample(list(v.pp), *params(37511, 907)))
        valid = [sid for sid in v.pp if v.pp[sid] and v.skills[sid].attack]
        b.pp(v, -99, b.rng.sample(valid, min(len(valid), v.memory['蚩庸之锁'])))
    else:
        return False
    return True


def used(b, c):
    u, v = c.user, c.target
    if u.value('摄魂'):
        b.heal(u, b.damage(u, v, v.maxhp//4, '百分比')*(2 if u.low else 1))


def verdict(b, c, ko):
    if ko and c.id == 37511 and c.allows(1827):
        b.party[c.target.side]['下一属性无效'], = params(37511, 1827)
