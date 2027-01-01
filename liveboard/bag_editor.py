"""Local simulator loadouts. Storage and installing a side belong to the caller."""
from copy import deepcopy
from functools import partial
from uuid import uuid4

from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QGridLayout, QLineEdit,
                               QListWidget, QListWidgetItem, QMessageBox, QProgressBar,
                               QPushButton, QScrollArea, QSizePolicy, QSpinBox, QStyle,
                               QStyleOptionSpinBox, QTabBar, QWidget)

from pvp.catalog import NAMES, data
from .panels import DIM, GOLD, STYLE, WHITE, button, label, layout, panel


STATS = ('atk', 'spa', 'def', 'spd', 'spe', 'hp')
GEAR = {'suit': '套装', 'eye': '目镜', 'title': '称号'}
MARK_GROUPS = ('综合 280', '综合 255 / 体力 265', '圣战升级版', 'V8 升级版')
BLUE = '#91c5ff'
ROLE = Qt.ItemDataRole.UserRole
THEME = STYLE + """
QDialog#bag { background:#070d19; }
QFrame#panel { background:#0d1729; border:1px solid #223654; border-radius:10px; }
QLabel, QScrollArea { background:transparent; }
QLineEdit, QSpinBox { background:#091324; border:1px solid #30486a; padding:5px; }
QLineEdit:focus, QSpinBox:focus { border-color:#7eb6fd; }
QSpinBox::up-button, QSpinBox::down-button { background:#31496b; width:16px; }
QSpinBox::up-button:hover, QSpinBox::down-button:hover { background:#5781b0; }
QPushButton { background:#172947; border:1px solid #314e78; padding:5px 10px; }
QPushButton:hover { background:#263e61; border-color:#6193d7; }
QPushButton#primary { background:#89bcff; color:#061123; border:1px solid #89bcff;
    padding:6px 12px; font-size:13px; font-weight:700; }
QPushButton#primary:hover { background:#b2d4ff; }
QPushButton:disabled, QPushButton#primary:disabled { background:#101c30; color:#6c829e; border-color:#223451; }
QPushButton#select { text-align:left; padding:5px 8px; }
QPushButton#remove { color:#ff91a3; }
QPushButton#remove:disabled { color:#6c829e; }
QListWidget { background:#091121; border:1px solid #203452; border-radius:6px; outline:none; }
QListWidget::item { padding:6px 7px; border-bottom:1px solid #14233c; }
QListWidget::item:hover { background:#132744; }
QListWidget::item:selected { background:#203f6e; color:#f4f8ff; }
QProgressBar { border:none; border-radius:3px; background:#233854; }
QProgressBar::chunk { background:#74afff; border-radius:3px; }
QScrollBar::handle:vertical { background:#375277; }
QTabBar::tab { color:#b0c3df; padding:7px 8px; border-bottom:2px solid #233956; }
QTabBar::tab:selected { color:#9dccff; background:#142949; border-color:#78b6ff; }
QTabBar::tab:hover { background:#132540; }
"""


def _services():
    from pvp import bag_build, bag_catalog
    return bag_build, bag_catalog


def _search(hint):
    field = QLineEdit()
    field.setAccessibleName(hint)
    field.setPlaceholderText(hint)
    field.setClearButtonEnabled(True)
    return field


def _list(title):
    view = QListWidget()
    view.setAccessibleName(title)
    view.setUniformItemSizes(True)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    view.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
    return view


def _dialog(dialog, title, width, height):
    dialog.setObjectName('bag')
    dialog.setWindowTitle(title)
    dialog.setStyleSheet(THEME)
    screen = dialog.parentWidget().screen() if dialog.parentWidget() else dialog.screen()
    area = screen.availableGeometry()
    dialog.resize(min(area.width()-24, width), min(area.height()-64, height))


def _details(row):
    values = row.get('stats', {})
    stats = '    '.join(f'{NAMES[k]} {values[k]:+d}' for k in STATS if values.get(k))
    return '\n'.join(s for s in (stats, row.get('note')) if s)


class _Number(QSpinBox):
    """Keep scrolling the column from changing a build underneath the pointer."""

    def wheelEvent(self, event):
        event.ignore()

    def paintEvent(self, event):
        super().paintEvent(event)
        # Native arrows can be black on the simulator's dark controls.
        opt = QStyleOptionSpinBox()
        self.initStyleOption(opt)
        p = QPainter(self)
        for part in (QStyle.SubControl.SC_SpinBoxUp, QStyle.SubControl.SC_SpinBoxDown):
            rect = self.style().subControlRect(QStyle.ComplexControl.CC_SpinBox, opt, part, self)
            x, y = rect.center().toTuple()
            p.setPen(QColor(WHITE))
            p.drawLine(x-3, y, x+3, y)
            if part == QStyle.SubControl.SC_SpinBoxUp:
                p.drawLine(x, y-3, x, y+3)


class _Picker(QDialog):
    """Search the catalog without replacing a selection when typing or cancelling."""

    def __init__(self, title, entries, parent, *, selected=0, pet=False, marks=False):
        super().__init__(parent)
        _dialog(self, title, 556 if marks else 502, 526)
        box = layout(self, margin=14)
        header = layout(horizontal=True)
        header.addWidget(label(title, 17, WHITE, True))
        header.addStretch()
        self.count = label('', 12, BLUE)
        header.addWidget(self.count)
        box.addLayout(header)
        self.groups = None
        if marks:
            self.groups = QTabBar()
            self.groups.setAccessibleName('刻印分组')
            self.groups.setDrawBase(False)
            for name in ('全部', *MARK_GROUPS):
                self.groups.addTab(name)
            box.addWidget(self.groups)
        hint = '搜索名称、编号或属性' if pet else '搜索名称或编号'
        self.search = _search('搜索型号、编号、系列或主属性' if marks else hint)
        box.addWidget(self.search)
        self.options = _list(title)
        box.addWidget(self.options, 1)
        self.details = label('', 13, BLUE)
        self.details.setWordWrap(True)
        self.details.setMinimumHeight(48)
        box.addWidget(self.details)
        actions = layout(horizontal=True)
        if not pet:
            actions.addWidget(button('卸下', self._clear, 'flat'))
        actions.addStretch()
        actions.addWidget(button('取消', self.reject, 'flat'))
        self.confirm = button('新增方案' if pet else '装备', self.accept, 'primary')
        actions.addWidget(self.confirm)
        box.addLayout(actions)
        self.choice = None
        self.entries = entries
        self.rows = []
        for uid, row in entries.items():
            tag = row['element']+'系' if pet else ''
            if marks:
                focus = row['note'].split('，', 1)[0]
                tag = f"{focus}    满级 {sum(row['stats'].values())}    {row['group']}"
            text = f"{row['name']}    {tag}    #{uid}"
            haystack = text+' '+row.get('series', '')
            self.rows.append((uid, text, haystack.casefold().replace('·', '').replace(' ', '')))
        self.options.currentItemChanged.connect(self._describe)
        self.options.itemActivated.connect(self.accept)
        self.search.textChanged.connect(self._filter)
        if marks:
            self.groups.currentChanged.connect(lambda _: self._filter(self.search.text()))
        self.search.returnPressed.connect(self.accept)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self._filter('', selected)
        self.search.setFocus()

    def _filter(self, text, selected=0):
        query = text.casefold().replace('·', '').replace(' ', '')
        group = self.groups.currentIndex() if self.groups else 0
        current = 0
        with QSignalBlocker(self.options):
            self.options.clear()
            for uid, title, haystack in self.rows:
                if group and self.entries[uid]['group'] != MARK_GROUPS[group-1]:
                    continue
                if query not in haystack:
                    continue
                if uid == selected or str(uid) == query:
                    current = self.options.count()
                item = QListWidgetItem(title, self.options)
                item.setData(ROLE, uid)
                item.setToolTip(title)
            self.options.setCurrentRow(current if self.options.count() else -1)
        self.count.setText(f'{self.options.count()} / {len(self.entries)}')
        self._describe(self.options.currentItem())

    def _describe(self, item):
        self.confirm.setEnabled(item is not None)
        if item is None:
            self.details.setText('本组没有匹配项，请切换到「全部」查找。' if self.groups and
                                 self.groups.currentIndex() else '没有匹配项，请换个名称或编号。')
            return
        row = self.entries[item.data(ROLE)]
        info = _details(row)
        if 'element' in row:
            info = '种族值    '+'   '.join(f"{NAMES[k]} {row['stats'][NAMES[k]]}" for k in STATS)
        if row.get('series'):
            info = row['series']+'    '+info
        self.details.setText(info or item.text())

    def _clear(self):
        self.choice = 0
        super().accept()

    def accept(self):
        item = self.options.currentItem()
        if item:
            self.choice = item.data(ROLE)
            super().accept()


def _working_copy(document):
    """Reject unrepresentable inputs before Qt could silently clamp or discard them."""
    doc = deepcopy(document)
    if (not isinstance(doc, dict) or type(doc.get('version')) is not int or doc['version'] != 1
            or doc.keys() != {'version', 'pets', 'team', 'gear'}
            or not isinstance(doc.get('pets'), list) or not isinstance(doc.get('team'), list)
            or not isinstance(doc.get('gear'), dict)):
        raise ValueError('精灵背包格式有误，需要第 1 版背包。')
    keys = set()
    for pet in doc['pets']:
        if (not isinstance(pet, dict) or not isinstance(pet.get('key'), str) or not pet['key'].strip()
                or pet['key'] in keys or type(pet.get('uid')) is not int
                or not isinstance(pet.get('label', ''), str)):
            raise ValueError('方案标识为空、重复或精灵资料格式有误。')
        keys.add(pet['key'])
        effort = pet.setdefault('effort', {})
        if (not isinstance(effort, dict) or not effort.keys() <= NAMES.keys()
                or any(type(n) is not int or not 0 <= n <= 255 for n in effort.values())):
            raise ValueError('六项学习力分别需要 0 至 255 的整数。')
        iv = pet.setdefault('iv', 31)
        if type(iv) is not int or not 0 <= iv <= 31:
            raise ValueError('个体值需要 0 至 31 的整数。')
        marks = pet.setdefault('marks', [])
        if not isinstance(marks, list) or len(marks) > 3 or any(type(m) is not int for m in marks):
            raise ValueError('每份方案最多装备 3 枚刻印，编号应为整数。')
    team = doc['team']
    if (len(team) > 6 or any(not isinstance(k, str) or k not in keys for k in team)
            or len(team) != len(set(team))):
        raise ValueError('队伍最多 6 只，成员须指向不同的背包方案。')
    if doc['gear'].keys() - GEAR.keys() or any(type(doc['gear'].setdefault(k, 0)) is not int for k in GEAR):
        raise ValueError('整队装备编号应为整数。')
    return doc


class BagEditor(QDialog):
    """Edit a copy of a version-1 bag. Only accepted dialogs are applied by the host."""

    def __init__(self, document, parent=None):
        super().__init__(parent)
        self._doc = _working_copy(document)
        self._pets = {p['key']: p for p in self._doc['pets']}
        self._team = self._doc['team']
        self._gear = self._doc['gear']
        self.apply_side = None
        self.current = None
        self._roster = data(experimental=True)
        self._build, catalog = _services()
        self._marks = {k: v for k, v in catalog.marks().items() if v.get('group') in MARK_GROUPS}
        self._items = dict(suit=catalog.suits(), eye=catalog.eyes(), title=catalog.titles())
        _dialog(self, '精灵背包', 1050, 665)
        shell = layout(self, margin=12, spacing=9)
        header = layout(horizontal=True, spacing=12)
        header.addWidget(label('精灵背包', 21, WHITE, True))
        header.addWidget(label(f'试验版  ·  {len(self._roster)} 只精灵', 13, BLUE))
        header.addStretch()
        header.addWidget(label('同种精灵可存多套方案，出战限一只', 12, DIM))
        shell.addLayout(header)
        body = layout(horizontal=True, spacing=9)
        shell.addLayout(body, 1)
        body.addWidget(self._library(), 24)
        body.addWidget(self._scroll(self._editor(), 251), 43)
        body.addWidget(self._scroll(self._lineup(), 210), 33)
        footer = layout(horizontal=True, spacing=6)
        shell.addLayout(footer)
        self.message = label('', 12, GOLD)
        self.message.setWordWrap(True)
        self.message.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        footer.addWidget(self.message, 1)
        footer.addWidget(button('取消', self.reject, 'flat'))
        self.save = button('仅保存', self.accept)
        footer.addWidget(self.save)
        self.apply = []
        for side, name in enumerate(('我方', '对方')):
            action = button('保存并应用到'+name, partial(self._submit, side), 'primary')
            footer.addWidget(action)
            self.apply.append(action)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self._refresh(self._team[0] if self._team else next(iter(self._pets), None))

    @staticmethod
    def _scroll(content, width):
        view = QScrollArea()
        view.setWidgetResizable(True)
        view.setMinimumWidth(width)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        view.setWidget(content)
        return view

    def _library(self):
        card = panel()
        card.setMinimumWidth(136)
        col = layout(card, margin=11)
        row = layout(horizontal=True)
        row.addWidget(label('我的方案', 15, WHITE, True))
        row.addStretch()
        self.count = label('', 12, DIM)
        row.addWidget(self.count)
        col.addLayout(row)
        self.add = button('＋  新增精灵', self._add, 'primary')
        col.addWidget(self.add)
        self.search = _search('名称、编号或备注')
        self.search.setMinimumWidth(0)
        self.search.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.search.textChanged.connect(self._filter)
        col.addWidget(self.search)
        self.library = _list('背包方案')
        self.library.currentItemChanged.connect(self._select)
        col.addWidget(self.library, 1)
        row = layout(horizontal=True)
        self.copy = button('复制', self._copy)
        self.delete = button('删除', self._delete, 'remove')
        row.addWidget(self.copy)
        row.addWidget(self.delete)
        col.addLayout(row)
        return card

    def _editor(self):
        card = panel()
        col = layout(card, margin=12, spacing=8)
        self.placeholder = label('暂无方案\n\n点击「新增精灵」创建第一份方案', 14, DIM)
        self.placeholder.setWordWrap(True)
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col.addWidget(self.placeholder, 1)
        self.form = QWidget()
        col.addWidget(self.form, 1)
        form = layout(self.form, spacing=9)
        row = layout(horizontal=True)
        self.name = label('', 17, WHITE, True)
        self.name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row.addWidget(self.name, 1)
        self.join = button('加入出战', self._join)
        row.addWidget(self.join)
        form.addLayout(row)
        row = layout(horizontal=True)
        self.remark = _search('方案备注（选填）')
        self.remark.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.remark.textChanged.connect(self._rename)
        row.addWidget(self.remark, 1)
        row.addWidget(label('个体值', 12, DIM))
        self.iv = _Number()
        self.iv.setAccessibleName('个体值')
        self.iv.setRange(0, 31)
        self.iv.valueChanged.connect(partial(self._stat, 'iv'))
        row.addWidget(self.iv)
        form.addLayout(row)
        form.addWidget(panel('hairline'))
        row = layout(horizontal=True, spacing=6)
        row.addWidget(label('学习力', 15, WHITE, True))
        self.remaining = label('', 12, BLUE)
        row.addWidget(self.remaining)
        row.addStretch()
        self.reset = button('清零', self._zero, 'compact')
        row.addWidget(self.reset)
        form.addLayout(row)
        grid = QGridLayout()
        grid.setHorizontalSpacing(7)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(2, 1)
        self.effort, self.values, self.bars = {}, {}, {}
        for i, key in enumerate(STATS):
            grid.addWidget(label(NAMES[key]), i, 0)
            spin = _Number()
            spin.setRange(0, 255)
            spin.setMinimumWidth(67)
            spin.setAccessibleName(NAMES[key]+'学习力')
            spin.valueChanged.connect(partial(self._stat, key))
            self.effort[key] = spin
            grid.addWidget(spin, i, 1)
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setRange(0, 255)
            bar.setFixedHeight(6)
            bar.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            self.bars[key] = bar
            grid.addWidget(bar, i, 2)
            fill = button('补满', partial(self._fill, key), 'compact')
            fill.setAccessibleName('补满'+NAMES[key]+'学习力')
            fill.setToolTip('用剩余学习力补充本项，单项最多 255')
            grid.addWidget(fill, i, 3)
            self.values[key] = label('—', 15, BLUE, True)
            self.values[key].setAccessibleName('装备后'+NAMES[key])
            self.values[key].setMinimumWidth(46)
            grid.addWidget(self.values[key], i, 4, Qt.AlignmentFlag.AlignRight)
        form.addLayout(grid)
        note = label('右列为装备后的开局面板，尚未计入魂印', 12, DIM)
        note.setWordWrap(True)
        form.addWidget(note)
        form.addWidget(panel('hairline'))
        row = layout(horizontal=True)
        row.addWidget(label('刻印', 15, WHITE, True))
        self.mark_count = label('', 12, DIM)
        row.addWidget(self.mark_count)
        row.addStretch()
        row.addWidget(label('按分组、型号或编号搜索', 12, DIM))
        form.addLayout(row)
        self.marks = []
        for i in range(3):
            btn = button('', partial(self._mark, i), 'select')
            btn.setAccessibleName(f'刻印 {i+1}')
            btn.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            self.marks.append(btn)
            form.addWidget(btn)
        form.addStretch()
        return card

    def _lineup(self):
        card = panel()
        col = layout(card, margin=11, spacing=8)
        row = layout(horizontal=True)
        row.addWidget(label('出战队伍', 15, WHITE, True))
        self.team_count = label('', 12, BLUE)
        row.addWidget(self.team_count)
        row.addStretch()
        col.addLayout(row)
        self.team = _list('出战顺序')
        self.team.setMinimumHeight(188)
        self.team.currentItemChanged.connect(self._from_team)
        col.addWidget(self.team, 1)
        row = layout(horizontal=True, spacing=4)
        self.first = button('首发', partial(self._move, 0), 'compact')
        self.up = button('上移', partial(self._move, -1), 'compact')
        self.down = button('下移', partial(self._move, 1), 'compact')
        self.leave = button('移出', self._leave, 'compact')
        for b in (self.first, self.up, self.down, self.leave):
            row.addWidget(b)
        col.addLayout(row)
        col.addWidget(panel('hairline'))
        col.addWidget(label('整队装备', 15, WHITE, True))
        self.gear = {}
        for kind, title in GEAR.items():
            row = layout(horizontal=True)
            row.addWidget(label(title, 13, DIM))
            self.gear[kind] = btn = button('', partial(self._equip, kind), 'select')
            btn.setAccessibleName('整队'+title)
            btn.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            row.addWidget(btn, 1)
            col.addLayout(row)
        self.gear_note = label('', 12, DIM)
        self.gear_note.setWordWrap(True)
        col.addWidget(self.gear_note)
        return card

    def document(self):
        return deepcopy(self._doc)

    def _title(self, pet):
        uid = pet['uid']
        return self._roster[uid]['name'] if uid in self._roster else f'未收录精灵 #{uid}'

    def _item_text(self, key):
        pet = self._pets[key]
        text = self._title(pet)
        second = pet.get('label', '').strip() or f"#{pet['uid']}"
        return text+'\n'+second

    def _refresh(self, key):
        with QSignalBlocker(self.library):
            self.library.clear()
            for k in self._pets:
                item = QListWidgetItem(self._item_text(k), self.library)
                item.setData(ROLE, k)
                item.setToolTip(item.text())
                if k == key:
                    self.library.setCurrentItem(item)
        self._filter()
        self._select(self.library.currentItem())

    def _filter(self):
        q = self.search.text().casefold().strip()
        shown = 0
        first = -1
        for i in range(self.library.count()):
            item = self.library.item(i)
            pet = self._pets[item.data(ROLE)]
            visible = q in item.text().casefold() or q in str(pet['uid'])
            item.setHidden(not visible)
            if visible and first < 0:
                first = i
            shown += visible
        self.count.setText(f'{shown} / {len(self._pets)}')
        current = self.library.currentItem()
        if current is None or current.isHidden():
            self.library.setCurrentRow(first)
        self.placeholder.setText('没有匹配的方案' if q else '暂无方案\n\n点击「新增精灵」创建第一份方案')

    def _select(self, item):
        self.current = self._pets[item.data(ROLE)] if item else None
        for widget in (self.copy, self.delete):
            widget.setEnabled(self.current is not None)
        self.placeholder.setVisible(self.current is None)
        self.form.setVisible(self.current is not None)
        if self.current:
            pet = self.current
            uid = pet['uid']
            element = self._roster.get(uid, {}).get('element', '')
            title = self._title(pet) + (f'  ·  {element}系' if element else '')
            self.name.setText(title)
            self.name.setToolTip(f'{title}   #{uid}')
            with QSignalBlocker(self.remark):
                self.remark.setText(pet.get('label', ''))
            with QSignalBlocker(self.iv):
                self.iv.setValue(pet['iv'])
            for k, spin in self.effort.items():
                with QSignalBlocker(spin):
                    spin.setValue(pet['effort'].get(k, 0))
        self._show_team()
        self._preview()

    def _rename(self, text):
        key = self.current['key']
        self.current['label'] = text
        item = self.library.currentItem()
        item.setText(self._item_text(key))
        item.setToolTip(item.text())
        # Editing the search match itself must not redirect the next keystroke.
        if self.search.text():
            self.search.clear()
        self._show_team()

    def _append(self, pet):
        pet['key'] = key = uuid4().hex
        self._doc['pets'].append(pet)
        self._pets[key] = pet
        self.search.clear()
        self._refresh(key)
        self.library.scrollToItem(self.library.currentItem())

    def _add(self):
        dialog = _Picker('新增精灵', self._roster, self, pet=True)
        if dialog.exec():
            self._append(dict(uid=dialog.choice, label='', effort=dict.fromkeys(STATS, 0),
                              marks=[], iv=31))
        dialog.deleteLater()

    def _copy(self):
        pet = deepcopy(self.current)
        pet['label'] = (pet.get('label', '')+' 副本').strip()
        self._append(pet)
        self.remark.setFocus()
        self.remark.selectAll()

    def _delete(self):
        key = self.current['key']
        prompt = '删除「'+self._item_text(key).replace('\n', ' · ')+'」？'
        if key in self._team:
            prompt += '这份方案也会从出战队伍移除。'
        if QMessageBox.question(self, '删除方案', prompt, QMessageBox.StandardButton.Yes |
                                QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        if key in self._team:
            self._team.remove(key)
        row = self.library.currentRow()
        self.search.clear()
        self._doc['pets'].remove(self._pets.pop(key))
        remaining = list(self._pets)
        self._refresh(remaining[min(row, len(remaining)-1)] if remaining else None)

    def _stat(self, key, value):
        if key == 'iv':
            self.current['iv'] = value
        else:
            self.current['effort'][key] = value
        self._preview()

    def _zero(self):
        self.current['effort'] = dict.fromkeys(STATS, 0)
        self._select(self.library.currentItem())

    def _fill(self, key):
        free = 510 - sum(self.current['effort'].values())
        spin = self.effort[key]
        spin.setValue(min(255, spin.value()+max(0, free)))

    def _mark(self, slot):
        uid = self.current['uid']
        available = {k: v for k, v in self._marks.items() if not v['owners'] or uid in v['owners']}
        marks = self.current['marks']
        picker = _Picker('选择刻印', available, self, marks=True,
                         selected=marks[slot] if slot < len(marks) else 0)
        if picker.exec():
            marks[slot:slot+1] = [picker.choice] if picker.choice else []
            self._preview()
        picker.deleteLater()

    def _equip(self, kind):
        picker = _Picker('全队'+GEAR[kind], self._items[kind], self, selected=self._gear[kind])
        if picker.exec():
            self._gear[kind] = picker.choice
            self._preview()
        picker.deleteLater()

    @staticmethod
    def _display(btn, code, catalog, empty):
        if code is None:
            btn.setText(empty)
            btn.setToolTip(empty)
        elif code not in catalog:
            btn.setText(f'不可用  #{code}  ·  点击更换')
            btn.setToolTip(btn.text())
        else:
            row = catalog[code]
            btn.setText(row['name'] + ('   ·   '+row['group'] if row.get('group') else ''))
            btn.setToolTip(f"{row['name']}   #{code}\n"+_details(row))

    def _validate_gear(self):
        if self._gear['suit'] == 387 and self._gear['eye']:
            raise ValueError('腐蚀者面具已占用目镜位，请卸下外置目镜或更换套装。')
        for kind, items in self._items.items():
            code = self._gear[kind]
            if code and code not in items:
                raise ValueError(f'{GEAR[kind]} #{code} 已不可用，请更换或卸下。')

    def _validate_pet(self, pet):
        if pet['uid'] not in self._roster:
            raise ValueError('精灵不在当前图鉴中，请删除该方案。')
        if sum(pet['effort'].values()) > 510:
            raise ValueError('学习力总和不能超过 510。')
        for code in pet['marks']:
            if code not in self._marks:
                raise ValueError(f'刻印 #{code} 已不可用，请更换或卸下。')
            owners = self._marks[code]['owners']
            if owners and pet['uid'] not in owners:
                raise ValueError(f'当前精灵不能使用刻印 #{code}，请更换或卸下。')

    def _preview(self):
        self.message.clear()
        for kind, btn in self.gear.items():
            self._display(btn, self._gear[kind] or None, self._items[kind], '无'+GEAR[kind])
        occupied = self._gear['suit'] == 387
        self.gear_note.setText('腐蚀者面具已占用目镜位，不能叠加外置目镜。' if occupied else
                               '套装、目镜和称号对出战全队生效。点击装备可更换或卸下。')
        self.gear_note.setStyleSheet('font-size:12px;color:'+(GOLD if occupied else DIM))
        if occupied and not self._gear['eye']:
            self.gear['eye'].setText('腐蚀者面具占用')
            self.gear['eye'].setToolTip('更换或卸下腐蚀者套装后可以选择目镜')
        self.gear['eye'].setEnabled(not occupied or bool(self._gear['eye']))
        pet = self.current
        if pet:
            left = 510 - sum(pet['effort'].values())
            self.remaining.setText(f'剩余 {left} / 510' if left >= 0 else f'超出 {-left} 点')
            self.remaining.setStyleSheet('font-size:12px;color:'+(BLUE if left >= 0 else '#ff91a3'))
            for k, bar in self.bars.items():
                bar.setValue(pet['effort'].get(k, 0))
            self.mark_count.setText(f"{len(pet['marks'])} / 3")
            for i, btn in enumerate(self.marks):
                code = pet['marks'][i] if i < len(pet['marks']) else None
                self._display(btn, code, self._marks, f'＋  添加刻印 {i+1}')
        values = {}
        try:
            self._validate_gear()
            if pet:
                self._validate_pet(pet)
                values = self._build.preview(pet, self._gear, experimental=True)
        except ValueError as e:
            self.message.setText(str(e))
        for k, field in self.values.items():
            field.setText(str(values.get(k, '—')))

    def _team_index(self):
        if self.current:
            return next((i for i, key in enumerate(self._team)
                         if self._pets[key]['uid'] == self.current['uid']), None)
        return None

    def _show_team(self):
        selected = self.current['key'] if self.current else None
        with QSignalBlocker(self.team):
            # Keep the emitting item alive when a team click selects a scheme.
            self.team.setCurrentRow(-1)
            while self.team.count() > len(self._team):
                self.team.takeItem(self.team.count()-1)
            for i, key in enumerate(self._team):
                prefix = '首发' if not i else f'{i+1:02d}'
                pet = self._pets[key]
                text = self._title(pet)
                if pet.get('label'):
                    text += '  ·  '+pet['label']
                item = self.team.item(i) or QListWidgetItem(self.team)
                item.setText(f'{prefix}    {text}')
                item.setToolTip(item.text())
                item.setData(ROLE, key)
                if selected == key:
                    self.team.setCurrentItem(item)
        n = len(self._team)
        self.team_count.setText(f'{n} / 6')
        i = self.team.currentRow()
        self.first.setEnabled(i > 0)
        self.up.setEnabled(i > 0)
        self.down.setEnabled(0 <= i < n-1)
        self.leave.setEnabled(i >= 0)
        if i >= 0:
            self.join.setText('已出战')
        elif self._team_index() is not None:
            self.join.setText('替换同种方案')
        else:
            self.join.setText('加入出战' if n < 6 else '队伍已满')
        self.join.setEnabled(i < 0 and (n < 6 or self._team_index() is not None))
        for action in self.apply:
            action.setEnabled(bool(n))
            action.setToolTip('保存背包并按当前顺序出战' if n else '请先将至少一只精灵加入出战队伍')

    def _from_team(self, item):
        if item:
            self.search.clear()
            key = item.data(ROLE)
            self.library.setCurrentRow(list(self._pets).index(key))

    def _join(self):
        pos = self._team_index()
        if pos is not None:
            self._team[pos] = self.current['key']
        elif len(self._team) < 6:
            self._team.append(self.current['key'])
        self._show_team()

    def _move(self, offset):
        src = self.team.currentRow()
        dst = src + offset if offset else 0
        if src >= 0 and 0 <= dst < len(self._team):
            self._team.insert(dst, self._team.pop(src))
            self._show_team()

    def _leave(self):
        i = self.team.currentRow()
        if i >= 0:
            self._team.pop(i)
            self._show_team()

    def accept(self):
        self._submit(None)

    def _submit(self, side):
        if side is not None and not self._team:
            self.message.setText('请先将精灵加入出战队伍。')
            return
        if len({self._pets[k]['uid'] for k in self._team}) != len(self._team):
            self.message.setText('出战队伍有同种精灵，请移出重复成员。')
            return
        try:
            self._validate_gear()
        except ValueError as e:
            self.message.setText(str(e))
            return
        for pet in self._pets.values():
            try:
                self._validate_pet(pet)
                self._build.compile_member(pet, self._gear, experimental=True)
            except ValueError as e:
                self.search.clear()
                self.library.setCurrentRow(list(self._pets).index(pet['key']))
                self.message.setText(f'{self._title(pet)}  ·  {e}')
                return
        self.apply_side = side
        super().accept()
