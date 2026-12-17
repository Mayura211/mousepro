import unittest
from brightness import Controller


class Monitors:
    def __init__(self, **levels):
        self.levels = dict(levels)
        self.failures = {}
        self.writes = []
        self.coarse = None

    def __call__(self, key, value=None):
        if self.failures.get(key, 0):
            self.failures[key] -= 1
            raise RuntimeError('busy')
        if key not in self.levels:
            raise RuntimeError('gone')
        if value is None:
            return self.levels[key]
        self.writes.append((key, value))
        self.levels[key] = value if not self.coarse else round(value / self.coarse) * self.coarse
        return value


def make(monitors):
    events = []
    controller = Controller(monitors, lambda *e: events.append(e), delay=0)
    return controller, events


def drain(controller):
    while controller.step():
        pass


class BrightnessTests(unittest.TestCase):
    def test_monitors_are_independent(self):
        m = Monitors(a=50, b=70)
        c, events = make(m)
        c.set('a', 20, 1)
        drain(c)
        self.assertEqual(m.levels, {'a': 20, 'b': 70})
        self.assertEqual(events, [('level', 'a', 1, 20)])

    def test_only_newest_value_is_written(self):
        m = Monitors(a=50)
        c, _ = make(m)
        for value in range(50, 101, 5):
            c.set('a', value, 1)
        drain(c)
        self.assertEqual(m.writes, [('a', 100)])

    def test_minimum_middle_maximum(self):
        m = Monitors(a=50)
        c, events = make(m)
        for value in (5, 47, 100, 5):
            c.set('a', value, 1)
            drain(c)
            self.assertEqual(events[-1], ('level', 'a', 1, value))

    def test_transient_failure_is_retried(self):
        m = Monitors(a=50)
        m.failures['a'] = 2
        c, events = make(m)
        c.set('a', 30, 1)
        drain(c)
        self.assertEqual(events, [('level', 'a', 1, 30)])

    def test_persistent_failure_reports_last_reading(self):
        m = Monitors(a=50)
        m.failures['a'] = 3
        c, events = make(m)
        c.set('a', 30, 1)
        drain(c)
        self.assertEqual(events, [('error', 'a', 1, 50)])

    def test_disconnected(self):
        c, events = make(Monitors())
        c.set('gone', 30, 1)
        c.probe('gone', 1)
        drain(c)
        self.assertEqual(events, [('error', 'gone', 1, None), ('probe', 'gone', 1, None)])

    def test_reports_what_the_monitor_really_did(self):
        m = Monitors(a=50)
        m.coarse = 25
        c, events = make(m)
        c.set('a', 60, 1)
        drain(c)
        self.assertEqual(events, [('level', 'a', 1, 50)])

    def test_reset_drops_queued_work(self):
        m = Monitors(a=50)
        c, events = make(m)
        c.set('a', 10, 1)
        c.probe('a', 1)
        c.reset()
        drain(c)
        self.assertEqual((events, m.writes), ([], []))

    def test_worker_thread(self):
        import queue
        results = queue.Queue()
        c = Controller(Monitors(a=40), lambda *e: results.put(e), delay=0)
        c.start()
        c.probe('a', 7)
        self.assertEqual(results.get(timeout=2), ('probe', 'a', 7, 40))
        c.stop()
        c.thread.join(2)
        self.assertFalse(c.thread.is_alive())


if __name__ == '__main__':
    unittest.main()
