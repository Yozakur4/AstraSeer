"""Offline equipment choices for the local bag. ID 0 belongs to the editor.

bag_items.json pins the SeerAPI source. Each mark row holds ID, name, a
display label, level-five values and optional unlocked bonuses. The four
display groups are independent of the actual equip series. Eye rows hold ID,
name and flat pet bonuses. Stats are in equipment.STATS order (source sp_def
-> spd, spd -> spe). Avatar PK attributes, hidden aliases and gems are excluded.
"""
from functools import cache
import json
from pathlib import Path

from . import equipment


# IDs checked against cpp/sbs/engine/include/astra_gear.h (fa7985a).
# Keep the flat panel values in equipment. Conditional effects remain in battle.
_SUITS = {
    365: ('银翼骑士套装', '提升攻击伤害，先出手时增幅更高'),
    387: ('腐蚀者套装', '自带面具，不能另配目镜。固定加成后双攻再提高 10%'),
    429: ('皇御神临战甲', '按受到的攻击伤害反击或增强己方下次攻击'),
    446: ('天光云影战甲', '任一方登场的回合，己方攻击必定暴击'),
    447: ('晨曦之星战甲', '回合初无异常时忽略对手 10 点速度'),
    462: ('影翼裁决', '提升攻击伤害，按损失体力获得护罩'),
    476: ('圣芒佑界套装', '强化唯一最高的异常抗性，抵抗后可恢复体力'),
}
_TITLES = {
    236: '齐天小圣', 272: '吉光凤羽', 300: '神话', 493: '洛林卡之星',
    494: '星光之旅', 564: '敌月神', 572: '岁业祓除', 591: '星光铸就者',
}


def _item(name, values, note):
    return dict(name=name, stats=dict(zip(equipment.STATS, values, strict=True)), note=note)


@cache
def _items():
    raw = json.loads(Path(__file__).with_name('bag_items.json').read_text(encoding='utf-8'))
    if tuple(raw['stats']) != equipment.STATS:
        raise ValueError('背包装备图鉴的六维顺序与对战面板不符')
    return raw


def marks() -> dict[int, dict]:
    """Return fresh rows for the four selected sets. All are unrestricted."""
    result = {}
    for group in _items()['groups']:
        for key, name, focus, base, extra in group['marks']:
            values = [a + b for a, b in zip(base, extra, strict=True)] if extra else base
            note = f'{focus}，满级合计 {sum(values)}'
            if extra:
                note += '，含隐藏加成'
            result[key] = dict(_item(name, values, note), group=group['group'],
                               series=group['series'], owners=[])
    return result


def eyes() -> dict[int, dict]:
    """Independent eye pieces with fixed bonuses to all pets on the team."""
    return {key: _item(name, stats, '全队固定加成') for key, name, stats in _items()['eyes']}


def suits() -> dict[int, dict]:
    return {key: _item(name, equipment.SUITS[key], note)
            for key, (name, note) in _SUITS.items() if key in equipment.SUITS}


def titles() -> dict[int, dict]:
    return {key: _item(name, equipment.TITLES[key], '全队固定加成')
            for key, name in _TITLES.items() if key in equipment.TITLES}
