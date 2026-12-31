"""scripts/check.py 的单元测试（仅标准库 unittest）。"""

import copy
import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_CHECK_PATH = ROOT / "scripts" / "check.py"

_spec = importlib.util.spec_from_file_location("draw_to_explain_check", _CHECK_PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)
validate = check.validate

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def make_scene():
    return {
        "id": "S1",
        "title": "完整镜头",
        "duration": 30,
        "nodes": [
            {"id": "a", "kind": "computer", "x": 360, "y": 510, "label": "本机", "value": "暂无记录"},
            {"id": "b", "kind": "server", "x": 1560, "y": 510},
            {"id": "c", "kind": "box", "x": 960, "y": 400, "label": "缓存"},
            {"id": "d", "kind": "bit", "x": 260, "y": 700, "value": "0"},
            {"id": "e", "kind": "block", "x": 700, "y": 650},
            {"id": "f", "kind": "glyph", "x": 960, "y": 500, "label": "木"},
            {"id": "g", "kind": "text", "x": 960, "y": 780, "value": "文本"},
        ],
        "events": [
            {"at": 0, "action": "画出", "targets": ["a", "b", "c", "d", "e", "f"], "seconds": 1.5},
            {"at": 1.5, "action": "画出", "targets": ["g"], "seconds": 0.5},
            {"at": 2, "action": "移动", "from": "a", "to": "b", "label": "请求", "seconds": 3},
            {"at": 5, "action": "移动", "target": "c", "x": 800, "y": 420, "seconds": 1},
            {"at": 6, "action": "改值", "target": "d", "value": "1"},
            {"at": 6.5, "action": "高亮", "target": "b", "seconds": 2.5},
            {"at": 9, "action": "隐藏", "target": "f"},
            {"at": 9, "action": "画出", "targets": ["f"], "seconds": 1},
            {"at": 10, "action": "停顿", "seconds": 4},
            {"at": 14, "action": "高亮", "target": "f", "seconds": 2},
            {"at": 16, "action": "改值", "target": "g", "value": "新值", "seconds": 1},
            {"at": 16, "action": "隐藏", "target": "c", "seconds": 0.5},
            {"at": 20, "action": "停顿", "seconds": 10},
        ],
        "cues": [
            [0, 4.5, "第一句"],
            [4.5, 10, "第二句，带标点"],
            [10.5, 30, "第三句"],
        ],
    }


def make_doc():
    return {
        "episode": "T01",
        "title": "测试集",
        "audience": "初学者",
        "sources": ["测试资料", "第二条资料"],
        "scenes": [make_scene()],
        "notes": {"extra": True},
        "version": 2,
    }


class ValidateTestCase(unittest.TestCase):
    def setUp(self):
        self.doc = make_doc()

    def fresh(self):
        return copy.deepcopy(self.doc)

    def assert_valid(self, doc=None):
        doc = self.fresh() if doc is None else doc
        self.assertIsNone(validate(doc))

    def assert_invalid(self, doc, *fragments):
        with self.assertRaises(ValueError) as ctx:
            validate(doc)
        message = str(ctx.exception)
        self.assertRegex(message, CJK_RE, "错误信息应包含中文")
        for fragment in fragments:
            self.assertIn(fragment, message)
        return message


class PositiveTests(ValidateTestCase):
    def test_full_document_is_valid(self):
        self.assert_valid()

    def test_empty_scene_list_is_allowed(self):
        doc = self.fresh()
        doc["scenes"] = []
        self.assert_valid(doc)

    def test_boundary_coordinates_and_minimum_duration(self):
        doc = self.fresh()
        scene = doc["scenes"][0]
        scene["duration"] = 1
        scene["nodes"] = [
            {"id": "A_1", "kind": "text", "x": 100, "y": 250},
            {"id": "B-2", "kind": "block", "x": 1820, "y": 805},
        ]
        scene["events"] = [
            {"at": 0, "action": "画出", "targets": ["A_1", "B-2"], "seconds": 0.1},
            {"at": 0.1, "action": "移动", "target": "A_1", "x": 100, "y": 805, "seconds": 0.1},
            {"at": 0.1, "action": "移动", "target": "A_1", "x": 1820, "y": 250, "seconds": 0.1},
            {"at": 0.2, "action": "隐藏", "target": "A_1"},
            {"at": 0.2, "action": "画出", "targets": ["A_1"], "seconds": 0.1},
            {"at": 0.3, "action": "停顿", "seconds": 0.7},
        ]
        scene["cues"] = [[0, 1, "一个字幕"]]
        self.assert_valid(doc)

    def test_maximum_duration_is_valid(self):
        doc = self.fresh()
        scene = doc["scenes"][0]
        scene["duration"] = 480
        scene["events"] = [
            {"at": 0, "action": "画出", "targets": ["a"], "seconds": 1},
            {"at": 0, "action": "停顿", "seconds": 479},
        ]
        scene["cues"] = [[0, 480, "最长镜头"]]
        self.assert_valid(doc)

    def test_same_time_events_keep_array_order(self):
        doc = self.fresh()
        scene = doc["scenes"][0]
        scene["events"] = [
            {"at": 3.25, "action": "画出", "targets": ["a"], "seconds": 1},
            {"at": 3.25, "action": "高亮", "target": "a", "seconds": 1},
            {"at": 3.25, "action": "改值", "target": "a", "value": "同刻改值"},
            {"at": 3.25, "action": "移动", "target": "a", "x": 400, "y": 400, "seconds": 0.5},
            {"at": 3.25, "action": "隐藏", "target": "a"},
        ]
        scene["cues"] = [[0, 30, "同刻事件"]]
        self.assert_valid(doc)

    def test_message_move_label_is_optional(self):
        doc = self.fresh()
        del doc["scenes"][0]["events"][2]["label"]
        self.assert_valid(doc)

    def test_multiple_scenes_with_distinct_ids(self):
        doc = self.fresh()
        second = copy.deepcopy(doc["scenes"][0])
        second["id"] = "S2"
        second["title"] = "第二镜"
        doc["scenes"].append(second)
        self.assert_valid(doc)


class RootTests(ValidateTestCase):
    def test_root_must_be_object(self):
        for bad in ([], "x", 3, None, True):
            with self.subTest(bad=bad):
                self.assert_invalid(bad)

    def test_root_required_fields(self):
        for key in ("episode", "title", "audience", "sources", "scenes"):
            with self.subTest(key=key):
                doc = self.fresh()
                del doc[key]
                self.assert_invalid(doc, key)

    def test_root_field_types(self):
        cases = [
            ("episode", 1),
            ("episode", None),
            ("title", ["x"]),
            ("audience", 3.5),
            ("sources", "资料"),
            ("sources", [1]),
            ("sources", {"a": 1}),
            ("scenes", {}),
            ("scenes", "S1"),
        ]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                doc = self.fresh()
                doc[key] = value
                self.assert_invalid(doc, key)


class SceneTests(ValidateTestCase):
    def test_scene_must_be_object(self):
        doc = self.fresh()
        doc["scenes"] = [[]]
        self.assert_invalid(doc, "第 1 个镜头")

    def test_scene_id_rules(self):
        for bad in ("", "S 1", "镜头", "a/b", "a.b", 5, None):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["id"] = bad
                self.assert_invalid(doc, "id")

    def test_scene_id_missing(self):
        doc = self.fresh()
        del doc["scenes"][0]["id"]
        self.assert_invalid(doc, "镜头", "id")

    def test_duplicate_scene_id(self):
        doc = self.fresh()
        doc["scenes"].append(copy.deepcopy(doc["scenes"][0]))
        self.assert_invalid(doc, "镜头 S1", "重复")

    def test_scene_required_fields(self):
        for key in ("title", "duration", "nodes", "events", "cues"):
            with self.subTest(key=key):
                doc = self.fresh()
                del doc["scenes"][0][key]
                self.assert_invalid(doc, "镜头 S1", key)

    def test_scene_title_type(self):
        doc = self.fresh()
        doc["scenes"][0]["title"] = 5
        self.assert_invalid(doc, "镜头 S1", "title")

    def test_duration_rules(self):
        for bad in (0, -5, 481, 30.0, True, "30", None):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["duration"] = bad
                self.assert_invalid(doc, "镜头 S1", "duration")

    def test_nodes_must_be_non_empty_list(self):
        for bad in ([], {}, "a", None):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["nodes"] = bad
                self.assert_invalid(doc, "镜头 S1", "nodes")

    def test_node_must_be_object(self):
        doc = self.fresh()
        doc["scenes"][0]["nodes"][0] = "a"
        self.assert_invalid(doc, "镜头 S1", "第 1 个节点")

    def test_node_id_rules(self):
        for bad in ("", "a b", "节点", 5, None):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["nodes"][0]["id"] = bad
                self.assert_invalid(doc, "镜头 S1", "第 1 个节点", "id")

    def test_node_id_missing(self):
        doc = self.fresh()
        del doc["scenes"][0]["nodes"][0]["id"]
        self.assert_invalid(doc, "镜头 S1", "第 1 个节点", "id")

    def test_duplicate_node_id(self):
        doc = self.fresh()
        doc["scenes"][0]["nodes"][1]["id"] = "a"
        self.assert_invalid(doc, "镜头 S1", "第 2 个节点", "重复")

    def test_node_kind_rules(self):
        doc = self.fresh()
        del doc["scenes"][0]["nodes"][0]["kind"]
        self.assert_invalid(doc, "镜头 S1", "第 1 个节点", "kind")
        for bad in ("Computer", "rocket", 5, None):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["nodes"][0]["kind"] = bad
                self.assert_invalid(doc, "镜头 S1", "第 1 个节点", "kind")

    def test_node_x_rules(self):
        for bad in (99, 1821, True, float("nan"), float("inf"), float("-inf"), "960", None, False):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["nodes"][0]["x"] = bad
                self.assert_invalid(doc, "镜头 S1", "第 1 个节点", "x")

    def test_node_y_rules(self):
        for bad in (249, 806, float("nan"), False, "510"):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["nodes"][0]["y"] = bad
                self.assert_invalid(doc, "镜头 S1", "第 1 个节点", "y")

    def test_node_missing_coordinate(self):
        for axis in ("x", "y"):
            with self.subTest(axis=axis):
                doc = self.fresh()
                del doc["scenes"][0]["nodes"][0][axis]
                self.assert_invalid(doc, "镜头 S1", "第 1 个节点", axis)

    def test_node_label_and_value_types(self):
        for key in ("label", "value"):
            with self.subTest(key=key):
                doc = self.fresh()
                doc["scenes"][0]["nodes"][0][key] = 5
                self.assert_invalid(doc, "镜头 S1", "第 1 个节点", key)


class EventTests(ValidateTestCase):
    def test_events_must_be_list(self):
        for bad in ({}, "a", None):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["events"] = bad
                self.assert_invalid(doc, "镜头 S1", "events")

    def test_event_must_be_object(self):
        doc = self.fresh()
        doc["scenes"][0]["events"][1] = "x"
        self.assert_invalid(doc, "镜头 S1", "第 2 个事件")

    def test_event_at_rules(self):
        for bad in (-0.1, 30.5, True, float("nan"), float("inf"), "0", None):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["events"][0]["at"] = bad
                self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "at")

    def test_event_at_missing(self):
        doc = self.fresh()
        del doc["scenes"][0]["events"][0]["at"]
        self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "at")

    def test_event_action_rules(self):
        doc = self.fresh()
        del doc["scenes"][0]["events"][0]["action"]
        self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "action")
        for bad in ("飞行", "draw", 5, None):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["events"][0]["action"] = bad
                self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "action")

    def test_events_must_be_non_decreasing(self):
        doc = self.fresh()
        doc["scenes"][0]["events"][2]["at"] = 1.0
        self.assert_invalid(doc, "镜头 S1", "第 3 个事件", "非递减")

    def test_seconds_rules_for_timed_actions(self):
        for bad in (0, -1, True, "1", float("nan"), float("inf"), None):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["events"][1]["seconds"] = bad
                self.assert_invalid(doc, "镜头 S1", "第 2 个事件", "seconds")

    def test_seconds_missing_for_timed_actions(self):
        cases = {
            "画出": 0,
            "高亮": 5,
            "停顿": 8,
        }
        for action, index in cases.items():
            with self.subTest(action=action):
                doc = self.fresh()
                del doc["scenes"][0]["events"][index]["seconds"]
                self.assert_invalid(doc, "镜头 S1", f"第 {index + 1} 个事件", "seconds")

    def test_event_end_must_not_exceed_duration(self):
        doc = self.fresh()
        doc["scenes"][0]["events"][0]["seconds"] = 30.5
        self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "超过镜头时长")
        doc = self.fresh()
        doc["scenes"][0]["events"][8]["seconds"] = 30.5
        self.assert_invalid(doc, "镜头 S1", "第 9 个事件", "超过镜头时长")

    def test_draw_targets_rules(self):
        for bad in ([], "a", {}, None):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["events"][0]["targets"] = bad
                self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "targets")

    def test_draw_targets_missing(self):
        doc = self.fresh()
        del doc["scenes"][0]["events"][0]["targets"]
        self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "targets")

    def test_draw_unknown_target(self):
        doc = self.fresh()
        doc["scenes"][0]["events"][0]["targets"] = ["a", "zzz"]
        self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "zzz")

    def test_draw_duplicate_in_same_event(self):
        doc = self.fresh()
        doc["scenes"][0]["events"] = [
            {"at": 0, "action": "画出", "targets": ["a", "a"], "seconds": 1},
        ]
        self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "重复画出")

    def test_draw_already_visible_across_events(self):
        doc = self.fresh()
        doc["scenes"][0]["events"][1]["targets"] = ["a"]
        self.assert_invalid(doc, "镜头 S1", "第 2 个事件", "已经可见")

    def test_move_message_requires_both_endpoints(self):
        for field in ("from", "to"):
            with self.subTest(field=field):
                doc = self.fresh()
                del doc["scenes"][0]["events"][2][field]
                self.assert_invalid(doc, "镜头 S1", "第 3 个事件", field)

    def test_move_message_unknown_node(self):
        for field in ("from", "to"):
            with self.subTest(field=field):
                doc = self.fresh()
                doc["scenes"][0]["events"][2][field] = "zz"
                self.assert_invalid(doc, "镜头 S1", "第 3 个事件", "zz")

    def test_move_message_before_draw(self):
        doc = self.fresh()
        doc["scenes"][0]["events"][0] = {
            "at": 0,
            "action": "移动",
            "from": "a",
            "to": "b",
            "seconds": 1,
        }
        self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "尚未画出")

    def test_move_forms_must_not_mix(self):
        doc = self.fresh()
        doc["scenes"][0]["events"][2]["x"] = 400
        self.assert_invalid(doc, "镜头 S1", "第 3 个事件", "混用")
        doc = self.fresh()
        doc["scenes"][0]["events"][3]["from"] = "a"
        self.assert_invalid(doc, "镜头 S1", "第 4 个事件", "混用")

    def test_move_without_any_form(self):
        doc = self.fresh()
        doc["scenes"][0]["events"][2] = {"at": 2, "action": "移动", "seconds": 1}
        self.assert_invalid(doc, "镜头 S1", "第 3 个事件", "移动")

    def test_shift_move_requires_target_and_coordinates(self):
        doc = self.fresh()
        del doc["scenes"][0]["events"][3]["target"]
        self.assert_invalid(doc, "镜头 S1", "第 4 个事件", "target")
        for axis in ("x", "y"):
            with self.subTest(axis=axis):
                doc = self.fresh()
                del doc["scenes"][0]["events"][3][axis]
                self.assert_invalid(doc, "镜头 S1", "第 4 个事件", axis)

    def test_shift_move_target_must_be_visible(self):
        doc = self.fresh()
        doc["scenes"][0]["events"][0] = {
            "at": 0,
            "action": "移动",
            "target": "a",
            "x": 400,
            "y": 400,
            "seconds": 1,
        }
        self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "尚未画出")

    def test_shift_move_coordinate_range(self):
        for axis, bad in (("x", 99), ("x", 1900), ("y", 200), ("y", 900), ("x", True), ("y", float("nan"))):
            with self.subTest(axis=axis, bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["events"][3][axis] = bad
                self.assert_invalid(doc, "镜头 S1", "第 4 个事件", axis)

    def test_move_label_must_be_string(self):
        doc = self.fresh()
        doc["scenes"][0]["events"][2]["label"] = 5
        self.assert_invalid(doc, "镜头 S1", "第 3 个事件", "label")
        doc = self.fresh()
        doc["scenes"][0]["events"][3]["label"] = 5
        self.assert_invalid(doc, "镜头 S1", "第 4 个事件", "label")

    def test_set_value_rules(self):
        doc = self.fresh()
        del doc["scenes"][0]["events"][4]["target"]
        self.assert_invalid(doc, "镜头 S1", "第 5 个事件", "target")
        doc = self.fresh()
        del doc["scenes"][0]["events"][4]["value"]
        self.assert_invalid(doc, "镜头 S1", "第 5 个事件", "value")
        for bad in (1, None, ["x"]):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["events"][4]["value"] = bad
                self.assert_invalid(doc, "镜头 S1", "第 5 个事件", "value")

    def test_set_value_requires_visible_target(self):
        doc = self.fresh()
        doc["scenes"][0]["events"] = [
            {"at": 0, "action": "画出", "targets": ["a"], "seconds": 1},
            {"at": 1, "action": "隐藏", "target": "a"},
            {"at": 2, "action": "改值", "target": "a", "value": "晚了"},
        ]
        self.assert_invalid(doc, "镜头 S1", "第 3 个事件", "尚未画出或已隐藏")
        doc = self.fresh()
        doc["scenes"][0]["events"] = [
            {"at": 0, "action": "改值", "target": "a", "value": "太早"},
        ]
        self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "尚未画出或已隐藏")

    def test_highlight_rules(self):
        doc = self.fresh()
        doc["scenes"][0]["events"] = [
            {"at": 0, "action": "高亮", "target": "a", "seconds": 1},
        ]
        self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "尚未画出")
        doc = self.fresh()
        del doc["scenes"][0]["events"][5]["seconds"]
        self.assert_invalid(doc, "镜头 S1", "第 6 个事件", "seconds")
        doc = self.fresh()
        del doc["scenes"][0]["events"][5]["target"]
        self.assert_invalid(doc, "镜头 S1", "第 6 个事件", "target")

    def test_hide_rules(self):
        doc = self.fresh()
        doc["scenes"][0]["events"] = [
            {"at": 0, "action": "隐藏", "target": "a"},
        ]
        self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "尚未画出")
        doc = self.fresh()
        doc["scenes"][0]["events"] = [
            {"at": 0, "action": "画出", "targets": ["a"], "seconds": 1},
            {"at": 1, "action": "隐藏", "target": "a"},
            {"at": 2, "action": "隐藏", "target": "a"},
        ]
        self.assert_invalid(doc, "镜头 S1", "第 3 个事件", "尚未画出或已隐藏")
        doc = self.fresh()
        del doc["scenes"][0]["events"][6]["target"]
        self.assert_invalid(doc, "镜头 S1", "第 7 个事件", "target")
        doc = self.fresh()
        doc["scenes"][0]["events"][6]["seconds"] = 0
        self.assert_invalid(doc, "镜头 S1", "第 7 个事件", "seconds")

    def test_pause_rules(self):
        doc = self.fresh()
        del doc["scenes"][0]["events"][8]["seconds"]
        self.assert_invalid(doc, "镜头 S1", "第 9 个事件", "seconds")
        for bad in (0, -2, True, "4"):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["events"][8]["seconds"] = bad
                self.assert_invalid(doc, "镜头 S1", "第 9 个事件", "seconds")

    def test_same_time_use_before_draw_is_invalid(self):
        doc = self.fresh()
        doc["scenes"][0]["events"] = [
            {"at": 0, "action": "高亮", "target": "a", "seconds": 1},
            {"at": 0, "action": "画出", "targets": ["a"], "seconds": 1},
        ]
        self.assert_invalid(doc, "镜头 S1", "第 1 个事件", "尚未画出")

    def test_error_message_locates_scene_and_event(self):
        doc = self.fresh()
        doc["scenes"][0]["events"][1]["seconds"] = 0
        message = self.assert_invalid(doc, "镜头 S1", "第 2 个事件")
        self.assertIn("：", message)

    def test_error_message_uses_scene_id_of_second_scene(self):
        doc = self.fresh()
        second = copy.deepcopy(doc["scenes"][0])
        second["id"] = "S2"
        second["title"] = "第二镜"
        doc["scenes"].append(second)
        doc["scenes"][1]["events"][3]["x"] = 5000
        self.assert_invalid(doc, "镜头 S2", "第 4 个事件", "x")


class CueTests(ValidateTestCase):
    def test_cues_must_be_non_empty_list(self):
        for bad in ([], {}, "a", None):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["cues"] = bad
                self.assert_invalid(doc, "镜头 S1", "cues")

    def test_cues_missing(self):
        doc = self.fresh()
        del doc["scenes"][0]["cues"]
        self.assert_invalid(doc, "镜头 S1", "cues")

    def test_cue_shape(self):
        for bad in ([0, 1], [0, 1, "x", 2], "abc", {"start": 0}):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["cues"] = [bad]
                self.assert_invalid(doc, "镜头 S1", "第 1 条字幕")

    def test_cue_time_range(self):
        for bad in ([-1, 2, "x"], [0, 31, "x"], [2, 2, "x"], [3, 2, "x"]):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["cues"] = [bad]
                self.assert_invalid(doc, "镜头 S1", "第 1 条字幕")

    def test_cue_numbers_must_be_finite_and_not_bool(self):
        for bad in ([float("nan"), 2, "x"], [0, float("inf"), "x"], [True, 2, "x"], ["0", 2, "x"]):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["cues"] = [bad]
                self.assert_invalid(doc, "镜头 S1", "第 1 条字幕")

    def test_cue_text_must_be_non_empty_string(self):
        for bad in ("", "   ", None, 5, ["文本"]):
            with self.subTest(bad=bad):
                doc = self.fresh()
                doc["scenes"][0]["cues"] = [[0, 2, bad]]
                self.assert_invalid(doc, "镜头 S1", "第 1 条字幕")

    def test_cues_must_not_overlap(self):
        doc = self.fresh()
        doc["scenes"][0]["cues"] = [[0, 4, "第一句"], [3, 5, "第二句"]]
        self.assert_invalid(doc, "镜头 S1", "第 2 条字幕", "重叠")

    def test_cues_must_be_ordered(self):
        doc = self.fresh()
        doc["scenes"][0]["cues"] = [[5, 6, "第一句"], [1, 2, "第二句"]]
        self.assert_invalid(doc, "镜头 S1", "第 2 条字幕", "未按顺序")

    def test_touching_cues_are_allowed(self):
        doc = self.fresh()
        doc["scenes"][0]["cues"] = [[0, 3, "第一句"], [3, 6, "第二句"], [6, 30, "第三句"]]
        self.assert_valid(doc)


if __name__ == "__main__":
    unittest.main()
