"""Run with: py -m unittest discover tests   (no hardware or OpenRGB needed)"""
import json
import os
import queue
import string
import sys
import tempfile
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import asus_keyboard  # noqa: E402
import engine  # noqa: E402
import i18n  # noqa: E402
from effects import CATEGORIES, DEFAULT_FX, EFFECTS, RANDOM_EXCLUDE, compute_colors, is_animated, random_fx  # noqa: E402


class FakeDevice:
    def __init__(self, name, leds):
        self.name, self.leds, self.frames = name, [None] * leds, []

    def set_colors(self, colors, fast):
        self.frames.append(colors)


class Effects(unittest.TestCase):
    def test_every_effect_gives_valid_colors(self):
        for effect in EFFECTS:
            for n in (0, 1, 2, 60):
                for speed in (0, 50, 100):
                    for mode in ("fixed", "cycle", "random"):
                        for t in (0, 0.37, 12.9, 98765.4):
                            fx = {**DEFAULT_FX, "effect": effect, "speed": speed, "reverse": n == 2,
                                  "color1_mode": mode, "color2_mode": mode}
                            colors = compute_colors(fx, n, t, seed=3)
                            self.assertEqual(len(colors), n)
                            self.assertTrue(all(isinstance(v, int) and 0 <= v <= 255 for c in colors for v in c), effect)

    def test_zero_brightness_is_dark(self):
        for effect in EFFECTS:
            self.assertEqual(set(compute_colors({**DEFAULT_FX, "effect": effect, "brightness": 0}, 8, 5.0)), {(0, 0, 0)})

    def test_still_effects(self):
        self.assertFalse(is_animated(DEFAULT_FX))
        self.assertTrue(is_animated({**DEFAULT_FX, "color1_mode": "cycle"}))
        self.assertFalse(is_animated({**DEFAULT_FX, "color2_mode": "cycle"}))  # static does not use color 2

    def test_every_effect_has_one_tab(self):
        self.assertEqual(sorted(k for keys in CATEGORIES.values() for k in keys), sorted(EFFECTS))

    def test_random(self):
        for _ in range(300):
            self.assertNotIn(random_fx("fire")["effect"], RANDOM_EXCLUDE | {"fire"})


class Keyboard(unittest.TestCase):
    def test_packets(self):
        packet = asus_keyboard.color_packet(1, 2, 3)
        self.assertEqual((len(packet), packet[6], packet[10:13]), (65, 100, b"\1\2\3"))
        self.assertEqual(asus_keyboard.color_packet(0, 0, 0)[6], 0)  # black must not mean "random color"


class Translations(unittest.TestCase):
    def test_both_languages_complete(self):
        def fields(text):
            return {f for _, f, _, _ in string.Formatter().parse(text) if f}
        for key, (zh, en) in i18n.STRINGS.items():
            self.assertTrue(zh and en, key)
            self.assertEqual(fields(zh), fields(en), key)
            self.assertTrue(all(ord(c) < 0x3000 or ord(c) > 0xFFFF for c in en), key)
        self.assertEqual(set(i18n.EFFECT_TEXT), set(EFFECTS))


class Settings(unittest.TestCase):
    def load(self, content):
        with tempfile.TemporaryDirectory() as folder:
            original, engine.CONFIG_PATH = engine.CONFIG_PATH, os.path.join(folder, "config.json")
            try:
                with open(engine.CONFIG_PATH, "wb") as f:
                    f.write(content if isinstance(content, bytes) else json.dumps(content).encode())
                return engine.load_config(), os.listdir(folder)
            finally:
                engine.CONFIG_PATH = original

    def test_damaged_settings_fall_back_to_defaults(self):
        for bad in (None, 5, "x", [1], {}, {"interval": []}, {"a": None}, {"global": 1}):
            for key in ("global", "overrides", "disabled", "power", "zone_sizes", "profiles", "shuffle", "theme",
                        "language", "close_to_tray", "ignore_nzxt"):
                cfg, _ = self.load({key: bad})
                compute_colors(cfg["global"], 3, 1.0)
                self.assertIn(cfg["shuffle"]["interval"], engine.SHUFFLE_INTERVALS)
        for key in DEFAULT_FX:
            for bad in (None, [], {}, "x", -1, 1e9):
                self.assertEqual(self.load({"global": {key: bad}})[0]["global"], DEFAULT_FX)

    def test_nzxt_detectors(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "OpenRGB.json")

            def detectors():
                with open(path, encoding="utf-8") as f:
                    return json.load(f)["Detectors"]["detectors"]
            engine.set_nzxt_detection(folder, False)  # first start: no file yet
            self.assertEqual(detectors(), dict.fromkeys(engine.NZXT_DETECTORS, False))
            engine.write_json(path, {"Detectors": {"detectors": {"Razer": True, "NZXT New": True}}}, 4)
            engine.set_nzxt_detection(folder, False)
            self.assertEqual((detectors()["Razer"], detectors()["NZXT New"], detectors()["NZXT Lift"]), (True, False, False))
            engine.set_nzxt_detection(folder, True)
            self.assertTrue(all(detectors().values()))

    def test_elevated_server_uses_the_protected_folder(self):
        started = []
        saved = engine.FROZEN, engine.subprocess.Popen, engine.OPENRGB_PROTECTED_DIR, engine.OPENRGB_USER_DIR, engine.find_openrgb_exe
        with tempfile.TemporaryDirectory() as folder:
            try:
                engine.FROZEN, engine.subprocess.Popen = True, lambda args, **kw: started.append(args)
                engine.OPENRGB_PROTECTED_DIR, engine.OPENRGB_USER_DIR = os.path.join(folder, "p"), os.path.join(folder, "u")
                engine.find_openrgb_exe = lambda: os.path.join(folder, "OpenRGB.exe")
                engine.start_openrgb(False, elevated=True)
                engine.start_openrgb(False, elevated=False)
                self.assertEqual(started[0][-2:], ["--config", engine.OPENRGB_PROTECTED_DIR])
                self.assertNotIn("--config", started[1])
            finally:
                (engine.FROZEN, engine.subprocess.Popen, engine.OPENRGB_PROTECTED_DIR, engine.OPENRGB_USER_DIR,
                 engine.find_openrgb_exe) = saved

    def test_unreadable_file_is_kept(self):
        self.assertEqual(self.load(b"{broken")[1], ["config.json.bad"])

    def test_good_settings_survive(self):
        fx = {**DEFAULT_FX, "effect": "fire", "speed": 7}
        good = {"global": fx, "overrides": {"GPU": fx}, "disabled": ["RAM"], "power": False, "zone_sizes": {"A|B": 60},
                "profiles": {"p": {"global": fx, "overrides": {}}}, "shuffle": {"enabled": True, "interval": 300},
                "language": "en", "theme": "light", "close_to_tray": False, "ignore_nzxt": False}
        self.assertEqual(self.load(good)[0], good)


class EngineTest(unittest.TestCase):
    def setUp(self):  # never open a real keyboard
        original, engine.find_keyboards = engine.find_keyboards, lambda known: []
        self.addCleanup(setattr, engine, "find_keyboards", original)

    def make(self, **state):
        e = engine.Engine({"global": dict(DEFAULT_FX), "overrides": {}, "disabled": [], "power": True,
                           "zone_sizes": {}, "ignore_nzxt": True, **state}, queue.Queue())
        self.a, self.b = FakeDevice("A", 4), FakeDevice("B", 4)
        e.controlled = [("A", self.a), ("B", self.b)]
        return e

    def test_unchanged_frames_are_not_sent_again(self):
        e = self.make()
        self.assertFalse(e.render())
        e.render()
        self.assertEqual(len(self.a.frames), 1)
        e.sent["A"] = (e.sent["A"][0], e.sent["A"][1] - engine.RESEND_SEC)
        e.render()
        self.assertEqual((len(self.a.frames), len(self.b.frames)), (2, 1))

    def test_disabled_device_is_left_alone(self):
        e = self.make(disabled=["B"])
        e.render()
        self.assertEqual((len(self.a.frames), len(self.b.frames)), (1, 0))

    def test_override_and_power(self):
        e = self.make(overrides={"B": {**DEFAULT_FX, "color1": "#ff0000"}})
        e.render()
        self.assertEqual((self.b.frames[0][0].red, self.b.frames[0][0].blue), (255, 0))
        e.set_state({**e.state, "power": False})
        e.render()
        self.assertEqual(self.b.frames[-1][0].red, 0)

    def test_devices_found_late_are_picked_up(self):
        e = self.make()
        kind = types.SimpleNamespace(name="GPU")
        for d in (self.a, self.b):
            d.type, d.zones, d.data, d.set_custom_mode = kind, [], types.SimpleNamespace(zones=[]), lambda: None
        e.client = types.SimpleNamespace(devices=[self.a], comms=types.SimpleNamespace(requestDeviceNum=lambda: None))
        e._check_devices()
        self.assertEqual([k for k, _ in e.controlled], ["A"])
        e.client.devices = [self.a, self.b]
        e._check_devices()
        self.assertEqual([k for k, _ in e.controlled], ["A", "B"])
        announced = e.events.qsize()
        e._check_devices()
        self.assertEqual(e.events.qsize(), announced)  # no change, no update

    def test_unplugged_keyboard_does_not_stop_the_rest(self):
        e = self.make()
        kb = asus_keyboard.AsusKeyboard("KB", "path", None)  # no handle: every write fails
        for d in (self.a, self.b):
            d.type, d.zones, d.data, d.set_custom_mode = kb.type, [], kb.data, lambda: None
        e.client = types.SimpleNamespace(devices=[self.a, self.b])
        e.keyboards = [kb]
        e._prepare_devices()
        self.assertEqual([k for k, _ in e.controlled], ["A", "B", "KB"])
        e.render()
        self.assertEqual([k for k, _ in e.controlled], ["A", "B"])
        self.assertEqual(len(self.a.frames), 1)

    def test_refusing_keyboard_is_not_reopened_for_every_frame(self):
        e, opened = self.make(), []

        def find(known):
            if "path" in known:
                return []
            opened.append(1)
            return [asus_keyboard.AsusKeyboard("KB", "path", None)]
        engine.find_keyboards = find
        e.client = types.SimpleNamespace(devices=[])
        e._prepare_devices()
        for _ in range(20):
            e.render()
        self.assertEqual((len(opened), e.controlled), (1, []))

    def test_nzxt(self):
        self.assertTrue(self.make()._is_ignored("NZXT RGB Controller"))
        self.assertFalse(self.make(ignore_nzxt=False)._is_ignored("NZXT RGB Controller"))

    def test_same_names_get_numbers(self):
        devices = [types.SimpleNamespace(name=n) for n in ("RAM", "GPU", "RAM")]
        self.assertEqual(engine.device_keys(devices), ["RAM #1", "GPU", "RAM #2"])

    def test_unknown_effect_falls_back(self):
        self.assertEqual(engine.clean_fx({"effect": "gone", "speed": 7})["effect"], "static")


if __name__ == "__main__":
    unittest.main()
