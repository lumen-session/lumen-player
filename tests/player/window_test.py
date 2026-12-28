#!/usr/bin/python3
"""What lumen-player's window answers to a hand: window_test.py PROGRAM (needs a display, a bus and LUMEN_TEST)."""
import importlib.machinery, importlib.util, locale, os, sys, threading, unittest
from types import SimpleNamespace
from unittest import mock

import cairo

loader = importlib.machinery.SourceFileLoader("lumen_player", sys.argv.pop(1))
program = importlib.util.module_from_spec(importlib.util.spec_from_loader("lumen_player", loader))
loader.exec_module(program)
Gtk, GLib = program.Gtk, program.GLib
ON, DOWN = Gtk.StateFlags.PRELIGHT, Gtk.StateFlags.PRELIGHT | Gtk.StateFlags.ACTIVE


def until(true, ms=5000):
    """Lets the window live until something is so, and says whether it came to be."""
    loop, end = GLib.MainLoop(), GLib.get_monotonic_time() + ms * 1000
    GLib.timeout_add(10, lambda: not (true() or GLib.get_monotonic_time() > end) or loop.quit())
    loop.run()
    return bool(true())


class Reading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        locale.setlocale(locale.LC_NUMERIC, "C")
        cls.app = program.App()
        cls.app.register(None)

    def setUp(self):
        self.window = w = program.Player(self.app)
        self.go = threading.Event()
        self.addCleanup(lambda: w.closed or w.close() or until(lambda: w.closed))
        self.addCleanup(self.go.set)
        self.says = lambda: w.said.get_text() if w.saying.get_reveal_child() else ""

    def expand(self, answer):
        """The disk, that answers when self.go is set."""
        def slow(_paths):
            self.go.wait(20)
            if isinstance(answer, Exception):
                raise answer
            return answer
        p = mock.patch.object(program, "expand", slow)
        p.start()
        self.addCleanup(p.stop)

    def test_a_slow_folder_shows_that_it_is_read(self):
        self.expand([])
        self.window.open(["/slow"])
        self.assertTrue(until(self.says))
        self.assertEqual(self.says(), program._("Looking for music and videos…"))
        self.assertTrue(self.window.reads.get_visible() and self.window.reads.get_property("active"))
        self.go.set()
        self.assertTrue(until(lambda: self.says() == program._("There is nothing to play there")))
        self.assertFalse(self.window.reads.get_visible())

    def test_it_is_said_until_the_last_of_two_is_found(self):
        self.expand([])
        w = self.window
        w.open(["/slow"])
        w.open(["/slow too"])
        self.assertTrue(until(self.says))
        w._read()
        self.assertTrue(self.says() and w.reads.get_visible())
        w._read()
        self.assertFalse(self.says() or w.reads.get_visible())
        w.reading = 2               # those that are still to come

    def test_a_quick_one_shows_nothing(self):
        with mock.patch.object(self.window, "_reading") as shown:
            self.window.open(["/no/such/file"])
            self.assertTrue(until(self.says))
            until(lambda: False, 2 * program.SOON)
        shown.assert_not_called()
        self.assertEqual(self.says(), program._("There is nothing to play there"))

    def test_trouble_is_told(self):
        self.expand(OSError("The disk is gone"))
        self.window.open(["/slow"])
        self.go.set()
        self.assertTrue(until(lambda: self.says() == "The disk is gone"))

    def test_it_can_be_closed_meanwhile(self):
        self.expand(["/slow/song.mp3"])
        self.window.open(["/slow"])
        self.window.close()
        self.go.set()
        until(lambda: False, 3 * program.SOON)
        self.assertEqual((self.window.closed, self.window.read_id, self.window.queue.files), (True, 0, []))


class Buttons(unittest.TestCase):
    def look(self, button, state):
        """The colour near its left end then, over the window's."""
        button.set_state_flags(state, True)
        while Gtk.events_pending():
            Gtk.main_iteration()
        a = button.get_allocation()
        surface = cairo.ImageSurface(cairo.FORMAT_RGB24, a.width, a.height)
        cr = cairo.Context(surface)
        ground = program.Gdk.RGBA()
        ground.parse(program.theme()["bg"])
        program.Gdk.cairo_set_source_rgba(cr, ground)
        cr.paint()
        button.draw(cr)
        surface.flush()
        at = a.height // 2 * surface.get_stride() + 4 * 12
        return tuple(surface.get_data()[at:at + 3])

    def test_they_look_pressed_over_any_colour(self):
        css = Gtk.CssProvider()
        program.Player._style(SimpleNamespace(look=program.theme(), tint=None, kept={"cover_colours": False}, glass=False,
                                              css=css, _tick_on=lambda: None))
        Gtk.StyleContext.add_provider_for_screen(program.Gdk.Screen.get_default(), css, 900)
        for kind in ("plain", "play", "word"):
            window, button = Gtk.OffscreenWindow(), Gtk.Button(width_request=120)
            button.add(Gtk.Label(label="Open"))
            window.get_style_context().add_class("player")
            button.get_style_context().add_class(kind)
            window.add(button)
            window.show_all()
            with self.subTest(kind):
                over, down = self.look(button, ON), self.look(button, DOWN)
                self.assertGreater(max(abs(a - b) for a, b in zip(over, down)), 12, (over, down))
            window.destroy()


unittest.main()
