"""Isolated Qt interactions. The host owns the file and the actual battle."""
from importlib.util import find_spec
from types import SimpleNamespace
import unittest
from unittest.mock import patch


def bag(*uids):
    return dict(version=1, pets=[dict(key=str(i), uid=u, iv=31, effort={}, marks=[])
                                 for i, u in enumerate(uids)], team=[], gear=dict(suit=0, title=0, eye=0))


def services():
    def item(name, stats, **kwargs):
        return dict(name=name, stats=stats, note='面板预览', **kwargs)

    catalog = SimpleNamespace(
        marks=lambda: {
            11: item('星辉', {'hp': 20}, group='综合 280', series='晨光', owners=[]),
            12: item('星辉·速', {'spe': 10}, group='综合 255 / 体力 265', series='晨光', owners=[]),
            13: item('限定', {'atk': 15}, group='圣战升级版', series='专属', owners=[4950]),
            14: item('星海', {'def': 25}, group='V8 升级版', series='夜空', owners=[]),
            15: item('未入选型号', {}, group='其它', series='其它', owners=[]),
        },
        eyes=lambda: {1301041: item('漫游者-S', {'spe': 20})},
        suits=lambda: {365: item('套装甲', {'atk': 3}), 387: item('腐蚀者', {})},
        titles=lambda: {494: item('称号甲', {'hp': 7})},
    )

    def preview(member, gear, *, experimental):
        assert experimental
        if len(member['marks']) == 3 and set(member['marks']) <= {11, 12}:
            raise ValueError('同系列刻印最多装备 2 枚。')
        stats = {k: member['iv']+member['effort'].get(k, 0) for k in ('atk','spa','def','spd','spe','hp')}
        items = [catalog.marks()[i] for i in member['marks']]
        items += [getattr(catalog, k+'s')()[v] for k, v in gear.items() if v]
        for row in items:
            for k, value in row['stats'].items():
                stats[k] += value
        return stats

    def compile_member(member, gear, *, experimental):
        return dict(uid=member['uid'], panel=preview(member, gear, experimental=experimental))

    return SimpleNamespace(preview=preview, compile_member=compile_member), catalog


@unittest.skipUnless(find_spec('PySide6'), 'Desktop dependencies')
class BagWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from liveboard import bag_editor
        from PySide6.QtWidgets import QApplication
        cls.ui = bag_editor
        cls.app = QApplication.instance() or QApplication(['bag', '-platform', 'offscreen'])

    def editor(self, document):
        with patch.object(self.ui, '_services', return_value=services()):
            w = self.ui.BagEditor(document)
        self.addCleanup(w.close)
        w.show()
        self.app.processEvents()
        return w

    def pick(self, click, query, expected, *, clear=False):
        from PySide6.QtCore import QTimer
        found = []

        def choose():
            dialog = self.app.activeModalWidget()
            if not isinstance(dialog, self.ui._Picker):
                return
            try:
                dialog.search.setText(query)
                item = dialog.options.currentItem()
                found.append(item.data(self.ui.ROLE) if item else None)
                if clear:
                    dialog._clear()
                elif item:
                    dialog.confirm.click()
            finally:
                if dialog.isVisible():
                    dialog.reject()

        QTimer.singleShot(0, choose)
        click()
        self.assertEqual(found, [expected])

    def test_add_search_duplicate_edit_and_cancel(self):
        original = bag()
        w = self.editor(original)
        self.assertFalse(w.apply[0].isEnabled())
        self.assertTrue(w.placeholder.isVisible())
        self.pick(w.add.click, '帝皇之戎', 4950)
        w.remark.setText('高速')
        w.iv.setValue(27)
        w.effort['spe'].setValue(252)
        w.copy.click()
        w.remark.setText('满攻')
        w.effort['atk'].setValue(255)
        a, b = w.document()['pets']
        self.assertNotEqual(a['key'], b['key'])
        self.assertEqual(a['uid'], b['uid'])
        self.assertEqual(a['effort']['atk'], 0)
        self.assertEqual(b['iv'], 27)
        w.search.setText('高速')
        self.assertFalse(w.library.item(0).isHidden())
        self.assertTrue(w.library.item(1).isHidden())
        w.search.setText('4950')
        self.assertEqual(w.count.text(), '2 / 2')
        w.reject()
        self.assertEqual(w.result(), w.DialogCode.Rejected)
        self.assertIsNone(w.apply_side)
        self.assertEqual(original, bag())

    def test_roster_lookup_by_number_element_and_empty_result(self):
        w = self.editor(bag())
        picker = self.ui._Picker('新增精灵', w._roster, w, pet=True)
        self.addCleanup(picker.close)
        self.assertEqual(picker.options.count(), len(self.ui.data(experimental=True)))
        picker.search.setText('次元战斗')
        self.assertIn(4950, [picker.options.item(i).data(self.ui.ROLE)
                             for i in range(picker.options.count())])
        picker.search.setText('找不到的精灵')
        self.assertFalse(picker.confirm.isEnabled())
        self.pick(w.add.click, '4950', 4950)
        self.assertEqual(w.current['uid'], 4950)

    def test_filtered_edits_and_deletion_only_touch_visible_plan(self):
        doc = bag(4950, 3711)
        doc['team'] = ['1','0']
        w = self.editor(doc)
        self.assertEqual(w.current['key'], '1')
        w.search.setText('没有这个备注')
        self.assertIsNone(w.current)
        self.assertFalse(w.delete.isEnabled())
        w.search.setText('4950')
        self.assertEqual(w.current['key'], '0')
        w.remark.setText('速攻')
        w.search.setText('速攻')
        msg = self.ui.QMessageBox
        with patch.object(msg, 'question', return_value=msg.StandardButton.Yes):
            w.delete.click()
        self.assertEqual(w.document()['team'], ['1'])
        self.assertEqual(w.document()['pets'], [doc['pets'][1]])

    def test_budget_reject_hidden_invalid_member_then_fix_and_save(self):
        doc = bag(4950, 3711)
        doc['pets'][0]['effort'] = {'hp': 255}
        w = self.editor(doc)
        w._fill('spe')
        self.assertEqual(w.effort['spe'].value(), 255)
        self.assertIn('剩余 0', w.remaining.text())
        w.effort['def'].setValue(1)
        self.assertIn('超出 1', w.remaining.text())
        self.assertEqual(w.values['hp'].text(), '—')
        w.library.setCurrentRow(1)
        w.save.click()
        self.assertIn('510', w.message.text())
        self.assertEqual(w.library.currentRow(), 0)
        self.assertTrue(w.isVisible())
        w.reset.click()
        self.assertIn('剩余 510', w.remaining.text())
        w.save.click()
        self.assertEqual(w.result(), w.DialogCode.Accepted)
        self.assertIsNone(w.apply_side)
        result = w.document()
        result['pets'].clear()
        self.assertEqual(len(w.document()['pets']), 2)
        self.assertEqual(doc['pets'][0]['effort'], {'hp': 255})

    def test_mark_search_exclusive_filter_three_slots_and_removal(self):
        w = self.editor(bag(4950, 3711))
        self.pick(w.marks[0].click, '晨光', 11)
        self.pick(w.marks[1].click, '12', 12)
        self.pick(w.marks[2].click, '星辉', 11)
        self.assertIn('同系列', w.message.text())
        w.accept()
        self.assertTrue(w.isVisible())
        self.pick(w.marks[2].click, '限定', 13)
        self.assertEqual(w.current['marks'], [11, 12, 13])
        self.assertEqual(w.values['atk'].text(), '46')
        self.pick(w.marks[1].click, '12', 12, clear=True)
        self.assertEqual(w.current['marks'], [11, 13])
        w.library.setCurrentRow(1)
        self.pick(w.marks[0].click, '限定', None)
        self.assertEqual(w.current['marks'], [])

    def test_four_groups_keep_exact_variant_and_find_other_groups(self):
        w = self.editor(bag(4950))
        picker = self.ui._Picker('选择刻印', w._marks, w, marks=True)
        self.addCleanup(picker.close)
        self.assertEqual(picker.groups.count(), 5)
        self.assertEqual(picker.options.count(), 4)
        for i, title in enumerate(('综合 280', '综合 255 / 体力 265', '圣战升级版', 'V8 升级版'), 1):
            self.assertEqual(picker.groups.tabText(i), title)
            picker.groups.setCurrentIndex(i)
            self.assertEqual(picker.options.count(), 1)
            self.assertEqual(picker.options.currentItem().data(self.ui.ROLE), 10+i)
        picker.search.setText('体力265')
        self.assertFalse(picker.confirm.isEnabled())
        picker.groups.setCurrentIndex(0)
        self.assertEqual(picker.options.currentItem().data(self.ui.ROLE), 12)
        picker.search.clear()
        self.assertEqual(picker.options.count(), 4)
        self.pick(w.marks[0].click, 'v8', 14)
        self.assertEqual(w.document()['pets'][0]['marks'], [14])
        self.assertIn('星海', w.marks[0].text())

    def test_whole_team_preview_and_occupied_eye_is_never_silently_discarded(self):
        w = self.editor(bag(4950, 3711))
        self.pick(w.gear['eye'].click, '漫游', 1301041)
        self.pick(w.gear['suit'].click, '套装甲', 365)
        self.pick(w.gear['title'].click, '494', 494)
        w.library.setCurrentRow(1)
        self.assertEqual([w.values[k].text() for k in ('atk','hp','spe')], ['34','38','51'])
        self.pick(w.gear['suit'].click, '腐蚀者', 387)
        self.assertIn('占用目镜', w.gear_note.text())
        w.save.click()
        self.assertIn('卸下', w.message.text())
        self.assertEqual(w.document()['gear']['eye'], 1301041)
        self.pick(w.gear['eye'].click, '漫游', 1301041, clear=True)
        self.assertFalse(w.gear['eye'].isEnabled())
        self.assertEqual(w.values['spe'].text(), '31')
        self.pick(w.gear['suit'].click, '套装甲', 365)
        self.assertTrue(w.gear['eye'].isEnabled())

    def test_team_cap_replace_same_species_reorder_and_delete(self):
        w = self.editor(bag(4950, 3711, 4766, 3788, 3432, 4946, 3586, 4950))
        for i in range(6):
            w.library.setCurrentRow(i)
            w.join.click()
        w.library.setCurrentRow(6)
        self.assertFalse(w.join.isEnabled())
        w.library.setCurrentRow(7)
        self.assertIn('替换', w.join.text())
        w.join.click()
        self.assertEqual(w.document()['team'], ['7','1','2','3','4','5'])
        w.team.setCurrentRow(3)
        self.assertEqual(w.current['key'], '3')
        w.first.click()
        self.assertEqual(w.document()['team'][:3], ['3','7','1'])
        w.down.click()
        self.assertEqual(w.document()['team'][:3], ['7','3','1'])
        w.up.click()
        w.leave.click()
        self.assertEqual(w.document()['team'], ['7','1','2','4','5'])
        w.team.setCurrentRow(0)
        msg = self.ui.QMessageBox
        with patch.object(msg, 'question', return_value=msg.StandardButton.No):
            w.delete.click()
        self.assertEqual(len(w.document()['pets']), 8)
        with patch.object(msg, 'question', return_value=msg.StandardButton.Yes):
            w.delete.click()
        self.assertEqual(w.document()['team'], ['1','2','4','5'])
        self.assertNotIn('7', [p['key'] for p in w.document()['pets']])

    def test_empty_save_and_both_application_targets(self):
        w = self.editor(bag())
        w.save.click()
        self.assertEqual(w.result(), w.DialogCode.Accepted)
        self.assertEqual(w.document(), bag())
        for side in (0, 1):
            w = self.editor(bag(4950))
            w.join.click()
            w.apply[side].click()
            self.assertEqual(w.result(), w.DialogCode.Accepted)
            self.assertEqual(w.apply_side, side)
            self.assertEqual(w.document()['team'], ['0'])

    def test_reject_invalid_documents_and_show_unavailable_gear(self):
        for bad in (dict(bag(), version=2), dict(bag(), team=['unknown']),
                    dict(bag(4950), team=['0','0'])):
            with self.assertRaises(ValueError):
                self.editor(bad)
        bad = bag(4950)
        bad['pets'][0]['marks'] = [11]*4
        with self.assertRaises(ValueError):
            self.editor(bad)
        bad = bag(4950, 4950)
        bad['team'] = ['0','1']
        w = self.editor(bad)
        w.apply[0].click()
        self.assertIn('同种精灵', w.message.text())
        self.assertIsNone(w.apply_side)
        invalid = bag()
        invalid['gear']['eye'] = 999
        w = self.editor(invalid)
        w.accept()
        self.assertIn('不可用', w.message.text())
        self.assertTrue(w.isVisible())

    def test_common_window_sizes_and_controls(self):
        w = self.editor(bag(4950, 3711))
        w.join.click()
        for width, height in ((680, 360), (800, 470), (900, 570), (1050, 665), (1366, 768)):
            w.resize(width, height)
            self.app.processEvents()
            self.assertEqual((w.width(), w.height()), (width, height))
            for area in w.findChildren(self.ui.QScrollArea):
                self.assertEqual(area.horizontalScrollBar().maximum(), 0)
            for button in (w.save, *w.apply):
                self.assertTrue(w.rect().contains(button.geometry()))


if __name__ == '__main__':
    unittest.main()
