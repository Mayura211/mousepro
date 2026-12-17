"""Serialised hardware brightness I/O.

One worker thread owns every DDC/CI and WMI call, so two monitors (or two
requests for one monitor) can never talk to the hardware at the same time.
Only the newest requested value per monitor is written.
"""
import threading
import time

TOLERANCE = 2


class Controller:
    def __init__(self, hardware, emit, attempts=3, delay=0.12, setup=None):
        """hardware(key) reads a percentage, hardware(key, value) writes one.

        emit(action, key, generation, value) is called from the worker thread:
          'probe' -> value is the reading, or None if the monitor cannot be read
          'level' -> value confirmed by the monitor after a write
          'error' -> a write failed; value is the last reading, or None
        """
        self.hardware = hardware
        self.emit = emit
        self.attempts = attempts
        self.delay = delay
        self.setup = setup
        self.lock = threading.Condition()
        self.writes = {}
        self.probes = {}
        self.thread = None
        self.stopped = False

    def start(self):
        if self.thread is None:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def probe(self, key, generation):
        with self.lock:
            self.probes[key] = generation
            self.lock.notify()

    def set(self, key, value, generation):
        with self.lock:
            self.writes[key] = (value, generation)
            self.lock.notify()

    def has_write(self, key):
        with self.lock:
            return key in self.writes

    def reset(self):
        """Forget queued work, for example after the monitor layout changed."""
        with self.lock:
            self.writes.clear()
            self.probes.clear()

    def stop(self):
        with self.lock:
            self.stopped = True
            self.lock.notify()

    def _retry(self, *args):
        for attempt in range(self.attempts):
            try:
                return self.hardware(*args)
            except Exception:
                if attempt + 1 == self.attempts:
                    raise
                time.sleep(self.delay)

    def _read(self, key):
        try:
            return self._retry(key)
        except Exception:
            return None

    def step(self):
        """Run one queued job. Returns False when there was nothing to do."""
        with self.lock:
            if self.writes:
                key = next(iter(self.writes))
                value, generation = self.writes.pop(key)
                action = 'write'
            elif self.probes:
                key = next(iter(self.probes))
                generation = self.probes.pop(key)
                action = 'probe'
            else:
                return False
        if action == 'probe':
            self.emit('probe', key, generation, self._read(key))
            return True
        try:
            self._retry(key, value)
        except Exception:
            if not self.has_write(key):
                self.emit('error', key, generation, self._read(key))
            return True
        # A newer value is waiting: do not report this one back.
        time.sleep(self.delay)
        if self.has_write(key):
            return True
        actual = self._read(key)
        if actual is not None and abs(actual - value) > TOLERANCE:
            # Some monitors answer with the old value for a moment.
            time.sleep(self.delay * 2)
            actual = self._read(key)
        if actual is not None and not self.has_write(key):
            # Ignore 1-2% quantisation so sliders do not twitch.
            self.emit('level', key, generation, value if abs(actual - value) <= TOLERANCE else actual)
        return True

    def _run(self):
        if self.setup:
            try:
                self.setup()
            except Exception:
                pass
        while True:
            with self.lock:
                while not (self.writes or self.probes or self.stopped):
                    self.lock.wait()
                if self.stopped:
                    return
            self.step()
