"""Compile backpack choices into the public text simulator's member format.

Pass suit and title as team equipment. If the team also carries a selectable
eye, compile with bake_eye=False so its bonus is applied only at battle setup.
"""
from collections import Counter

from . import catalog, equipment, unit_rules


def _lookup(table, code, kind):
    if type(code) is not int or code <= 0:
        raise ValueError(f'{kind}编号须为正整数。')
    if code not in table:
        raise ValueError(f'背包图鉴未收录{kind} {code}。')
    return table[code]


def _add_stats(total, row):
    stats = row.get('stats')
    if (not isinstance(stats, dict) or not stats.keys() <= catalog.NAMES.keys()
            or any(type(value) is not int for value in stats.values())):
        raise ValueError('刻印和目镜只能提供六维面板的固定整数加成。')
    for stat, value in stats.items():
        total[stat] += value


def _catalog():
    try:
        from . import bag_catalog
    except ImportError as exc:
        raise ValueError('缺少背包图鉴，无法核对刻印与目镜。') from exc
    return bag_catalog


def _bonuses(uid, marks, eye, suit, bake_eye):
    if not isinstance(marks, list) or len(marks) > 3:
        raise ValueError('刻印须为编号列表，每只精灵最多装备 3 枚。')
    if type(eye) is not int or eye < 0:
        raise ValueError('目镜编号须为非负整数。')
    if suit == 387 and eye:
        # SeerAPI equip 1300769, part_type 1.
        raise ValueError('腐蚀者面具已占用目镜位置，请卸下外置目镜或更换套装。')
    if not marks and not eye:
        return {}
    items = _catalog()
    total = dict.fromkeys(equipment.STATS, 0)
    try:
        table = items.marks() if marks else {}
        eyes = items.eyes() if eye else {}
    except OSError as exc:
        raise ValueError('无法读取背包图鉴，请检查本地刻印和目镜数据。') from exc
    counts = Counter()
    exclusive = 0
    for code in marks:
        row = _lookup(table, code, '刻印')
        owners = row.get('owners')
        series = row.get('series')
        if (not isinstance(owners, list) or any(type(owner) is not int or owner <= 0 for owner in owners)
                or not isinstance(series, str)):
            raise ValueError(f'刻印 {code} 的系列或专属精灵设置错误。')
        if owners:
            if uid not in owners:
                raise ValueError(f'精灵 {uid} 无法使用专属刻印 {code}。')
            exclusive += 1
            if exclusive > 1:
                raise ValueError('每只精灵最多装备 1 枚专属刻印。')
        # The editor's group is a display category, not the underlying series.
        series_key = series.strip() or code
        counts[series_key] += 1
        if counts[series_key] > 2:
            raise ValueError(f'同系列刻印（{series_key}）最多装备 2 枚。')
        _add_stats(total, row)
    if eye:
        row = _lookup(eyes, eye, '目镜')
        if bake_eye:
            _add_stats(total, row)
    return total


def _build(member, gear, experimental, bake_eye):
    if type(experimental) is not bool:
        raise ValueError('试验模式开关须为布尔值。')
    if type(bake_eye) is not bool:
        raise ValueError('目镜加成开关 bake_eye 须为布尔值。')
    if not isinstance(member, dict) or member.keys() - {'key', 'uid', 'label', 'iv', 'effort', 'marks'}:
        raise ValueError('背包成员只接受养成选项，不能传入旧 panel 或其他对战配置。')
    if 'key' in member and (not isinstance(member['key'], str) or not member['key'].strip()):
        raise ValueError('成员 key 必须是非空字符串。')
    if not isinstance(member.get('label', ''), str):
        raise ValueError('成员备注须为字符串。')
    uid = member.get('uid')
    if type(uid) is not int or uid <= 0:
        raise ValueError('精灵编号须为正整数。')
    pet = catalog.profile(uid, experimental=experimental)
    effort = member.get('effort', {})
    if not isinstance(effort, dict):
        raise ValueError('学习力须为六维数值字典。')
    if not isinstance(gear, dict) or gear.keys() - {'suit', 'title', 'eye'}:
        raise ValueError('背包装备只接受套装、称号和目镜。')
    side = equipment.normalize([{'suit': gear.get('suit', 0), 'title': gear.get('title', 0)}, {}])[0]
    extra = _bonuses(uid, member.get('marks', []), gear.get('eye', 0), side['suit'], bake_eye)
    training = dict(iv=member.get('iv', 31), effort=effort.copy())
    # Match Unit's default soul and delegate IV, effort caps and rounding to stats.
    panel = catalog.stats(uid, experimental=experimental, advanced=bool(pet['souls']),
                          extra=extra, **training)
    if max(panel.values()) > 99999:
        raise ValueError('单项面板不得超过 99999。')
    spec = dict(uid=uid, **training)
    if not (side['suit'] or side['title']) and unit_rules.base_panel(uid, panel) != panel:
        # Unit treats panel as a final override without gear. Retain the original
        # input to its species transformation and to native._spec instead.
        spec['extra'] = extra
    else:
        spec['panel'] = panel
    return spec, panel, side


def compile_member(member, gear, *, experimental=True, bake_eye=True):
    """Return a setup member. Validate the eye even if the team will apply it later."""
    return _build(member, gear, experimental, bake_eye)[0]


def preview(member, gear, *, experimental=True):
    """Return all six equipped stats before species transformations or opening hooks."""
    _, panel, side = _build(member, gear, experimental, bake_eye=True)
    return equipment.panel(panel, side['suit'], side['title'])
