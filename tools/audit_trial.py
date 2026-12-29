"""Generate an offline, human-readable report of partial trial coverage."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

from pvp.catalog import DEFAULT, data, loadout
from pvp.soul_group_d_middle import hero_groups
from pvp.state import CURRENT_RULES
from pvp.terms import expansion, references, trial_table
from pvp.trial import missing
from pvp.trial_effects import PHASE_EFFECTS, covered
from pvp.trial_souls import PARTIAL, partial_for

MIN_MISSING = 4


def frequent_missing(owners, fifths):
    """Count ordinary clauses once per skill, retaining all its preset owners."""
    skills = references()['skills']
    counts, fifth_counts = Counter(), Counter()
    pets = defaultdict(set)
    for sid, uids in owners.items():
        for (eid, _), done in zip(skills[str(sid)], covered(sid), strict=True):
            if not done:
                counts[eid] += 1
                fifth_counts[eid] += sid in fifths
                pets[eid].update(uids)
    ranked = sorted(counts, key=lambda eid: (-counts[eid], eid))
    return [(eid, counts[eid], fifth_counts[eid], len(pets[eid])) for eid in ranked if counts[eid] >= MIN_MISSING]


def added_clauses(old, new):
    """Keep repeated occurrences of the same effect in each skill."""
    changes = defaultdict(list)
    skills = references()['skills']
    for sid in old:
        for (eid, _), was, now in zip(skills[str(sid)], old[sid], new[sid], strict=True):
            if now and not was:
                changes[eid].append(sid)
    return changes


def phase_review(owners, fifths, moves):
    """Compare only newly handled rows. Pending dispatch never changes live totals."""
    old, new = ({sid: covered(sid, rules_version=v) for sid in moves} for v in (2, 3))
    changes = added_clauses(old, new)
    lines = ['', '## 分阶段效果核对', '']
    if CURRENT_RULES < 3:
        lines.append('当前引擎仍使用规则 2。下列规则 3 候选待联调，未计入上表，逐只缺项也按当前引擎列出。'
                     '魂印 881 的形态先制、1810 的威力和先制、1930 的增伤和回血同样待联调。')
    else:
        lines.append('下表列出规则 3 相对规则 2 新增的普通效果条数，已计入上表。旧回放仍按原版本结算。')
    lines += ['', '| 结算时点 | 效果编号 | 默认配招 | 其中第五 | 全部招式 |', '|---|---|---:|---:|---:|']
    for phase, eids in PHASE_EFFECTS.items():
        ids = [sid for eid in eids for sid in changes[eid]]
        codes = '、'.join(str(eid) for eid in eids if changes[eid])
        lines.append(f'| {phase} | {codes} | {sum(s in owners for s in ids)} | '
                     f'{sum(s in fifths for s in ids)} | {len(ids)} |')
    lines += ['', '38009 的 2105 [1]、36391 的 1767 [3, 37]、38541 的 1156 [3] 实参与类型定义不符，保留待核。']
    return lines


def version_review(trial, owners, fifths, moves, version):
    """Show the opt-in branch delta without counting it in older engines."""
    old, new = ({sid: covered(sid, rules_version=v) for sid in moves} for v in (version-1, version))
    before, after = partial_for(version-1), partial_for(version)
    lines = ['', f'## 规则 {version} 配招与魂印核对', '',
             (f'规则 {version} 候选待联调，未计入本分支当前覆盖率。' if CURRENT_RULES < version else
              f'规则 {version} 已纳入当前覆盖率。旧回放仍按原版本结算。'), '',
             f'| 范围 | 规则 {version-1} | 规则 {version} | 增量 |', '|---|---:|---:|---:|']
    for label, ids in (('默认配招', owners), ('默认第五技能', fifths), ('全部可选招式', moves)):
        total = sum(len(old[s]) for s in ids)
        a, b = (sum(sum(flags[s]) for s in ids) for flags in (old, new))
        lines.append(f'| {label} | {a} / {total} | {b} / {total} | +{b-a} |')
    lines.append(f'| 部分接入魂印 | {len(before)} | {len(after)} | +{len(after)-len(before)} |')
    if version == 4:
        effects = ((697, '无视伤害限制'), (1874, '自身弱化视作强化'), (1767, '对手强化视作弱化'),
                   (1304, '忽略双防'), (1400, '消回合反制'))
        lines += ['', '下列五类已包含在以上规则 4 增量中。'
                  + ('当前引擎尚未启用，实际伤害和消回合回调待联调。' if CURRENT_RULES < 4 else
                     '固有效果仅供本招伤害计算，双防忽略和反制按命中后的标记生效。')]
    else:
        effects = ((1709, '百分比附伤与未击败回血'), (1044, '吸强后增伤'), (582, '未击败后必暴'),
                   (164, '受击附异常'), (1188, '受击附异常或吸取'), (1322, '受击附异常或弱化'),
                   (1949, '复制强化后免异常'), (1959, '消回合后附异常或伤害翻倍'),
                   (60, '每回合固定伤害'), (1154, '随招低血双倍附伤'),
                   (886, '下次攻击忽略双防'), (883, '降低下只出战精灵最大体力'), (816, '免伤并反弹真实伤害'),
                   (195, '本招无视对手双防提升'), (761, '降低对手体力回复效果'),
                   (67, '击败后减少下只精灵最大体力'), (840, '击败后吸取下只精灵体力'),
                   (128, '回合内攻击伤害转化'), (574, '献祭后下招与下次命中'),
                   (753, '献祭后封锁对手全队属性技能'), (754, '献祭后增强下只精灵'),
                   (1655, '回合结束后结算 PP'), (1909, '重设体力并按条件重复'),
                   (2068, '异常未触发则回合结束后消回合'), (2255, '变为龙系与下次技能无效'),
                   (972, '出手时低体力免下次攻击伤害'), (1886, '消回合后降低对手输出'),
                   (2391, '改变幕色并记录'), (2392, '三色齐备召唤虚之彩'))
        lines += ['', '以下为本批部分共用词条，均已包含在规则 5 增量中。'
                  '1709 命中附伤和未击败回复按同一条计。195、761、67、840、886、883、816 共用引擎接口。']
    lines += ['', '| 效果 | 默认配招 | 其中第五 | 全部招式 |', '|---|---:|---:|---:|']
    changes = added_clauses(old, new)
    for eid, label in effects:
        ids = changes[eid]
        lines.append(f'| {eid} {label} | {sum(s in owners for s in ids)} | '
                     f'{sum(s in fifths for s in ids)} | {len(ids)} |')
    if version == 4:
        lines += ['', '29371 为零威力属性招，697 暂不接入。36391 仅接入无参的 1874，1767 仍待核实。'
                  '29048 按原参忽略 24% 双防，其余四招为 25%。28700 反制为感染，标准池 28090 的冰封保持独立。']
    else:
        lines += ['', '164、1188、1322 按有效命中的攻击招响应，零伤害仍可触发。'
                  '1959 暂按抵暴未判无效后、扣血前处理，36696 先清旧睡眠再附加新睡眠，'
                  '空消或异常未触发时伤害翻倍，待实战确认。'
                  '龙琰「龙契·苦」37742 的 883 [20, 100] 按用户确认跳过，保留未实现提示。']
    if version == 5:
        status = {m['id'] for pet in trial.values() for m in pet['skills']
                  if m['kind'] == '属性攻击' and m['id'] in owners and new[m['id']]}
        lines += ['', f'默认配招中列有普通效果的属性技能共 {len(status)} 招，'
                  f'{sum(any(new[s]) for s in status)} 招至少有一个处理分支，'
                  f'{sum(all(new[s]) for s in status)} 招的普通条均有处理分支。'
                  '处理分支可能有前置条件。涂蝶 29242 要求己方出现过红、黄、蓝三种幕，'
                  '驱逐后暂按保留召唤数量、离场时暂停行动结算处理。']
    complete = {s for s in owners if all(new[s]) and not all(old[s])}
    names = [f"{trial[uid]['name']} {s}" for s in sorted(complete & fifths) for uid in sorted(owners[s])]
    lines += ['', f'新增 {len(complete)} 招默认配招的普通效果均有处理分支。其中默认第五为'
              + '、'.join(names) + '。仍需验证实战顺序和隐藏效果。']
    if version == 4:
        lines += ['', '38625 的 1962 会连同本招 478 封属一起清除，38275 的 1963 多出参数 [1]，'
                  '28886 的 2237 需先处理属性招转为攻击招的条件。这三处仍列缺项。']
    if CURRENT_RULES < version:
        lines += ['', '| 精灵 | 候选魂印 | EID | 待联调分支 | 未实现 |', '|---|---|---|---|---|']
        for sid, mark in after.items():
            if before.get(sid) != mark:
                lines.append(f"| {trial[mark.owner]['name']} | [{sid}](https://api.seerapi.com/v1/soulmark/{sid}) "
                             f"| {mark.eid} | {mark.active} | {mark.missing} |")
    return lines


def expansion_labels(trial, defaults):
    owners = set(map(int, expansion()['pets']))
    slots = {(uid, m['id']): m['tags'] for uid in owners for m in trial[uid]['skills']}
    preset = [(uid, m) for uid in owners for m in defaults[uid]]
    unique = {sid: tags for (_, sid), tags in slots.items()}
    marks = {s['id']: s['tags'] for uid in owners for s in trial[uid]['souls']}
    lines = ['', f'## 扩展 {len(owners)} 只的 SeerAPI 分类标签', '',
             '分类供图鉴查找，独立于配招角色和结算条件。标签为空的技能仍可能有可结算的效果。', '',
             '| 范围 | 有分类 / 总数 | 覆盖率 |', '|---|---:|---:|']
    for name, rows in (('默认技能位', [slots[uid, m.id] for uid, m in preset]),
                       ('默认第五技能位', [slots[uid, m.id] for uid, m in preset if m.fifth]),
                       ('全部持有者与技能组合', slots.values()),
                       ('按技能编号去重', unique.values()), ('魂印', marks.values())):
        count = sum(map(bool, rows))
        lines.append(f'| {name} | {count} / {len(rows)} | {count / len(rows):.2%} |')
    old, new = (marks.keys() & (low | clear) for low, clear in (hero_groups(13), hero_groups(14)))
    pending = '、'.join(map(str, sorted(marks.keys() - new)))
    lines += ['', '## 规则 14 的结算变化', '',
              ('当前版本尚未启用规则 14，以下变化未计入当前结算。' if CURRENT_RULES < 14 else
               '规则 14 已启用以下分支。') + '这些分支不增加普通效果条数。', '',
              f'- 英雄之耀可判定的扩展队友魂印从 {len(old)} 枚增加到 {len(new)} 枚。',
              '- 该洛西斯双魔盾按物理或特殊攻击分别闪避，必中除外。携带 1769 用招后双盾并存时，灵魂干涉以 100% 概率尝试疲惫。',
              '- 至序圣华的处决印记最多 2 层，补位从出战回合起算 3 回合。贝狄薇尔的机械领域和尤莉米特的繁星赞美诗识别穿限攻击。',
              '- 上古炎兽存活时，对手免弱可满足指明烧伤的技能和魂印条件。虚拟烧伤不计入异常种数，也没有可清除的回合数。',
              '- 铃熙战阶末遇到无烧伤和流血的对手时，给对手双防和速度 +1 并禁疗。',
              '- 38273、37860 在对手选择攻击技能时先制再加 3。洞见 37989 可穿免攻，未穿到时才吸取体力。'
              '681 的必中仅限攻击技能。',
              '- 无极圣武攻击带武诛的对手时，按负等级计算对手的正防御等级。咤克斯、星礼、鲍尔斯的攻击减伤不再减少固定和百分比伤害。',
              '- 词条 843 与赫尔卡长老登场先制、米斯蒂克和至序圣华等的下回合先制分别计时。'
              '同类魂印的叠加和消除仍需实战核对。',
              '- 葬生魔莲、辛、乌瑞娅和帝皇铠甲补位时从登场者的回合起算。帝皇铠甲第五按四印实际剩余回合结算。',
              '', '质析 37124 的 1767 [0] 及其与未来指令的先后待核。灵魂干涉的疲惫时长暂按 1 回合。']
    if pending:
        lines += ['', f'扩展魂印 {pending} 仍待核。队友装备其中任一枚时，英雄之耀跳过开局层数判定。']
    return lines


def report(*, ranked_only=False):
    pool = data(experimental=True)
    all_owners = {s['id']: uid for uid, p in pool.items() if uid not in DEFAULT for s in p['souls']}
    if any(all_owners.get(sid) != mark.owner for sid, mark in (partial_for(5) | PARTIAL).items()):
        raise ValueError('已接入的试验魂印与当前图鉴归属不一致')
    if ranked_only:
        original = trial_table(ranked_only=True)['pets']
        pool = {uid: row for uid, row in pool.items() if str(uid) in original}
    trial = {uid: p for uid, p in pool.items() if uid not in DEFAULT}
    moves = {m['id'] for p in trial.values() for m in p['skills']}
    defaults = {uid: loadout(uid, experimental=True) for uid in trial}
    souls = {s['id']: uid for uid, p in trial.items() for s in p['souls']}
    partial = {sid: mark for sid, mark in PARTIAL.items() if mark.owner in trial}
    owners = defaultdict(set)
    fifths = set()
    for uid, team in defaults.items():
        for m in team:
            owners[m.id].add(uid)
            if m.fifth:
                fifths.add(m.id)
    title = '双榜 120' if ranked_only else f'{len(pool)} 只精灵'
    intro = ('名单采用项目内 2026-12-25 全段位竞技快照。' if ranked_only else
             '名单包含双榜和扩展精灵。幻影蝶没有独立第五技能。')
    lines = [
        f'# {title} 试验版覆盖清单', '',
        intro + f'标准池仍为原 24 只，其余 {len(trial)} 只仅用于试验。各范围按技能编号去重，默认配招包含第五技能。'
        '同一技能内重复的效果编号逐条计数。空数组没有可统计的普通效果。', '',
        '| 新增精灵范围 | 不同技能 | 已接入普通效果 | 未实现普通效果 | 接入率 |', '|---|---:|---:|---:|---:|']
    for title, ids in [('默认配招', owners), ('默认第五技能', fifths), ('全部可选招式', moves)]:
        flags = [flag for sid in ids for flag in covered(sid)]
        done = sum(flags)
        rate = f'{done/len(flags):.2%}' if flags else '—'
        lines.append(f'| {title} | {len(ids)} | {done} / {len(flags)} | {flags.count(False)} | {rate} |')
    lines += ['', '## 默认配招高频缺失词条', '',
              f'列出在默认配招中缺失至少 {MIN_MISSING} 次的普通效果。统计反映预设覆盖缺口，不能推断正式服使用频率。'
              '同一招式由多只精灵携带时，涉及精灵数包含所有携带者。', '',
              '| 效果编号 | 缺失次数 | 其中第五技能 | 涉及精灵数 |', '|---|---:|---:|---:|']
    for eid, count, fifth, pets in frequent_missing(owners, fifths):
        lines.append(f'| [{eid}](https://api.seerapi.com/v1/skill_effect_type/{eid}) | {count} | {fifth} | {pets} |')
    if ranked_only:
        lines += phase_review(owners, fifths, moves)
        for version in (4, 5):
            lines += version_review(trial, owners, fifths, moves, version)
    else:
        lines += ['', '历史版本对照仅统计当时的双榜名单，可用 `--ranked120` 查看。']
        lines += expansion_labels(trial, defaults)
    if CURRENT_RULES >= 6:
        lines += ['', '## 规则 6 时点复核', '',
                  '见[608 条术语与 47 个节点](../docs/SETTLEMENT.md)。此表只统计能分派的效果，'
                  '同一词条的生效时间、适用条件或反制顺序修正不会使计数增加。']
    if CURRENT_RULES >= 7:
        lines += ['', '规则 7 修正无极圣武开局的英雄之耀，增加当前体力和体力上限。普通效果计数不变。']
    if CURRENT_RULES >= 9:
        lines += ['', '规则 9 在被击败后效果前锁定全灭结果，更新环·源和镇世神岳·玄武的开局面板。']
        if 4333 in trial and 4972 in trial:
            lines += ['', '哀·拉伯克与菲姆梅德的魂印部分接入。逆维矩阵按攻击技能和属性技能分别检查 PP。']
    if CURRENT_RULES >= 10:
        lines += ['', '规则 10 识别浩域森罗携带效果 2190 的参数 11，按术语 306 分开处理登场、受伤、对手用招和回合末。'
                  '涂蝶的五色幕（420 至 425）按每次登场判定。']
    if CURRENT_RULES >= 11:
        from pvp.trial_review import CASES
        lines += ['', '## 规则 11 的待核对照', '',
                  '以下签名默认跳过。仅在试验对战中按技能编号逐项启用假设，详见[结算说明](../docs/SETTLEMENT.md)。'
                  '假设不计入接入率。', '',
                  '| 精灵 | 技能编号 | 普通效果 | 原始参数 |', '|---|---:|---:|---|']
        for mid, (uid, eid, args) in CASES.items():
            if uid in trial:
                lines.append(f"| {trial[uid]['name']} | {mid} | {eid} | {list(args)} |")
    lines += ['', '## 试验魂印', '',
              f'新增 {len(souls)} 个魂印中，{len(partial)} 个仅部分接入，{len(souls)-len(partial)} 个未实现。'
              '魂印单列，不计入普通技能效果。命中与造成正数伤害分开判定。零伤、溢出治疗、'
              '效果能否被消除及与随招效果的顺序待实战核实。', '',
              '| 精灵 | 魂印 | EID | 部分接入 | 未实现 |', '|---|---|---|---|---|']
    for soul, mark in partial.items():
        lines.append(f"| {trial[mark.owner]['name']} | [{soul}](https://api.seerapi.com/v1/soulmark/{soul}) "
                     f"| {mark.eid} | {mark.active} | {mark.missing} |")
    lines += ['', '## 逐只缺项', '', '招式按图鉴角色、先制和威力等信息推选，可自行改配。'
              '下表的「无缺项」只表示当前解释器能处理所列普通词条，不能用于推断实战准确率。'
              '点精灵名可查 SeerAPI 学习表，点魂印编号可查来源。未标注部分接入的魂印均未实现。', '',
              '| 精灵 | 试验魂印 | 默认招式与缺失效果编号 |',
              '|---|---|---|']
    for uid, p in trial.items():
        pet = f"[{uid} {p['name']}](https://api.seerapi.com/v1/pet/{uid})"
        marks = '、'.join(f'[{sid}](https://api.seerapi.com/v1/soulmark/{sid})'
                         + ('（部分接入）' if sid in partial else '') for sid in (s['id'] for s in p['souls'])) or '无魂印'
        notes = []
        for m in defaults[uid]:
            detail = '、'.join(missing(uid, m.id)) or '无缺项'
            notes.append(f'{m.name}（{detail}）')
        lines.append(f"| {pet} | {marks} | {'<br>'.join(notes)} |")
    lines += ['', '## 标准池', '', '、'.join(p['name'] for uid, p in pool.items() if uid in DEFAULT),
              '', '标准池的配招、魂印与待核实交互见[模拟器说明](README.md)。', '']
    return '\n'.join(lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path)
    parser.add_argument('--ranked120', action='store_true', help='仅统计原双榜 120 只并对照历史版本')
    args = parser.parse_args()
    text = report(ranked_only=args.ranked120)
    if args.output:
        args.output.write_text(text, encoding='utf8', newline='\n')
    else:
        print(text)
