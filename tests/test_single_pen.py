import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from render import state


def load_template(name):
    return json.loads((ROOT / 'templates' / (name + '.json')).read_text(encoding='utf8'))


def make_scene(nodes, events):
    return {
        'id': 'single-pen-test',
        'title': 'single pen test',
        'duration': 10,
        'nodes': [
            {'id': node_id, 'kind': 'box', 'label': node_id, 'x': x, 'y': y}
            for node_id, x, y in nodes
        ],
        'events': events,
        'cues': [],
    }


def drawing_ids(objects):
    return [
        node_id
        for node_id, obj in objects.items()
        if obj.get('visible') and 0 < obj.get('reveal', 1) < 1
    ]


def appearance_time(scene, node_id, start, end):
    def appeared(t):
        obj = state(scene, t)[0][node_id]
        return bool(obj.get('visible')) and obj.get('reveal', 1) > 1e-7

    if appeared(start):
        return start
    if not appeared(end):
        raise AssertionError(f'{node_id} did not appear between {start} and {end}')

    lo, hi = start, end
    for _ in range(70):
        mid = (lo + hi) / 2
        if appeared(mid):
            hi = mid
        else:
            lo = mid
    return hi


class SinglePenTests(unittest.TestCase):
    def assert_at_most_one_drawing(self, scene, start, end, rate=480):
        samples = max(1, int((end - start) * rate))
        for index in range(samples + 1):
            t = start + (end - start) * index / samples
            active = drawing_ids(state(scene, t)[0])
            self.assertLessEqual(
                len(active), 1,
                f'multiple pens at {t:.6f}s: {active}',
            )

    def assert_order(self, scene, expected, start, end):
        times = {
            node_id: appearance_time(scene, node_id, start, end)
            for node_id in expected
        }
        actual = sorted(expected, key=times.get)
        self.assertEqual(actual, expected, f'appearance times: {times}')
        for before, after in zip(expected, expected[1:]):
            self.assertLess(
                times[before], times[after],
                f'{before} must appear before {after}: {times}',
            )

    def assert_visible_fully(self, scene, node_ids, t):
        objects, _ = state(scene, t)
        for node_id in node_ids:
            obj = objects[node_id]
            self.assertTrue(obj.get('visible'), f'{node_id} is hidden at {t}')
            self.assertGreaterEqual(
                obj.get('reveal', 1), 1 - 1e-6,
                f'{node_id} is incomplete at {t}',
            )

    def test_single_event_sorts_scrambled_targets_top_to_bottom_left_to_right(self):
        scene = make_scene(
            [
                ('top_right', 1200, 250),
                ('bottom_left', 450, 638),
                ('top_left', 300, 265),
                ('bottom_right', 1500, 650),
            ],
            [{
                'at': 0,
                'action': '画出',
                'targets': ['top_right', 'bottom_left', 'top_left', 'bottom_right'],
                'seconds': 2,
            }],
        )
        expected = ['top_left', 'top_right', 'bottom_left', 'bottom_right']

        self.assert_at_most_one_drawing(scene, 0, 2.01)
        self.assert_order(scene, expected, 0, 2.01)
        self.assert_visible_fully(scene, expected, 2.01)

    def test_overlapping_draw_events_share_one_ordered_queue(self):
        scene = make_scene(
            [
                ('a_top_right', 1400, 300),
                ('b_mid_right', 1500, 600),
                ('a_top_left', 400, 312),
                ('b_mid_center', 900, 600),
                ('b_mid_left', 300, 610),
            ],
            [
                {
                    'at': 0,
                    'action': '画出',
                    'targets': ['a_top_right', 'a_top_left'],
                    'seconds': 2,
                },
                {
                    'at': 0.4,
                    'action': '画出',
                    'targets': ['b_mid_right'],
                    'seconds': 2,
                },
                {
                    'at': 0.4,
                    'action': '画出',
                    'targets': ['b_mid_center', 'b_mid_left'],
                    'seconds': 1.5,
                },
            ],
        )
        expected = [
            'a_top_left', 'a_top_right',
            'b_mid_left', 'b_mid_center', 'b_mid_right',
        ]

        self.assert_at_most_one_drawing(scene, 0, 2.41)
        self.assert_order(scene, expected, 0, 2.41)
        self.assert_visible_fully(scene, expected, 2.41)

    def test_later_batch_does_not_start_before_its_scheduled_time(self):
        scene = make_scene(
            [
                ('wave1_right', 1000, 300),
                ('wave1_left', 400, 300),
                ('wave2_right', 1100, 600),
                ('wave2_top', 500, 600),
            ],
            [
                {
                    'at': 0,
                    'action': '画出',
                    'targets': ['wave1_right', 'wave1_left'],
                    'seconds': 1,
                },
                {
                    'at': 3,
                    'action': '画出',
                    'targets': ['wave2_right', 'wave2_top'],
                    'seconds': 1,
                },
            ],
        )

        for t in (0.6, 2.99):
            self.assertFalse(state(scene, t)[0]['wave2_top'].get('visible'))
            self.assertFalse(state(scene, t)[0]['wave2_right'].get('visible'))

        self.assert_at_most_one_drawing(scene, 0, 4.01)
        self.assert_order(scene, ['wave1_left', 'wave1_right'], 0, 1.01)
        self.assert_visible_fully(scene, ['wave1_left', 'wave1_right'], 1.01)
        self.assert_order(scene, ['wave2_top', 'wave2_right'], 0, 4.01)
        self.assert_visible_fully(scene, ['wave2_top', 'wave2_right'], 4.01)

        second_start = appearance_time(scene, 'wave2_top', 0, 4.01)
        self.assertGreaterEqual(second_start, 3 - 1e-4)
        self.assertAlmostEqual(second_start, 3, delta=0.03)

    def test_hidden_object_is_redrawn_one_stroke_at_a_time(self):
        scene = make_scene(
            [
                ('again', 500, 300),
                ('again_right', 1100, 300),
            ],
            [
                {
                    'at': 0,
                    'action': '画出',
                    'targets': ['again'],
                    'seconds': 1,
                },
                {'at': 2, 'action': '隐藏', 'target': 'again'},
                {
                    'at': 3,
                    'action': '画出',
                    'targets': ['again_right', 'again'],
                    'seconds': 1,
                },
            ],
        )

        self.assert_visible_fully(scene, ['again'], 1.01)
        for t in (2.01, 2.99):
            self.assertFalse(state(scene, t)[0]['again'].get('visible'))

        seen_drawing = set()
        for index in range(481):
            t = 3 + index / 480
            active = drawing_ids(state(scene, t)[0])
            self.assertLessEqual(len(active), 1, f'multiple pens at {t:.6f}s: {active}')
            seen_drawing.update(active)

        self.assertEqual(seen_drawing, {'again', 'again_right'})
        self.assert_order(scene, ['again', 'again_right'], 3, 4.01)
        self.assert_visible_fully(scene, ['again', 'again_right'], 4.01)

    def test_all_templates_keep_at_most_one_pen_at_every_24fps_frame(self):
        for name in ['N01', 'C01', 'D01', 'M01', 'H01']:
            doc = load_template(name)
            for scene in doc['scenes']:
                with self.subTest(template=name, scene=scene['id']):
                    ever_drawing = False
                    frames = int(round(scene['duration'] * 24))
                    for tick in range(frames + 1):
                        t = tick / 24
                        active = drawing_ids(state(scene, t)[0])
                        self.assertLessEqual(
                            len(active), 1,
                            f'{name} has multiple pens at frame {tick} ({t:.6f}s): {active}',
                        )
                        ever_drawing = ever_drawing or bool(active)
                    self.assertTrue(ever_drawing, f'{name} never entered a drawing state')


if __name__ == '__main__':
    unittest.main()
