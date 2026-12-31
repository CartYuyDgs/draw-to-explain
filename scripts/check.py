"""draw-to-explain 剧本 JSON 校验。

只依赖标准库；对外暴露 validate(doc)：
合法文档返回 None，非法文档抛出带中文说明的 ValueError。
"""

from __future__ import annotations

import math
import re

ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
NODE_KINDS = ("computer", "server", "box", "bit", "block", "glyph", "text")
ACTIONS = ("画出", "移动", "改值", "高亮", "隐藏", "停顿")
EPS = 1e-9

X_MIN, X_MAX = 100, 1820
Y_MIN, Y_MAX = 250, 805
DURATION_MIN, DURATION_MAX = 1, 480


def _is_number(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _is_integer(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _fmt(value) -> str:
    return repr(value)


def validate(doc):
    """校验剧本对象；合法返回 None，非法 raise ValueError。"""
    if not isinstance(doc, dict):
        raise ValueError("文档：根节点必须是 JSON 对象")

    prefix = "文档："
    for key in ("episode", "title", "audience"):
        if key not in doc:
            raise ValueError(prefix + f"缺少必填字段 {key}")
        if not isinstance(doc[key], str):
            raise ValueError(prefix + f"{key} 必须是字符串，当前为 {_fmt(doc[key])}")

    if "sources" not in doc:
        raise ValueError(prefix + "缺少必填字段 sources")
    sources = doc["sources"]
    if not isinstance(sources, list):
        raise ValueError(prefix + "sources 必须是字符串数组")
    for index, item in enumerate(sources, 1):
        if not isinstance(item, str):
            raise ValueError(prefix + f"sources 第 {index} 项必须是字符串")

    if "scenes" not in doc:
        raise ValueError(prefix + "缺少必填字段 scenes")
    scenes = doc["scenes"]
    if not isinstance(scenes, list):
        raise ValueError(prefix + "scenes 必须是数组")

    seen_scene_ids = set()
    for index, scene in enumerate(scenes, 1):
        _validate_scene(scene, index, seen_scene_ids)

    return None


def _validate_scene(scene, index, seen_scene_ids):
    if not isinstance(scene, dict):
        raise ValueError(f"第 {index} 个镜头：必须是 JSON 对象")

    sid = scene.get("id")
    label = sid if isinstance(sid, str) and sid else f"#{index}"
    prefix = f"镜头 {label}："

    if "id" not in scene:
        raise ValueError(prefix + "缺少必填字段 id")
    if not isinstance(sid, str) or not ID_RE.match(sid):
        raise ValueError(prefix + f"id 只能包含字母、数字、下划线和短横线，当前为 {_fmt(sid)}")
    if sid in seen_scene_ids:
        raise ValueError(prefix + f"id 重复：{sid}")
    seen_scene_ids.add(sid)

    if "title" not in scene:
        raise ValueError(prefix + "缺少必填字段 title")
    if not isinstance(scene["title"], str):
        raise ValueError(prefix + "title 必须是字符串")

    if "duration" not in scene:
        raise ValueError(prefix + "缺少必填字段 duration")
    duration = scene["duration"]
    if not _is_integer(duration):
        raise ValueError(prefix + f"duration 必须是整数秒，当前为 {_fmt(duration)}")
    if not (DURATION_MIN <= duration <= DURATION_MAX):
        raise ValueError(
            prefix + f"duration 必须在 {DURATION_MIN} 到 {DURATION_MAX} 秒之间，当前为 {duration}"
        )

    if "nodes" not in scene:
        raise ValueError(prefix + "缺少必填字段 nodes")
    nodes = scene["nodes"]
    if not isinstance(nodes, list) or not nodes:
        raise ValueError(prefix + "nodes 必须是非空数组")

    positions = _validate_nodes(nodes, prefix)

    if "events" not in scene:
        raise ValueError(prefix + "缺少必填字段 events")
    events = scene["events"]
    if not isinstance(events, list):
        raise ValueError(prefix + "events 必须是数组")
    _validate_events(events, duration, positions, prefix)

    if "cues" not in scene:
        raise ValueError(prefix + "缺少必填字段 cues")
    cues = scene["cues"]
    if not isinstance(cues, list) or not cues:
        raise ValueError(prefix + "cues 必须是非空数组")
    _validate_cues(cues, duration, prefix)


def _validate_nodes(nodes, prefix):
    positions = {}
    for index, node in enumerate(nodes, 1):
        nprefix = prefix + f"第 {index} 个节点："
        if not isinstance(node, dict):
            raise ValueError(nprefix + "必须是 JSON 对象")

        if "id" not in node:
            raise ValueError(nprefix + "缺少必填字段 id")
        nid = node["id"]
        if not isinstance(nid, str) or not ID_RE.match(nid):
            raise ValueError(nprefix + f"id 只能包含字母、数字、下划线和短横线，当前为 {_fmt(nid)}")
        if nid in positions:
            raise ValueError(nprefix + f"id 重复：{nid}")

        if "kind" not in node:
            raise ValueError(nprefix + f"节点 {nid} 缺少必填字段 kind")
        kind = node["kind"]
        if kind not in NODE_KINDS:
            raise ValueError(
                nprefix + f"节点 {nid} 的 kind 必须是 {'/'.join(NODE_KINDS)} 之一，当前为 {_fmt(kind)}"
            )

        for axis, lo, hi in (("x", X_MIN, X_MAX), ("y", Y_MIN, Y_MAX)):
            if axis not in node:
                raise ValueError(nprefix + f"节点 {nid} 缺少必填字段 {axis}")
            value = node[axis]
            if not _is_number(value):
                raise ValueError(nprefix + f"节点 {nid} 的 {axis} 必须是有限数值，当前为 {_fmt(value)}")
            if not (lo <= value <= hi):
                raise ValueError(
                    nprefix + f"节点 {nid} 的 {axis} 必须在 {lo} 到 {hi} 之间，当前为 {value}"
                )

        for key in ("label", "value"):
            if key in node and node[key] is not None and not isinstance(node[key], str):
                raise ValueError(nprefix + f"节点 {nid} 的 {key} 必须是字符串")

        positions[nid] = [node["x"], node["y"]]
    return positions


def _validate_events(events, duration, positions, prefix):
    visible = {nid: False for nid in positions}
    prev_at = None

    for index, event in enumerate(events, 1):
        eprefix = prefix + f"第 {index} 个事件："
        if not isinstance(event, dict):
            raise ValueError(eprefix + "必须是 JSON 对象")

        if "at" not in event:
            raise ValueError(eprefix + "缺少必填字段 at")
        at = event["at"]
        if not _is_number(at):
            raise ValueError(eprefix + f"at 必须是有限数值，当前为 {_fmt(at)}")
        if at < -EPS or at > duration + EPS:
            raise ValueError(eprefix + f"at 必须在 0 到 {duration} 秒之间，当前为 {at}")
        if prev_at is not None and at < prev_at - EPS:
            raise ValueError(
                eprefix + f"at={at} 早于上一个事件的 at={prev_at}，事件必须按时间非递减排列"
            )
        prev_at = at

        if "action" not in event:
            raise ValueError(eprefix + "缺少必填字段 action")
        action = event["action"]
        if action not in ACTIONS:
            raise ValueError(eprefix + f"未知 action：{_fmt(action)}，只支持 {'/'.join(ACTIONS)}")

        if action == "画出":
            if "targets" not in event:
                raise ValueError(eprefix + "画出事件缺少必填字段 targets")
            targets = event["targets"]
            if not isinstance(targets, list) or not targets:
                raise ValueError(eprefix + "画出事件的 targets 必须是非空数组")
            _require_seconds(event, at, duration, eprefix, action, required=True)
            for target in targets:
                _check_ref(target, positions, eprefix, action)
                if visible[target]:
                    raise ValueError(eprefix + f"节点 {target} 已经可见，不能重复画出")
                visible[target] = True

        elif action == "移动":
            has_message = "from" in event or "to" in event
            has_shift = "target" in event or "x" in event or "y" in event
            if has_message and has_shift:
                raise ValueError(eprefix + "移动事件不能同时混用 from/to 和 target/x/y")
            if not has_message and not has_shift:
                raise ValueError(eprefix + "移动事件需要提供 from/to（消息）或 target/x/y（平移）")
            _require_seconds(event, at, duration, eprefix, action, required=True)
            if "label" in event and event["label"] is not None and not isinstance(event["label"], str):
                raise ValueError(eprefix + "移动事件的 label 必须是字符串")
            if has_message:
                if "from" not in event:
                    raise ValueError(eprefix + "移动消息事件缺少必填字段 from")
                if "to" not in event:
                    raise ValueError(eprefix + "移动消息事件缺少必填字段 to")
                _require_visible(event["from"], positions, visible, eprefix, action)
                _require_visible(event["to"], positions, visible, eprefix, action)
            else:
                if "target" not in event:
                    raise ValueError(eprefix + "移动事件缺少必填字段 target")
                if "x" not in event or "y" not in event:
                    raise ValueError(eprefix + "移动事件必须同时提供 x 和 y")
                tid = event["target"]
                _require_visible(tid, positions, visible, eprefix, action)
                _check_point(event["x"], event["y"], eprefix, tid)
                positions[tid] = [event["x"], event["y"]]

        elif action == "改值":
            if "target" not in event:
                raise ValueError(eprefix + "改值事件缺少必填字段 target")
            tid = event["target"]
            _require_visible(tid, positions, visible, eprefix, action)
            if "value" not in event:
                raise ValueError(eprefix + "改值事件缺少必填字段 value")
            if not isinstance(event["value"], str):
                raise ValueError(eprefix + f"改值事件的 value 必须是字符串，当前为 {_fmt(event['value'])}")
            _require_seconds(event, at, duration, eprefix, action, required=False)

        elif action == "高亮":
            if "target" not in event:
                raise ValueError(eprefix + "高亮事件缺少必填字段 target")
            _require_visible(event["target"], positions, visible, eprefix, action)
            _require_seconds(event, at, duration, eprefix, action, required=True)

        elif action == "隐藏":
            if "target" not in event:
                raise ValueError(eprefix + "隐藏事件缺少必填字段 target")
            tid = event["target"]
            _require_visible(tid, positions, visible, eprefix, action)
            _require_seconds(event, at, duration, eprefix, action, required=False)
            visible[tid] = False

        else:  # 停顿
            _require_seconds(event, at, duration, eprefix, action, required=True)


def _require_seconds(event, at, duration, eprefix, action, required):
    if "seconds" not in event:
        if required:
            raise ValueError(eprefix + f"{action}事件缺少必填字段 seconds")
        return None
    seconds = event["seconds"]
    if not _is_number(seconds) or seconds <= 0:
        raise ValueError(eprefix + f"seconds 必须是大于 0 的有限数值，当前为 {_fmt(seconds)}")
    if at + seconds > duration + EPS:
        raise ValueError(eprefix + f"事件结束时间 {at + seconds:g} 超过镜头时长 {duration} 秒")
    return seconds


def _check_ref(nid, positions, eprefix, action):
    if not isinstance(nid, str):
        raise ValueError(eprefix + f"{action}事件的节点 id 必须是字符串，当前为 {_fmt(nid)}")
    if nid not in positions:
        raise ValueError(eprefix + f"{action}事件引用了不存在的节点 {nid}")


def _require_visible(nid, positions, visible, eprefix, action):
    _check_ref(nid, positions, eprefix, action)
    if not visible[nid]:
        raise ValueError(eprefix + f"节点 {nid} 尚未画出或已隐藏，不能{action}")


def _check_point(x, y, eprefix, nid):
    for axis, value, lo, hi in (("x", x, X_MIN, X_MAX), ("y", y, Y_MIN, Y_MAX)):
        if not _is_number(value):
            raise ValueError(eprefix + f"节点 {nid} 的新坐标 {axis} 必须是有限数值，当前为 {_fmt(value)}")
        if not (lo <= value <= hi):
            raise ValueError(
                eprefix + f"节点 {nid} 的新坐标 {axis} 必须在 {lo} 到 {hi} 之间，当前为 {value}"
            )


def _validate_cues(cues, duration, prefix):
    prev_end = None
    for index, cue in enumerate(cues, 1):
        cprefix = prefix + f"第 {index} 条字幕："
        if not isinstance(cue, list) or len(cue) != 3:
            raise ValueError(cprefix + "必须是 [start, end, text] 三元组")
        start, end, text = cue
        if not _is_number(start) or not _is_number(end):
            raise ValueError(cprefix + "start 和 end 必须是有限数值")
        if start < -EPS or end > duration + EPS:
            raise ValueError(cprefix + f"时间段 {start} 到 {end} 超出镜头 0 到 {duration} 秒的范围")
        if not start < end:
            raise ValueError(cprefix + f"start 必须早于 end，当前为 {start} 到 {end}")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(cprefix + "字幕文本必须是非空字符串")
        if prev_end is not None and start < prev_end - EPS:
            raise ValueError(
                cprefix + f"与上一条字幕重叠或未按顺序排列（上一条结束于 {prev_end}，本条开始于 {start}）"
            )
        prev_end = end
