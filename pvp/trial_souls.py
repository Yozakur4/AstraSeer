"""Versioned trial soulmark branches. No standard soul dispatch."""
from dataclasses import dataclass, replace

from . import (soul_group_a, soul_group_a_special, soul_group_b, soul_group_c,
               soul_group_d, soul_group_d_special)
from . import soul_observation
from . import soul_ryze
from . import soul_prophecy
from . import soul_loki
from . import soul_tide
from . import soul_fracture
from . import soul_fire
from . import soul_orders
from . import soul_watchers
from . import soul_turns
from . import soul_moons
from . import soul_covenants
from . import soul_scales
from . import soul_wings
from . import soul_plumes
from . import soul_lanterns
from . import soul_closing
from . import soul_variants
from . import ember, poluo, resonator, soul_arrivals, soul_wind, star_dial, soul_entries, trial_owner_terms as owners
from .catalog import effectiveness
from .soul_terms import _verified
from .state import CURRENT_RULES


@dataclass(frozen=True)
class Partial:
    owner: int
    eid: int
    expected: tuple
    active: str
    missing: str


# Use the soulmark and owner as well as the EID. EIDs can be shared by forms.
_OSCAR = '按攻击伤害的 50% 回血，实回不足 300 时下回合回血比例翻倍，攻击伤害提升'
_SEAL = '属性技能失效与第五联动'
_V2 = {
    740: Partial(3425, 1024, (50, 300, 50, 50, 100, 1), _OSCAR+' 50%', _SEAL),
    1030: Partial(3425, 1328, (50, 300, 100, 50, 100, 1), _OSCAR+' 100%', _SEAL),
    881: Partial(3577, 1164, (2, 1, 280, 3, 100, 3, 150, 1),
                 '攻击伤害高于 280 时附加对手最大体力的 1/3 并在下回合封属，低于 280 时吸取 1/3 并在下回合必暴',
                 '光之惩戒形态与圣光祝福'),
    1017: Partial(3739, 1315, (50, 1, 3, 300, 300, 300, 1),
                  '攻击伤害高于 300 时吸取 300 点体力，低于 300 时下回合必暴', '重生、阵亡响应与苍茫树海'),
}

_V3 = {
    **_V2,
    881: replace(_V2[881], active='光之惩戒形态所有技能先制 +1。'+_V2[881].active,
                 missing='形态免弱化、克制系数下限与圣光祝福'),
    1810: Partial(4605, 2203, (1, 5, 10, 1, 60, 30, 1),
                  '战斗每开始 1 回合攻击技能威力 +5，每开始 10 回合所有技能先制 +1',
                  '视强化为弱化与固定、百分比伤害增减'),
    1930: Partial(4732, 2346, (5, 5, 5, 7),
                  '每有 1 只其他存活队友，攻击伤害额外提升 5%，并按攻击伤害的 5% 回血',
                  '承伤减免、皮皮一系加成与神羽'),
}

_JETRO = '对手克制自身时，攻击伤害乘以对手对自身的克制倍数，最高 2 倍'
_JETRO_REDUCTION = '。克制对手时所受攻击伤害除以自身对对手的克制倍数，除数最高 2'
_JETRO_MISSING = '受击减伤与回合开始的能力比较及后续效果'
_V4 = {
    **_V3,
    1583: Partial(4358, 1942, (1, 3, 2, 1, 3, 1), _JETRO, _JETRO_MISSING),
    1905: Partial(4358, 2304, (1, 20, 2, 1, 3, 1, 1), _JETRO, _JETRO_MISSING),
    1579: Partial(4355, 1940, (100, 2, 2, 1), '体力低于最大体力的一半时全技能先制 +2',
                  '闪避、诫罚之刻与宽恕之刻'),
    1848: Partial(4648, 2236, (3, 3), '攻击技能必定打出致命一击',
                  '星海之浸与首次抵挡致死伤害'),
    1879: Partial(4677, 2272, (1, 0), '特殊攻击技能先制 +1',
                  '合并双攻、物理攻击吸取、星启、异常免疫与星盘'),
}

_CANG = '有护盾时所有技能先制 +1'
_AFTER_PENDING = '攻击后结算顺序暂定，零攻击伤害时的响应及'
_V5 = {
    **_V4,
    740: replace(_V4[740], active=_V4[740].active+'。50% 使对手属性技能无效，未触发则下回合必定无效，携带 37198 时必定无效',
                 missing='与其他无效效果的优先级和切换保留待核'),
    1030: replace(_V4[1030], active=_V4[1030].active+'。50% 使对手属性技能无效，未触发则下次必定无效，携带 37198 时必定无效',
                  missing='与其他无效效果的优先级和切换保留待核'),
    881: replace(_V4[881], active='光之惩戒形态所有技能先制 +1，免弱化，攻击克制系数至少 2。攻击结束时按 280 分界附伤封属或吸取必暴。首次致死当回合保留 1 点体力，战阶结束解异常并令下三次攻击增伤 150%',
                 missing='零伤攻击结束、战阶中断、增伤消耗与切换时点待核'),
    1017: replace(_V4[1017], active=_V4[1017].active+'。首次死亡时 50% 重生并消除对手强化和回合效果，未重生则令对手属性技能无效三回合',
                  missing='苍茫树海、重生血量和封属起算时点待核'),
    1930: replace(_V4[1930], active=_V4[1930].active+'。每只其他存活队友使攻击承伤额外减少 5%。开局 7 片神羽，回合结束按片数回血，结束后可为低血队友增加体力，耗尽后攻击令对手睡眠',
                  missing='皮皮一系不在池内，额外减伤叠加、神羽支援时点和零伤触发待核'),
    1810: replace(_V4[1810], active=_V4[1810].active+'。回合开始无弱化时，比对手血低则当回合固定和百分比承伤减 60%，血高则此类输出加 30%',
                  missing='视强化为弱化，固定和百分比减伤叠加次序待核'),
    1579: replace(_V4[1579], active=_V4[1579].active+'。无强化闪避攻击，诫罚消除并获得双盾，视强化和免弱情况降双防或消强后双攻归零。低半血宽恕回血并解除疲惫、害怕。各每回合一次，可于对手用攻击或命中时提前结算',
                  missing='闪避与必中、双盾反制顺序和双攻归零时点待核'),
    1848: replace(_V4[1848], active='登场克制对手或使用攻击后附星海之浸，必暴，首次抵挡致死伤害并消强消回合、回复和增加双盾',
                  missing='星海之浸的双系消除、逐段判定与保命和禁疗交互待核'),
    1583: replace(_V4[1583], active=_JETRO+_JETRO_REDUCTION+'。回合开始比较体速、双攻和双防，未触发的项数依次解锁回血、先制和消回合',
                  missing='减伤取整、能力比较取值和触发顺序待核'),
    1905: replace(_V4[1905], active=_JETRO+_JETRO_REDUCTION+'。回合开始比较三组能力，按未触发项数回血和增加先制，三项均未触发则消回合并吸取 PP',
                  missing='减伤取整、能力比较取值与对应技能槽吸取 PP 待核'),
    1999: Partial(4808, 2425, (1, 0),
                  '在场攻击先制 +3，攻击后吸取对方上限 50%，前三次每回合结束后递减并回复 240，使用攻击时可消回合并附流血。回合初按体力比较获得先制和回 PP 或增伤，未击败附加入魅或下回合必中',
                  _AFTER_PENDING+'对手技能数对先制的影响、入魅转换和消耗时点待核'),
    1014: Partial(3740, 1316, (400, 1, 250, 1, 25, 25, 100, 1),
                  '登场加盾 400，'+_CANG+'，使用攻击技能每次增伤 25% 最高 100%，战阶结束按承伤免下次攻击伤害或回血并附等量固伤',
                  '本招增伤与免伤是否抵挡整招待核'),
    1932: Partial(3740, 2343, (1, 1, 1),
                  '登场加盾 400 并限固定和百分比伤害，'+_CANG+'，盾下用攻击获得永恒之水，无盾免耗 PP 并在攻击后附泪，战阶结束按承伤抵挡或回复附伤，水泪同场锁弱化',
                  '与其他护盾叠加后的限伤、用招和攻击后分别判盾、泪对免疫和转化的顺序待核'),
    821: Partial(3512, 1106, (2, 2, 2, 1, 2, 50, 1),
                 '首次登场前两回合免疫异常、全技能先制 +2、保留 1 点体力并反弹致死攻击，阵亡后继两回合攻击和固定减伤 50%',
                 '致死分段、反弹数值与后继减伤叠加顺序待核'),
    1727: Partial(4515, 2116, (1, 0), '攻击必暴，击败后升级北冥狂刃三回合，攻击后附加上次击败回合实际造成的攻击伤害为真伤。强击增加暴伤，无罔提高克制下限，威破响应主动切换',
                  '下场计时、同回合多个击败与切入异常持续时间待核'),
    1482: Partial(4258, 1845, (80, 300, 1, 1, 1, 1),
                  '归零强袭按攻击伤害的 80% 分别附加百分比伤害和回血，低于 300 下回合封属、高于 300 封攻',
                  _AFTER_PENDING+'归零诡雷、归零屏障'),
    1849: Partial(4649, 2237, (3, 3, 3, 3),
                  '开局双攻取原值较高者，登场克制对手或用攻击后附星火之灼，物攻后回血、特攻后附加自身上限 1/3 的百分比伤害',
                  _AFTER_PENDING+'星火之灼双系消除和逐段判定待核'),
    1690: Partial(4163, 2077, (1, 100, 3, 30, 70, 70, 1, 1),
                  '登场双防 +1，战阶结束无强化则解异常。强化被消除或吸取时石化对手，未生效则消回合并加盾。攻击后有盾时先吸取并尝试石化，失败则全属性 +1，再按正段数附加固伤',
                  _AFTER_PENDING+'消强、吸取与反制先后顺序待核'),
}


_GROUPS = (soul_group_a, soul_group_a_special, soul_group_b, soul_group_c,
           soul_group_d, soul_group_d_special)
_BY_SOUL = {}
for _group in _GROUPS:
    for _soul, _row in _group.MARKS.items():
        if _soul in _V5:
            raise ValueError(f'试验魂印 {_soul} 重复注册')
        _V5[_soul] = Partial(*_row)
        _BY_SOUL[_soul] = _group


_V6_HANDLERS = {2099: ember}
_V6 = {
    **_V5,
    2099: Partial(4912, 2519, (1, 0),
                  '每次在场首次使用攻击叠渐烬并吸取。对手首攻减伤，微弱时封下一属性。渐烬增伤、加先制，'
                  '致死时消耗渐烬恢复，成功则净化、免攻并获得天烬海。天烬海维持烧伤、击败后消逝',
                  '渐烬换下保留、解除时点条件的触发范围、禁疗扣层、天烬海最后一层与同回合阵亡顺序待核'),
    1482: replace(_V5[1482],
                  active='归零强袭按攻击伤害的 80% 追加百分比伤害和回血，低于 300 下回合封属、高于 300 封攻。'
                         '诡雷在对手用招的回合末附 300 固伤，屏障按实受攻击伤害降先制或在回合末减敌 PP 并回己 PP',
                  missing='139、140 按术语在回合结束时结算，另有战斗阶段结束的描述。多段汇总与降先制叠加待核'),
    1579: replace(_V5[1579], missing='双盾反制顺序和双攻归零时点待核'),
    2176: replace(_V5[2176], active=_V5[2176].active+'。鸣銮按持有者响应暴击，受致死伤害当回合减疗并增加百分比承伤',
                  missing='致死与其他减疗叠加、完整暴击来源与分段、技能取消及延迟附伤待核'),
    2008: Partial(4816, 2432, (1, 0),
                  '配置赛博共振器使己方回合开始先制 +1。登场开启，双方技能无效，实际使用第五时关闭。'
                  '在场回合开始叠沸涌，超过三回合扣 300 真实伤害，回合末补空招、反转、吸取并加双盾',
                  '第五关闭与无效先后、多招缺 PP、每点吸取分段和双盾计量待实战核对'),
    2153: Partial(4956, 2561, (1, 0),
                  '开局获得起。谋死根据标记及异常判定致死，按起承转合兑现队伍免疫并减伤。'
                  '回合初选最优系别或战阶末消回合并反馈异常。无人生还只调整终局存活数',
                  '零威力命中、转移跨阵亡对象、同次致死多个标记、与黄金万象重叠待核'),
    2038: replace(_V5[2038], active=_V5[2038].active+'。曝降低不高于 50% 的异常抗性，被击败时消逝且不触发遗愿',
                  missing='主动切换、异句共享顺序、属性伤害分段、曝与其他抗性调整的顺序及同名效果叠加'),
}


_V7 = {
    **_V6,
    2009: replace(_V6[2009],
                  active='按已核队友计算英雄之耀，开局增加当前体力、体力上限、双防与速度。登场附武诛，'
                         '在场双方登场砥砺、亮节回气或赋予威怯，穿免攻、无视盾承伤，无武诛时忽略正双防。'
                         '武诛施加与移除、层数与盾罩增伤、高低血线及降先制',
                  missing='动态特性分类、后排常驻、亮节禁低概率异常、武诛等级投影和离场后效果待核'),
}


_V9 = {
    **_V7,
    1851: Partial(4333, 2245, (1, 0),
                  '登场两回合低 PP 封命中效果，对手登场清气并获得两次必暴。回合初逆维矩阵分判攻击与属性，'
                  '攻击及固定减伤或回合结束后恢复。命中后暴击清气、未暴击吸取',
                  '清气能否选空槽、低 PP 取用前后、失效攻击与连续出手的结算待核'),
    2173: Partial(4972, 2576, (1, 0), '登场交换当前体力，按换后高低尝试害怕或当回合封属',
                  '超过上限时的处理、害怕时长及换血与其他登场效果的先后待核'),
    2139: replace(_V7[2139],
                  active=_V7[2139].active.replace('五项能力', '六项能力'),
                  missing='补架时当前体力、其他免伤来源、阵列冷却及多段残血基数待核'),
    2144: replace(_V7[2144],
                  active='开局按双防之和的 15% 提升速度外的能力值。'+_V7[2144].active,
                  missing=_V7[2144].missing.replace('双防换算', '双防换算取整')),
}


_V10 = {
    **_V9,
    1017: replace(_V9[1017], missing='重生血量和封属起算时点待核。苍茫树海由携带 29211 单独触发，联动技能的独立攻击待核'),
    2046: replace(_V9[2046], active=_V9[2046].active+'。五色幕按各自登场条件生效',
                  missing='同批入场新授白幕、免疫与黑幕失败判定、抗性叠加顺序待核'),
}


_V11_PROVIDERS = (
    soul_variants,
    soul_closing,
    soul_lanterns,
    soul_plumes,
    soul_wings,
    soul_scales,
    soul_covenants,
    soul_moons,
    soul_turns,
    soul_arrivals, soul_observation, soul_ryze, soul_prophecy, soul_loki,
    soul_tide, soul_fracture, soul_fire, soul_orders, soul_watchers, soul_wind,
)
_V11_HOOKS = {sid: hooks for module in _V11_PROVIDERS for sid, hooks in module.HOOKS.items()}
if len(_V11_HOOKS) != sum(len(module.HOOKS) for module in _V11_PROVIDERS):
    raise ValueError('重复的规则 11 魂印实现')


_V11 = {
    **_V10,
    1806: replace(_V10[1806], active=_V10[1806].active+'。按最低受克制系数消耗链接',
                  missing='同系并列取样、未来奇点与指令待核'),
    2097: replace(_V10[2097], active=_V10[2097].active+'。登场决斗解异常，按所选先制转用第五，主动离场或阵亡转落败，双方解除决斗',
                  missing='落败中途上场计时、同时击败和多种替代出招的优先顺序、速度归零的最后一次保命待核'),
    **{sid: replace(_V10[sid], active=_V10[sid].active + '。支援失效攻伤下限、首次异常双盾、击败回血和被击败消回合。首次免秒杀给两次免异常'
                    + ('，暴击增伤支援' if sid == 1940 else ''),
                    missing='支援叠加与无效补伤时序、吸收类免疫冲突、星命之愿可否翻倍待核')
       for sid in (1901, 1940)},
    1879: replace(_V10[1879], active='伤害计算合并双攻、特攻先制、物攻吸取。星启、星盘转动、下回合清次数与回返',
                  missing='多种异常同时结束的转动刻数、回返末刻免攻终点和覆宙星回的伤害归类待核'),
    **{sid: Partial(*row) for module in _V11_PROVIDERS for sid, row in module.MARKS.items()},
}


# Openers opt in explicitly. A group-wide dispatcher is not evidence that
# every owner receives an opening event (the trace must distinguish the two).
_OPENERS = frozenset((396, 849, 1805, 1806, 1849, 1930, 1972, 1973, 2008, 2009,
                      2100, 2108, 976, 1809, 2006, 2110, 1547, 1954, 2120, 885, 2169, 2046, 2058, 2117, 2128, 2139, 2153, 2162))


# Optional entry points on the original 19 trial marks. Do not call a
# generic no-op on every use: the audit records a dispatch even on a miss.
_ORIGINAL_PHASES = {
    'initialize': (1849, 1930, 2008, 2153),
    'turn_end': (1930, 2008),
    'incoming_damage': (1583, 1905),
    'extra_damage_bonus': (1810,),
    'boosts_cleared': (1690,),
    'extra_attack_reduction': (1930,),
    'immune': (881,),
    'action_end': (881,),
    'survive_damage': (1017,),
    'opponent_use': (740, 1030, 1579),
    'on_attack': (1579,),
    'after_turn': (1999,),
    'use': (1014, 1932, 1999),
    'used': (1727, 1848, 1849, 1930, 1932, 1999),
    'enemy_entry': (1727,),
    'verdict': (1727, 1999),
    'damage_bonus': (881, 1014, 1727, 1932, 1999),
    'before_extra_damage': (1932,),
    'shield_broken': (1932,),
    'skip_pp_cost': (1932,),
    'lethal_damage': (821, 881, 1848),
    'defeated': (821,),
    'leave': (1014, 1932),
}


def get_hook(b, u, phase, allow_dead=False):
    """Only explicitly roster-wide reactions may originate off the field."""
    if b.rules_version < 5 or not u.trial_only or not b.experimental or (not u.hp and not allow_dead):
        return None
    if phase == 'initialize':
        extra = (b.rules_version >= 9 and u.soul == 2144) or (b.rules_version >= 13 and u.soul == 1914)
        if ((u.soul not in _OPENERS and not extra)
                or b.phase != '开局' or b.turn != 1 or u.entries
                or not 0 <= u.slot < len(b.teams[u.side]) or b.teams[u.side][u.slot] is not u):
            return None
    elif u is not b.front(u.side):
        if ((phase, u.soul) not in (('team_after_turn', 1972), ('team_after_turn', 1605), ('team_after_turn', 1920), ('status_attempt', 2038),
                                      ('team_entry', 849), ('after_heal', 1985),
                                      ('bench_attack_end', 1586), ('bench_attack_end', 2055))
                or not 0 <= u.slot < len(b.teams[u.side]) or b.teams[u.side][u.slot] is not u
                or u.memory['消逝']):
            return None
    group = _V6_HANDLERS.get(u.soul) if b.rules_version >= 6 else None
    if group is None:
        group = _BY_SOUL.get(u.soul)
    mark = partial_for(b.rules_version).get(u.soul)
    if mark is None:
        return None
    if (u.uid, u.soul_eid) != (mark.owner, mark.eid):
        return None
    if b.rules_version >= 14 and u.soul in (993, 1769) and phase == 'opponent_use':
        hook = soul_covenants.magic_shield
    elif b.rules_version >= 11 and u.soul == 1879:
        hook = star_dial.HOOKS.get(phase)
    elif b.rules_version >= 11 and u.soul in _V11_HOOKS:
        hook = _V11_HOOKS[u.soul].get(phase)
    elif b.rules_version >= 9 and u.soul in soul_entries.HOOKS:
        hook = soul_entries.HOOKS[u.soul].get(phase)
    elif group is None:
        hook = {'enter': original_enter, 'start': original_start, 'finish': original_finish}.get(phase)
        if (u.soul in _ORIGINAL_PHASES.get(phase, ())
                or (b.rules_version >= 6 and u.soul == 1482
                    and phase in ('used', 'opponent_use', 'on_attack', 'turn_end'))):
            hook = globals()['original_' + phase]
    elif group is soul_group_c and phase == 'use' and u.soul == 1898:
        hook = group.skill_use
    else:
        hook = getattr(group, phase, None)
    if hook:
        _verified(u.soul, mark.eid, mark.expected)
    return hook


def enter(b, u, v):
    if hook := get_hook(b, u, 'enter'):
        hook(b, u, v)


def start(b, u, v):
    if hook := get_hook(b, u, 'start'):
        hook(b, u, v)


def finish(b, u, v):
    if hook := get_hook(b, u, 'finish'):
        hook(b, u, v)


def after_turn(b, u, v):
    if hook := get_hook(b, u, 'after_turn'):
        hook(b, u, v)


_V13 = {
    **_V11,
    1914: replace(_V11[1914],
                  active=_V11[1914].active + '，冥龙之契为同队 4373 增加全属性并使攻击无视护盾',
                  missing='附伤时点、命中封禁及无上回合记录时的判定待核'),
    1948: replace(_V11[1948],
                  active=_V11[1948].active + '，猎物按扣减量向下取整，结束时仅恢复上限',
                  missing=_V11[1948].missing + '，非整除时的取整待实测'),
    2117: replace(_V11[2117],
                  active=_V11[2117].active + '，显式抗性槽对应的受异常反应、溢出成长和最优系别',
                  missing='未提供抗性槽位时不推断槽序。面板扣减边界、对手当前体力调整与溢出成长待实测'),
}


_MAGIC_SHIELDS = '暗影魔盾闪避物理攻击，幽冥魔盾闪避特殊攻击，必中除外'
_V14 = {
    **_V13,
    951: replace(_V13[951], active='满体受攻加先制，非满受攻回血。击败提高攻击增减伤与命中秒杀概率'),
    993: replace(_V13[993], active=_V13[993].active + '。' + _MAGIC_SHIELDS,
                 missing='受疗降低时的折算与附伤类型待核'),
    1257: replace(_V13[1257], active=_V13[1257].active + '害怕未触发时的先制与技能分别计时',
                  missing='害怕同类范围、多段反弹取整、魂印先制能否被消除待核'),
    **{sid: replace(_V13[sid], active=_V13[sid].active + f'。机械领域将攻击伤害限制到最大体力的 {rate}%，穿限除外')
       for sid, rate in ((1408, 60), (1580, 40))},
    1547: replace(_V13[1547], active=_V13[1547].active + '。处决印记上限 2 层，满层仍可进入处决，补位从出战回合起算 3 回合'),
    1564: replace(_V13[1564], active='按克制关系取 15% 或 30% 攻击增减伤和恢复，回合初强化或无视强化',
                  missing='属性变化后的倍率取样时点待核'),
    1729: replace(_V13[1729], active=_V13[1729].active + '。对手无烧伤和流血时令对手双防和速度 +1 并禁疗'),
    1769: replace(_V13[1769],
                  active='免石化，比较护盾增伤减伤，按体力加盾或回血附伤。' + _MAGIC_SHIELDS
                         + '。用招后双盾并存时触发灵魂干涉，100% 尝试使对手疲惫',
                  missing='疲惫持续回合与重复触发时点待核'),
    1816: replace(_V13[1816], active=_V13[1816].active + '补位后首回合转化可续山祇恩怜',
                  missing='未转化时的跨回合保留与盾罩计入回复上限待核'),
    1833: replace(_V13[1833], active=_V13[1833].active + '回合初对手是否烧伤计入炎兽的虚拟烧伤',
                  missing='自身虚拟烧伤与闪避续时、焚烬免疫和多次挥发次序待核'),
    1904: replace(_V13[1904], active='回合初异常时闪避攻击，被命中仅减攻击伤害，战阶末麻痹再判断回血',
                  missing='必中多段与异常中途解除时点待核'),
    1920: replace(_V13[1920], active=_V13[1920].active + '。登场先制与技能先制分别计时',
                  missing='先制叠加和消除、超频合并时长、回气第一回合和麻痹判定次数待核'),
    2009: replace(_V13[2009], active=_V13[2009].active + '。攻击有武诛的对手时将其正防御等级视为负值',
                  missing='动态特性分类、后排常驻、亮节禁低概率异常、武诛下自身弱化的投影和离场后效果待核'),
    2062: replace(_V13[2062], active=_V13[2062].active + '。存活时在场和场下均可触发指明烧伤的条件',
                  missing='虚拟烧伤的扣血、威力、续时和转化，先手与叠层顺序、比例减疗取整待核'),
}


def partial_for(rules_version):
    if rules_version >= 14:
        return _V14
    if rules_version >= 13:
        return _V13
    if rules_version >= 11:
        return _V11
    if rules_version >= 10:
        return _V10
    if rules_version >= 9:
        return _V9
    if rules_version >= 7:
        return _V7
    if rules_version >= 6:
        return _V6
    if rules_version >= 5:
        return _V5
    if rules_version >= 4:
        return _V4
    if rules_version >= 3:
        return _V3
    return _V2 if rules_version == 2 else {}


PARTIAL = partial_for(CURRENT_RULES)


def _mark(b, u):
    if u.trial_only and u.hp:
        mark = partial_for(b.rules_version).get(u.soul)
        if mark and (u.uid, u.soul_eid) == (mark.owner, mark.eid):
            return mark


def _original_args(b, u, *souls):
    if b.rules_version >= 5 and u.soul in souls and u is b.front(u.side):
        mark = _mark(b, u)
        if mark:
            return _verified(u.soul, mark.eid, mark.expected)


def _record(b, u, label, **values):
    b.note(u, f'试验 · 魂印 {u.soul} 部分接入 · {label}')
    if b.ledger is not None:
        mark = partial_for(b.rules_version)[u.soul]
        b.ledger.rule(b, u, '试验·魂印·'+label, True, soul=u.soul, eid=mark.eid,
                      args=list(mark.expected), **values)


_STARS = {1848: ('星海之浸', '草'), 1849: ('星火之灼', '水')}


def original_initialize(b, u, v):
    if (b.rules_version < 5 or u.soul not in (1849, 1930, 2008, 2153) or b.phase != '开局'
            or u.entries or u not in b.teams[u.side] or not (mark := _mark(b, u))):
        return
    args = _verified(u.soul, mark.eid, mark.expected)
    if u.soul == 2153:
        b.party[u.side]['谋死进度'] = '起'
        _record(b, u, '己方获得起')
        return
    if u.soul == 2008:
        b.party[u.side][resonator.KEY] = False
        _record(b, u, '配置赛博共振器')
        return
    if u.soul == 1930:
        if '神羽' not in u.memory:
            u.memory['神羽'] = args[3]
            _record(b, u, '开局获得神羽', count=args[3])
        return
    # 1849 only modifies the battle-local panel. Selecting the larger
    # offense must not pool the two stage counters or alter a shared kit.
    if u.base['atk'] != u.base['spa']:
        u.base['atk'] = u.base['spa'] = max(u.base['atk'], u.base['spa'])
        _record(b, u, '双攻取原始较高值')


def _valid_slot(b, c):
    """Momo uses its real attack type but spends the original equipped slot."""
    mid = getattr(c, 'original_id', None)
    if mid is None:
        return c.id in c.user.skills
    if b.rules_version < 5 or c.id != 13749 or mid not in c.user.skills:
        return False
    from .trial_effects import momo_move
    return c.move == momo_move()


def _same_stay(b, c):
    u, v = c.user, c.target
    return (not c.bonus and b.front(u.side) is u and b.enemy(u) is v
            and u.entries == c.user_entry and v.entries == getattr(c, 'target_entry', v.entries))


def original_star_hit(b, u, v, c):
    """Glossaries 269 and 270. The recipient may be a standard pet."""
    if (b.rules_version < 5 or not b.experimental or b.done or not u.hp or not v.hp
            or c.target is not u or c.user is not v or not _same_stay(b, c)
            or c.invalid or c.missed or not c.move.attack or not _valid_slot(b, c)
            or c.damage <= 0 or getattr(c, '_trial_stars_checked', False)):
        return
    # A fresh mark applied by the later "used" phase must not proc on this cast.
    c._trial_stars_checked = True
    for soul, (key, element) in _STARS.items():
        if not u.value(key):
            continue
        mark = _V5[soul]
        owner = next((p for p in b.teams[v.side] if p.trial_only and not p.memory['消逝']
                      and (p.uid, p.soul, p.soul_eid) == (mark.owner, soul, mark.eid)), None)
        if not owner:
            continue
        _verified(soul, mark.eid, mark.expected)
        old = u.effects[key]
        matching = v.element == element
        b.damage(v, u, c.damage//2, '百分比', reason=key)
        if not u.hp or not v.hp or not _same_stay(b, c):
            return
        if matching and u.effects.get(key) is old:
            u.effects.pop(key)
            b.damage(v, u, c.damage, '真实', reason=key+'解除')
            _record(b, owner, element+'系攻击解除'+key)
            if not u.hp or not v.hp or not _same_stay(b, c):
                return


def _monkey_attack(b, c, args):
    if getattr(c, '_trial_1849_used', False):
        return
    c._trial_1849_used = True
    u, v = c.user, c.target
    if c.move.special:
        if not v.hp:
            return
        b.damage(u, v, u.maxhp//args[3], '百分比')
        label = '特殊攻击附伤'
    else:
        b.heal(u, u.maxhp//args[2], skill=False)
        label = '物理攻击回血'
    _record(b, u, label, attack_damage=c.damage)


def original_use(b, u, v, c):
    """Glossary 476. Count an actual attack use before its hit is decided."""
    if (c.user is not u or c.target is not v or not _same_stay(b, c) or not c.move.attack
            or not _valid_slot(b, c) or getattr(c, '_trial_soul_use', False)):
        return
    args = _original_args(b, u, 1014, 1932, 1999)
    if not args:
        return
    c._trial_soul_use = True
    if u.soul == 1999:
        if _mishuli_decay(u) < 3 and v.hp and b.purge(v):
            if u.hp and v.hp and _same_stay(b, c):
                b.inflict(u, v, '流血')
            _record(b, u, '使用攻击消回合后尝试流血')
    elif u.soul == 1014:
        step, cap = args[4], args[6]
        previous = u.charges['沧岚在场增伤']
        if previous < cap:
            u.charges['沧岚在场增伤'] = min(cap, previous+step)
            _record(b, u, '本次在场攻击增伤', percent=u.charges['沧岚在场增伤'])
    elif owners.effective_shield(b, u) and owners.add_water(b, u, 1):
        _record(b, u, '护盾状态使用攻击技能获得永恒之水')


def original_immune(b, u, v, kind):
    # Glossary 436. The attack type floor is resolved by the engine.
    return bool(kind == '弱化' and v is b.enemy(u) and _original_args(b, u, 881))


def _light_attack(b, c, args):
    """Arm just one action-end response for this attack and its original foe."""
    if getattr(c, '_trial_light_used', False):
        return
    c._trial_light_used = True
    u, v = c.user, c.target
    if u.spend('圣光祝福增伤'):
        _record(b, u, '圣光祝福消耗一次攻击增伤', remaining=u.charges['圣光祝福增伤'])
    # Glossaries 437 and 598. A failed attack still has an attack-end phase.
    damage = 0 if c.invalid or c.missed else c.damage
    if damage != args[2]:
        u.temp['光之惩戒攻击'] = damage
        u.temp['光之惩戒己方出场'] = u.entries
        u.temp['光之惩戒对方出场'] = v.entries
        u.temp['光之惩戒目标'] = v.slot


def original_action_end(b, u, v):
    if '光之惩戒攻击' not in u.temp or not (args := _original_args(b, u, 881)):
        return
    damage = u.temp.pop('光之惩戒攻击')
    before = (u.temp.pop('光之惩戒己方出场'), u.temp.pop('光之惩戒对方出场'), u.temp.pop('光之惩戒目标'))
    if v is not b.enemy(u) or before != (u.entries, v.entries, v.slot):
        return
    if damage > args[2]:
        if not v.hp:
            return
        b.damage(u, v, v.maxhp//args[3], '百分比', reason='光之惩戒')
        if v.hp:
            v.give('封属', 1, later=True)
        label = '攻击结束附伤与下回合封属'
    else:
        if v.hp:
            b.drain(u, v, v.maxhp//args[5], skill=False)
        if u.hp:
            u.give('必暴', 1, later=True)
        label = '攻击结束吸取与下回合必暴'
    _record(b, u, label, attack_damage=damage)


def original_damage_bonus(b, u, v, c):
    """An additive, read-only query. Never roll a critical hit from here."""
    if (not c.move.attack or c.invalid or c.missed or c.user is not u or c.target is not v
            or not _same_stay(b, c) or not _valid_slot(b, c)):
        return 0
    args = _original_args(b, u, 881, 1014, 1932, 1727, 1999)
    if not args:
        return 0
    if u.soul == 881:
        return args[6]/100 if u.charges['圣光祝福增伤'] > 0 else 0
    if u.soul == 1999:
        return u.value('米修莉攻击增伤')/100
    if u.soul == 1727:
        if c.crit and not u.memory['霍光形态']:
            return 1.0 if owners.empowered_blade(b, u) else .5
        return 0
    # Both forms of 3740 can use 28972 to gain water.
    base = u.charges['沧岚在场增伤'] if u.soul == 1014 else 0
    return (base+25*min(8, u.memory['永恒之水']))/100


def original_incoming_damage(b, u, v, kind, amount, c):
    # Both formatted clauses explicitly say attack damage. The multiplier
    # uses the bearer's own element, opposite to the one in prepare().
    if (kind == '攻击' and amount > 0 and v is b.enemy(u) and _original_args(b, u, 1583, 1905)
            and (not c or c.user is v and c.target is u and _same_stay(b, c))):
        factor = min(2, effectiveness(u.element, v.element))
        if factor > 1:
            return int(amount/factor)
    return amount


def original_extra_damage_bonus(b, u, v, kind):
    if kind in ('固定', '百分比') and _original_args(b, u, 1810):
        return u.value('固定百分比输出提升')/100
    return 0


def original_before_extra_damage(b, u, v, kind, amount):
    # 1932 specifies the entry shield, not a shield regranted after a break.
    if (kind in ('固定', '百分比') and _original_args(b, u, 1932) and u.charges['沧岚登场盾']
            and (shield := owners.effective_shield(b, u))):
        return min(amount, shield)
    return amount


def _punish(b, u, v, args):
    # Glossary 439. Both barrier transfers can raise their own notifications.
    if u.up or not v.hp or u.temp['诫罚之刻'] or v is not b.enemy(u):
        return
    u.temp['诫罚之刻'] = 1
    entries = u.entries, v.entries

    def active():
        return (u.hp and v.hp and u is b.front(u.side) and v is b.enemy(u)
                and (u.entries, v.entries) == entries)

    shield = b.clear_shield(v)
    if not active():
        return
    u.shield += shield
    if hasattr(b, 'clear_cover'):
        cover = b.clear_cover(v)
    else:
        # The rule-four engine lacks the cover notification.
        cover, v.cover = v.cover, 0
    if not active():
        return
    u.cover += cover
    zeroed = False
    if v.up:
        # Snapshot immunity before a scale could be consumed. A stage at -6
        # can also reject a reduction and must not cause a dispel.
        immune = b.immune(v, '弱化')
        lowered = b.change(v, -args[2], ('def', 'spd'))
        if not lowered and immune and active() and b.clear_stages(v) and active():
            v.give('诫罚双攻归零', args[3], later=v.acted)
            zeroed = True
    _record(b, u, '诫罚之刻', shield=shield, cover=cover, zeroed=zeroed)


def _forgive(b, u, args):
    # Glossary 440. Any ailment doubles recovery, only these two are cleared.
    if not u.hp or u is not b.front(u.side) or u.hp*args[1] >= u.maxhp or u.temp['宽恕之刻']:
        return
    u.temp['宽恕之刻'] = 1
    doubled = bool(u.status)
    amount = u.maxhp*(2 if doubled else 1)//3
    gain = b.heal(u, amount, skill=False)
    if doubled and u.hp and u is b.front(u.side):
        b.cleanse(u, ('疲惫', '害怕'))
    _record(b, u, '宽恕之刻', recovered=gain, doubled=doubled)


def original_on_attack(b, u, v, c):
    """Glossary 466. A landed zero-damage attack is still a hit."""
    if (c.user is not v or c.target is not u or not c.move.attack or c.invalid or c.missed
            or not _same_stay(b, c) or not _valid_slot(b, c) or getattr(c, 'interrupted', False)):
        return
    args = _original_args(b, u, 1482, 1579)
    if not args:
        return
    if u.soul == 1579:
        _forgive(b, u, args)
    elif b.rules_version < 6:
        return
    elif c.damage > args[1] and v.hp:
        v.give('归零屏障降先制', 1, args[5], later=True)
        _record(b, u, '归零屏障降低对手下回合先制', attack_damage=c.damage)
    elif 0 < c.damage < args[1]:
        u.temp['归零屏障'] = (u.entries, v.slot, v.entries)


def original_opponent_use(b, u, v, c):
    """Sample the attack and attribute conditions at actual use."""
    if (c.user is not v or c.target is not u or not _same_stay(b, c)
            or not v.hp or not _valid_slot(b, c)):
        return
    if b.rules_version >= 6 and _original_args(b, u, 1482):
        if u.spend('归零诡雷'):
            u.temp['诡雷引爆'] = (u.entries, v.slot, v.entries)
        return
    if c.move.attack:
        if (args := _original_args(b, u, 1579)) and not u.up:
            # This flag is cast-local. The engine checks sure-hit separately.
            c.soul_evasion = args[0] == 100
            _punish(b, u, v, args)
        return
    if getattr(c, '_trial_oscar_checked', False):
        return
    args = _original_args(b, u, 740, 1030)
    if not args:
        return
    c._trial_oscar_checked = True
    from .trial_effects import has
    equipped = 37198 in u.skills and has(37198, 2125, rules_version=b.rules_version)
    guaranteed = u.value('圣灵下回合封属') if u.soul == 740 else u.spend('圣灵下次封属')
    if equipped or guaranteed or b.chance(args[3]/100):
        c.invalid = True
        if equipped:
            _record(b, u, '携带圣元遗光阵使属性技能无效', source_skill=37198,
                    seerapi=[dict(effect_id=2125, args=[])])
        else:
            _record(b, u, '使对手属性技能无效')
    elif u.soul == 740:
        u.give('圣灵下回合封属', 1, args[4], later=True, removable=False)
        _record(b, u, '下回合使属性技能无效')
    else:
        u.charges['圣灵下次封属'] = 1
        _record(b, u, '下次使属性技能无效')


def original_boosts_cleared(b, u, v, removed):
    # The real clear/steal notification carries all lost stages together.
    args = _original_args(b, u, 1690)
    if not (args and removed and v.hp and v is b.enemy(u)):
        return
    from .trial_effects import _applied
    if _applied(b, u, v, '石化', args[1]/100):
        _record(b, u, '强化被消除或吸取后石化')
        return
    b.purge(v)
    if u.hp and u is b.front(u.side):
        u.shield += u.maxhp//args[2]
        _record(b, u, '石化未生效后消回合并附加护盾')


def original_skip_pp_cost(b, u, v, mid):
    # This is a cost waiver, never permission to select an exhausted skill.
    return bool(mid in u.skills and v is b.enemy(u) and _original_args(b, u, 1932)
                and not owners.effective_shield(b, u))


def original_shield_broken(b, u, v, kind):
    # Clear the entry marker on loss for any reason, including consumption
    # or dispel while shield benefits are disabled. No break benefit is due.
    if kind == '盾' and _original_args(b, u, 1932):
        u.charges.pop('沧岚登场盾', None)


def original_leave(b, u, v, reason):
    # Leave notifications include the last defeated pet, before replacement.
    if (b.rules_version < 5 or not u.trial_only or u.soul not in (1014, 1932)
            or u is not b.front(u.side) or v is not b.enemy(u)):
        return
    mark = _V5[u.soul]
    if (u.uid, u.soul_eid) != (mark.owner, mark.eid):
        return
    _verified(u.soul, mark.eid, mark.expected)
    u.charges.pop('沧岚在场增伤', None)
    u.charges.pop('沧岚登场盾', None)
    if u.memory['永恒之水'] < 8:
        u.memory.pop('永恒之水', None)
    if reason == '阵亡' and not u.hp:
        for target in b.teams[v.side]:
            if target.memory.pop('蚀砚之泪', None):
                b.note(target, '沧岚被击败，蚀砚之泪消失')


def original_used(b, c):
    # Glossaries 432 and 476. Attack use is not conditional on hitting.
    u, v = c.user, c.target
    if not _valid_slot(b, c) or not _same_stay(b, c):
        return
    if not c.move.attack:
        if b.rules_version >= 6 and _original_args(b, u, 1482) and not getattr(c, '_trial_mine_armed', False):
            c._trial_mine_armed = True
            u.charges['归零诡雷'] = 1
            _record(b, u, '使用属性技能后布置归零诡雷')
        return
    args = _original_args(b, u, 1727, 1848, 1849, 1930, 1932, 1999)
    if not args:
        return
    if u.soul == 1999:
        _mishuli_attack(b, c)
        return
    if u.soul == 1727:
        # This cast's own KO verdict is later. Only the previous KO can
        # contribute to its true damage, even if the extra packet defeats.
        if (v.hp and owners.empowered_blade(b, u) and u.memory['北冥狂刃伤害']
                and not getattr(c, '_trial_blade_used', False)):
            c._trial_blade_used = True
            loss = b.damage(u, v, u.memory['北冥狂刃伤害'], '真实', reason='北冥狂刃')
            _record(b, u, '北冥狂刃附加真实伤害', loss=loss)
        return
    if u.soul == 1930:
        # A missing key does not establish that a real stack was exhausted.
        if u.memory.get('神羽') == 0 and v.hp:
            b.inflict(u, v, '睡眠')
            _record(b, u, '神羽耗尽后使用攻击尝试睡眠')
        return
    if u.soul == 1932:
        # 37807 can consume the entire shield between use and completion.
        if not owners.effective_shield(b, u) and owners.add_tear(b, v):
            _record(b, u, '无盾攻击后附加蚀砚之泪')
        return
    if u.soul == 1849:
        _monkey_attack(b, c, args)
    if u.hp and v.hp and _same_stay(b, c):
        key = _STARS[u.soul][0]
        v.give(key, args[1], removable=False)
        _record(b, u, '使用攻击后附加'+key)


def original_verdict(b, c, ko):
    """The engine has resolved survival, sacrifice and any replacement body."""
    u, v = c.user, c.target
    if (c.invalid or c.missed or not _same_stay(b, c) or not _valid_slot(b, c)
            or not _original_args(b, u, 1727, 1999)):
        return
    if u.soul == 1999:
        if not ko and v.hp:
            if '流血' in v.status:
                v.memory['入魅'] = 1
                _record(b, u, '未击败流血对手附加入魅')
            else:
                u.give('必中', 1, later=True)
                _record(b, u, '未击败对手下回合必中')
        return
    # Glossary 218. Snapshot real attack HP loss, never raw or extra damage.
    if not ko or v.hp or v.reserve or v.temp['主动退场']:
        return
    u.memory['北冥狂刃截止'] = b.turn+3
    u.memory['北冥狂刃伤害'] = u.temp.get('造成攻击伤害', c.damage if c.move.attack else 0)
    _record(b, u, '击败后升级北冥狂刃', attack_damage=u.memory['北冥狂刃伤害'])


def original_enemy_entry(b, u, v):
    if (not v.hp or v is not b.enemy(u) or not v.temp['已切换'] or v.stay != 1
            or not _original_args(b, u, 1727) or u.memory['霍光形态'] != 2
            or v.temp['威破登场'] == v.entries):
        return
    v.temp['威破登场'] = v.entries
    status = '害怕' if owners.empowered_blade(b, u) else '束缚'
    # The voluntary switch already uses the opponent's command. Provisionally
    # keep the status for its next actionable turn, like a late application.
    b.inflict(u, v, status, later=True)
    _record(b, u, '威破形态对主动切入者尝试'+status)


def original_defeated(b, u, v):
    # Glossary 413. The successor, not this defeated slot, owns the duration.
    mark = _V5[821]
    if (b.rules_version < 5 or not u.trial_only or u.hp or u.reserve or u is not b.front(u.side)
            or u.temp['主动退场'] or u.temp['不触发遗愿'] or u.memory['消逝']
            or (u.uid, u.soul, u.soul_eid) != (mark.owner, 821, mark.eid)):
        return
    args = _verified(u.soul, mark.eid, mark.expected)
    b.party[u.side]['后继攻击固定减伤'] = args[4]
    _record(b, u, '后继攻击与固定减伤', turns=args[4], percent=args[5])


def original_survive_damage(b, u, v, kind, loss, c):
    """M1017 is a death roll, after HP loss and before final defeat."""
    mark = _V5[1017]
    if (b.rules_version < 5 or not u.trial_only or u.hp or u.reserve or loss <= 0
            or u is not b.front(u.side) or v is not b.enemy(u) or u.temp['主动退场']
            or u.temp['不触发遗愿'] or u.memory['消逝'] or u.memory['玛洛迪斯重生判定']
            or (u.uid, u.soul, u.soul_eid) != (mark.owner, 1017, mark.eid)):
        return
    args = _verified(u.soul, mark.eid, mark.expected)
    # Spend the one roll before dispels can trigger another lethal packet.
    u.memory['玛洛迪斯重生判定'] = 1
    if b.chance(args[0]/100):
        # As in 3311, rebirth itself restores all HP. No PP or status clause.
        b.set_hp(u, u.maxhp, '复活', reason='玛洛迪斯重生')
        _record(b, u, '玛洛迪斯重生')
        if v.hp:
            b.clear_stages(v)
            b.purge(v)
        return
    if v.hp:
        later = bool(v.acted or v.temp['行动开始'] or v.temp['使用技能'] or (c and c.user is v))
        v.give('封属', args[2], later=later)
        _record(b, u, '玛洛迪斯未重生，令对手属性技能无效', turns=args[2], later=later)


def original_lethal_damage(b, u, v, kind, amount, c):
    args = _original_args(b, u, 821, 881, 1848)
    if not args or amount < u.hp or v is not b.enemy(u):
        return
    if u.soul == 881:
        # Glossary 102. All lethal packets in the first lethal turn retain
        # one HP. Only one battle-end grant, even after repeated hits at 1 HP.
        if not u.memory['圣光祝福回合']:
            u.memory['圣光祝福回合'] = u.temp['圣光祝福待结算'] = b.turn
            _record(b, u, '首次受到致死伤害触发圣光祝福')
        if u.memory['圣光祝福回合'] == b.turn:
            return max(0, u.hp-args[7])
        return
    if u.soul == 821:
        if u.entries != 1 or u.stay > args[1]:
            return
        # Glossaries 363, 366, 409 and 435. Reflect the lethal attack packet
        # after shield absorption, before reducing it to leave one HP.
        if kind == '攻击' and v.hp:
            b.damage(u, v, amount, '固定', reflected=True, reason='帝皇之御反弹致死攻击')
        _record(b, u, '首次登场保留体力')
        return max(0, min(amount, u.hp-args[3]))
    # The catalogue uses level 100. Mark the once-per-battle expenditure
    # before any purge response can recursively cause another lethal hit.
    if u.memory['星海保命']:
        return
    u.memory['星海保命'] = 1
    if v.hp:
        b.clear_stages(v)
        b.purge(v)
    if u.hp:
        b.heal(u, u.maxhp, skill=False)
        b.pp(u, 99)
        u.shield += u.hp
        u.cover += u.hp
        _record(b, u, '首次抵挡致死伤害并回复与增加双盾')
    return 0


def original_enter(b, u, v):
    if _original_args(b, u, 2008):
        resonator.activate(b, u)
        return
    args = _original_args(b, u, 1014, 1932, 821, 1690, 1848, 1849)
    if not args:
        return
    if u.soul in _STARS:
        if v.hp and v is b.enemy(u) and effectiveness(u.element, v.element) > 1:
            key = _STARS[u.soul][0]
            v.give(key, args[0], removable=False)
            _record(b, u, '天敌登场附加'+key)
    elif u.soul in (1014, 1932):
        # The upgraded soul's opaque [1, 1, 1] does not encode the shield value.
        shield = args[0] if u.soul == 1014 else 400
        u.shield += shield
        if u.soul == 1932:
            u.charges['沧岚登场盾'] = 1
        _record(b, u, f'登场护盾 +{shield}')
    elif u.soul == 821:
        if u.entries == 1:
            u.give('固有免控', args[0], removable=False)
            _record(b, u, f'首次登场免疫异常 {args[0]} 回合')
    elif b.change(u, args[0], ('def', 'spd')):
        _record(b, u, '登场双防提升')


def _jetro_start(b, u, v, args):
    # Snapshot all three comparisons before stage changes and their responses.
    rows = ((u.hp + u.stat('spe') < v.hp + v.stat('spe'), ('spe', 'acc')),
            (u.stat('atk') + u.stat('spa') < v.stat('atk') + v.stat('spa'), ('atk', 'spa')),
            (u.stat('def') + u.stat('spd') < v.stat('def') + v.stat('spd'), ('def', 'spd')))
    failed = sum(not (lower and b.change(v, -args[0], pair)) for lower, pair in rows)
    if failed:
        u.give('杰特洛未触发项数', 1, failed, removable=False)
    if failed == args[4]:
        b.purge(v)
        if u.soul == 1905:
            # Pair actual debits by slot. A missing fifth or an empty slot
            # never supplies a point. The official mixed-slot rule is pending.
            before = tuple(v.pp.values())
            b.pp(v, -args[5])
            for own, old, new in zip(u.pp, before, v.pp.values()):
                if new < old:
                    b.pp(u, old-new, [own])
    _record(b, u, f'能力比较未触发 {failed} 项')


def original_start(b, u, v):
    if _original_args(b, u, 2153):
        poluo.begin(b, u, v)
        return
    if _original_args(b, u, 2008):
        resonator.start(b, u)
        return
    args = _original_args(b, u, 1583, 1905, 1810, 1999)
    if not args or not v.hp or v is not b.enemy(u):
        return
    if u.soul == 1999:
        # The opponent's equipped set is sampled once, including the fifth.
        # Provisionally only the adjacent PP/damage bonus scales with count.
        if u.hp != v.hp:
            attacks = sum(move.attack for move in v.skills.values())
            low = u.hp < v.hp
            key = '米修莉属性回气' if low else '米修莉攻击增伤'
            value = 1+len(v.skills)-attacks if low else 20*(1+attacks)
            u.give(key, 1, value, removable=False)
            _record(b, u, key, value=value)
    elif u.soul != 1810:
        _jetro_start(b, u, v, args)
    elif not u.down and u.hp != v.hp:
        # Sample at turn start. Later stage/HP changes cannot flip sides.
        key, rate = ('固定百分比承伤降低', args[4]) if u.hp < v.hp else ('固定百分比输出提升', args[5])
        u.give(key, 1, rate, removable=False)
        _record(b, u, key, percent=rate)


def _canglan_finish(b, u, v, args):
    if u.temp['技能承伤']:
        # Soul 1014's raw description specifies damage only. Its formatted
        # summary says "attack" like 1932, so the distinction needs a live test.
        if u.soul == 1014:
            b.grant_attack_immunity(u, args[3])
            _record(b, u, '免疫下次攻击伤害')
        else:
            u.charges['免攻'] = max(1, u.charges['免攻'])
            _record(b, u, '抵挡下次攻击')
    else:
        amount, kind = (args[2], '固定') if u.soul == 1014 else (u.maxhp//4, '百分比')
        gain = b.heal(u, amount, skill=False)
        if gain and v.hp:
            b.damage(u, v, gain, kind)
        _record(b, u, '恢复体力并造成等量'+kind+'伤害', recovered=gain)
    if (u.soul == 1932 and u.hp and v.hp and v is b.enemy(u)
            and (u.memory['永恒之水'] or v.memory['永恒之水'])
            and (u.memory['蚀砚之泪'] or v.memory['蚀砚之泪'])):
        v.give('锁弱化', 2, later=True)
        _record(b, u, '水泪同场锁定对手能力下降状态')


def original_finish(b, u, v):
    if _original_args(b, u, 2153):
        poluo.finish(b, u, v)
        return
    args = _original_args(b, u, 881, 1014, 1932, 1579, 1583, 1905, 1690)
    if not args:
        return
    if u.soul == 881:
        if u.temp.pop('圣光祝福待结算', None) == b.turn:
            b.cleanse(u)
            u.charges['圣光祝福增伤'] = args[5]
            _record(b, u, '圣光祝福解除异常并获得攻击增伤', count=args[5], percent=args[6])
    elif u.soul in (1014, 1932):
        _canglan_finish(b, u, v, args)
    elif u.soul == 1579:
        _punish(b, u, v, args)
        _forgive(b, u, args)
    elif u.soul == 1690:
        if not u.up and b.cleanse(u):
            _record(b, u, '无能力提升时解除异常')
    elif failed := u.value('杰特洛未触发项数'):
        amount = u.maxhp//args[1] if u.soul == 1583 else u.maxhp*failed*args[1]//100
        gain = b.heal(u, amount, skill=False)
        _record(b, u, '能力比较后恢复体力', recovered=gain)


def _teammates(b, u):
    # Count roster slots, not reserve bodies. The three special species in
    # soulmark 1930 (皮皮, 比波, 波克尔) are outside the 120-pet roster.
    return sum(1 for p in b.teams[u.side] if p is not u and not p.memory['消逝']
               and (p.hp or b.rules_version >= 5 and p.reserve and p.reserve.hp))


def original_extra_attack_reduction(b, u, v, c):
    # Glossary 332. This is one independent multiplier. Other sources do
    # not share its teammate count, and viewing the formula spends nothing.
    args = _original_args(b, u, 1930)
    return _teammates(b, u)*args[0]/100 if args and v is b.enemy(u) else 0


def original_turn_end(b, u, v):
    if _original_args(b, u, 2008):
        resonator.turn_end(b, u, v)
        return
    # Glossaries 139/140 say turn end, though the formatted soul text
    # places them at battle-phase end. A switch cannot redirect the trigger.
    if b.rules_version >= 6 and (args := _original_args(b, u, 1482)) and v is b.enemy(u):
        def current():
            return u.entries, v.slot, v.entries

        if u.temp.pop('诡雷引爆', None) == current() and v.hp:
            loss = b.damage(u, v, args[1], '固定', reason='归零诡雷')
            _record(b, u, '归零诡雷回合结束附加固定伤害', loss=loss)
        if (u.temp.pop('归零屏障', None) == current() and u.hp
                and u is b.front(u.side) and v is b.enemy(u)):
            if v.hp:
                b.pp(v, -args[3])
            b.pp(u, args[4])
            _record(b, u, '归零屏障回合结束降低和恢复 PP')
        return
    # Glossary 285 gives 50 as a literal, not part of 1930's [5, 5, 5, 7].
    if _original_args(b, u, 1930) and (count := u.memory['神羽']) > 0:
        gain = b.heal(u, 50*count, skill=False)
        _record(b, u, '神羽回合结束回血', count=count, recovered=gain)


def original_team_after_turn(b, u, v):
    # Glossaries 285 and 329. The active teammate can be a standard pet.
    # Helper 189 describes increasing HP to a set value, not a heal.
    if (b.rules_version < 5 or not b.experimental or not u.hp or u is not b.front(u.side)
            or u.hp*2 >= u.maxhp or u.memory['消逝']):
        return
    for p in b.teams[u.side]:
        if (p is u or p.soul != 1930 or p.hp <= u.hp or p.memory['消逝']
                or p.memory['神羽'] <= 0 or not (mark := _mark(b, p))):
            continue
        _verified(p.soul, mark.eid, mark.expected)
        p.memory['神羽'] -= 1
        b.set_hp(u, p.hp, '增加体力', src=p, reason='神羽')
        _record(b, p, '消耗神羽增加队友体力', count=p.memory['神羽'])
        return


def _mishuli_decay(u):
    # Soul 1999 gives the values in its text, not in the opaque [1, 0].
    # stay includes this turn and resets upon leaving the field.
    return min(3, max(0, u.stay - 1))


def _mishuli_attack(b, c):
    u, v = c.user, c.target
    if not v.hp or not _same_stay(b, c) or getattr(c, '_trial_mishuli_used', False):
        return
    c._trial_mishuli_used = True
    ratio = 50 - 10*_mishuli_decay(u)
    loss = b.drain(u, v, v.maxhp*ratio//100, skill=False)
    _record(b, u, f'吸取对手最大体力的 {ratio}%', loss=loss)


def original_after_turn(b, u, v):
    if not _original_args(b, u, 1999):
        return
    if _mishuli_decay(u) < 3:
        gain = b.heal(u, 240, skill=False)
        _record(b, u, '递减在场先制与吸取比例并回血', recovered=gain)
    if amount := u.due_value('米修莉属性回气'):
        b.pp(u, amount)
        _record(b, u, '属性技能比较后恢复所有技能 PP', amount=amount)


def priority_bonus(b, u, mid):
    """Pure query. Priority is also requested when displaying available moves."""
    if mid not in u.skills:
        return 0
    timed = u.value(soul_turns.NEXT_PRIORITY) if b.rules_version >= 14 and u.trial_only else 0
    if hook := get_hook(b, u, 'priority_bonus'):
        return timed + hook(b, u, mid)
    if b.rules_version < 3 or u.uid not in (3577, 4605, 4355, 4677, 4808, 3740, 3512, 4358):
        return timed
    mark = _mark(b, u)
    if not mark:
        return 0
    args = _verified(u.soul, mark.eid, mark.expected)
    if u.uid == 3577:
        return args[1]  # Soul 881, glossary 436: all moves, including status.
    if u.uid == 4355:
        return args[2] if u.hp*args[1] < u.maxhp else 0
    if u.uid in (4677, 4808):
        # Glossary 297. A transformed skill retains its PP slot, not its type.
        resolve = getattr(b, 'effective_move', None) if b.rules_version >= 5 else None
        move = resolve(u, mid) if resolve else u.skills[mid]
        if u.uid == 4677:
            # 1879 describes +1 explicitly, its [1, 0] is not a parameter schema.
            return int(move.attack and move.special)
        if move.attack:
            return 3 - _mishuli_decay(u) + int(bool(u.value('米修莉攻击增伤')))
        return int(bool(u.value('米修莉属性回气')))
    if u.uid == 3740:
        return int(owners.effective_shield(b, u) > 0)
    if u.uid == 3512:
        return args[2] if u.entries == 1 and u.stay <= args[1] else 0
    if u.uid == 4358:
        failed = u.value('杰特洛未触发项数') if b.rules_version >= 5 else 0
        return args[3]*(failed if u.soul == 1905 else 1) if failed >= args[2] else 0
    turns, step = args[2:4]
    return b.turn//turns * step


def prepare(b, c):
    """Apply standing soul bonuses before move-specific power modifiers."""
    u = c.user
    if hook := get_hook(b, u, 'prepare'):
        if b._current_attack(c, u, c.target) and c.target.hp:
            hook(b, c)
        return
    if u.uid not in (4605, 4732, 4358, 4648, 4515) or not c.move.attack or c.invalid or c.missed:
        return
    mark = _mark(b, u)
    if not mark:
        return
    args = _verified(u.soul, mark.eid, mark.expected)
    if u.uid == 4605:
        # The clock in soulmark 1810 counts battle turns, including time off field.
        turns, step = args[:2]
        bonus = b.turn//turns * step
        c.power += bonus
        label = f'攻击威力 +{bonus}'
    elif u.uid == 4732:
        bonus = _teammates(b, u) * args[1]
        if not bonus:
            return
        c.multiplier *= 1 + bonus/100
        label = f'攻击伤害额外提升 {bonus}%'
    elif u.uid == 4358:
        # Soulmarks 1583 and 1905 specify the opponent's type, not this move's.
        factor = min(2, effectiveness(c.target.element, u.element))
        if factor <= 1:
            return
        c.multiplier *= factor
        label = f'天敌增伤 ×{factor:g}'
    elif u.uid in (4648, 4515):
        # Both weapons of 4515 guarantee critical strikes (glossaries 217 and 218).
        # Set the cast flag only. The engine still resolves critical immunity.
        c.crit = True
        label = '攻击必定致命一击'
    b.note(u, f'试验 · 魂印 {u.soul} 部分接入 · {label}')
    if b.ledger is not None:
        b.ledger.rule(b, u, '试验·魂印·'+label, True, soul=u.soul, eid=mark.eid,
                      args=list(args), power=c.power, multiplier=c.multiplier)


def after_attack(b, c):
    """Use the triggering clause to distinguish use, hit and positive damage."""
    u, v = c.user, c.target
    if not c.move.attack:
        return
    if ((b.rules_version >= 5 and u.uid in (3577, 3739))
            or (b.rules_version >= 6 and u.soul == 1482)):
        args = _original_args(b, u, 881, 1017, 1482)
        if not args or not _valid_slot(b, c) or not _same_stay(b, c):
            return
        if u.soul == 881:
            _light_attack(b, c, args)
            return
        if u.soul == 1482:
            # Glossary 138 requires a hit, unlike 881's attack-end condition.
            if c.invalid or c.missed or getattr(c, 'interrupted', False):
                return
            if not c.damage:
                if v.hp:
                    v.give('封属', 1, later=True)
                    _record(b, u, '归零强袭命中零伤，下回合封属', attack_damage=0)
                return
        elif c.invalid or c.missed or c.damage <= 0:
            u.give('必暴', 1, later=True)
            _record(b, u, '攻击伤害为零，下回合必暴', attack_damage=0)
            return
    if c.invalid or c.missed or c.damage <= 0:
        return
    if hook := get_hook(b, u, 'after_attack'):
        if b._current_attack(c, u, v):
            hook(b, c)
        return
    mark = _mark(b, u)
    if not mark or u.uid not in (3425, 3577, 3739, 4732, 4808, 4258, 4649, 4163):
        return
    args = _verified(u.soul, mark.eid, mark.expected)
    if u.uid == 3425:
        percent, threshold, bonus = args[:3]
        ratio = percent*(2 if u.value('圣灵回复翻倍') else 1)
        recovered = b.heal(u, c.damage*ratio//100, skill=False)
        label = '攻击回血'
        if recovered < threshold:
            u.give('圣灵回复翻倍', 1, later=True, removable=False)
            u.give('增伤', 1, bonus/100, later=True, removable=False)
            label += '与下回合加成'
    elif u.uid == 3577:
        threshold, divisor = args[2:4]
        if c.damage > threshold:
            b.damage(u, v, v.maxhp//divisor, '百分比')
            # Share the normal marker so a longer active seal is not shortened.
            v.give('封属', 1, later=True)
            label = '附伤与下回合封属'
        elif c.damage < threshold:
            b.drain(u, v, v.maxhp//args[5])
            u.give('必暴', 1, later=True)
            label = '吸取与下回合必暴'
        else:
            return
    elif u.uid == 3739:
        high, amount, low = args[3:6]
        if c.damage > high:
            b.drain(u, v, amount, '固定')
            label = '攻击后固定吸取'
        elif c.damage < low:
            u.give('必暴', 1, later=True)
            label = '下回合必暴'
        else:
            return
    elif u.uid == 4732:
        ratio = _teammates(b, u) * args[2]
        if not ratio:
            return
        b.heal(u, c.damage*ratio//100, skill=False)
        label = f'按攻击伤害的 {ratio}% 回血'
    elif u.uid == 4808:
        _mishuli_attack(b, c)
        return
    elif u.uid == 4258:
        # Glossary 138 bases both effects on the attack, not on the extra damage dealt.
        ratio, threshold = args[:2]
        amount = c.damage*ratio//100
        b.damage(u, v, amount, '百分比')
        b.heal(u, amount, skill=False)
        label = '归零强袭'
        if c.damage != threshold:
            seal = '封属' if c.damage < threshold else '封攻'
            v.give(seal, 1, later=True)
            label += '与下回合' + seal
    elif u.uid == 4649:
        if _same_stay(b, c):
            _monkey_attack(b, c, args)
        return
    elif u.uid == 4163:
        shield = owners.effective_shield(b, u)
        shielded = bool(shield and v.hp)
        if shielded:
            # Glossary 323: proportional drain. Trigger the status before
            # counting levels so the failure bonus can affect this hit.
            b.drain(u, v, shield*args[4]//100, skill=False)
            from .trial_effects import _applied
            if v.hp and not _applied(b, u, v, '石化', args[5]/100):
                b.change(u, args[6])
        levels = sum(n for n in u.stages.values() if n > 0)
        if levels and v.hp:
            b.damage(u, v, levels*args[3], '固定')
        elif not shielded:
            return
        label = '护盾吸取与石化判定' if shielded else '能力提升附加固定伤害'
    else:
        return
    b.note(u, f'试验 · 魂印 {u.soul} 部分接入 · {label}')
    if b.ledger is not None:
        b.ledger.rule(b, u, '试验·魂印·'+label, True, soul=u.soul, eid=mark.eid,
                      args=list(args), attack_damage=c.damage)
