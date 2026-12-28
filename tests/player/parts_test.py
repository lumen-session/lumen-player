"""Everything of lumen-player that needs no window: tags, queue, sound and mpv itself."""
import json, locale, math, os, queue, shutil, subprocess, sys, tempfile, time, unittest

os.environ["LANGUAGE"] = "en"         # what the modules say, before they are read

import numpy as np

import lumen_player_mpv as mpv
import lumen_player_queue as q
import lumen_player_sound as sound
import lumen_player_tags as tags

WORK = tempfile.mkdtemp()
tags.CACHE = WORK + "/cache"


def tearDownModule():
    shutil.rmtree(WORK)


def make(name, *args, seconds=3, tone=440):
    path = os.path.join(WORK, name)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=%d:d=%g:r=44100" % (tone, seconds), *args,
                    b"file:" + os.fsencode(path)], check=True, stdin=subprocess.DEVNULL)
    return path


def picture(name, colour="red"):
    path = os.path.join(WORK, name)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=%s:s=900x900" % colour, "-frames:v", "1", path],
                   check=True)
    return path


class Tags(unittest.TestCase):
    def test_all_of_an_mp3(self):
        art = picture("art.png")
        f = make("a.mp3", "-i", art, "-map", "0:a", "-map", "1:v", "-disposition:v", "attached_pic", "-metadata", "title=Uno <b>",
                 "-metadata", "artist=Alguien", "-metadata", "album=Disco", "-metadata", "date=1999-05-01", "-metadata",
                 "track=2/9", "-metadata", "MI_ETIQUETA=propia", "-metadata", "lyrics=la la\nli li")
        i = tags.probe(f)
        self.assertEqual((i.title, i.artist, i.album, i.year, i.video, i.audio), ("Uno <b>", "Alguien", "Disco", "1999", False, True))
        self.assertEqual(i.line, "Alguien · Disco · 1999")
        self.assertAlmostEqual(i.duration, 3, delta=.1)
        self.assertIn(("MI ETIQUETA", "propia"), i.tags)
        self.assertIn(("Track", "2/9"), i.tags)
        self.assertTrue(i.sound.startswith("MP3 · 44.1 kHz"), i.sound)
        self.assertEqual(tags.lyrics(i), [(None, "la la"), (None, "li li")])
        c = tags.cover(i)
        with open(c, "rb") as p:
            self.assertEqual(p.read(4), b"\x89PNG")
        self.assertEqual(tags.cover(i), c)

    def test_ogg_keeps_them_in_the_stream(self):
        try:
            f = make("b.flac", "-metadata", "title=Dos", "-metadata", "artist=Ella")
        except subprocess.CalledProcessError:
            self.skipTest("no encoder")
        i = tags.probe(f)
        self.assertEqual((i.title, i.artist), ("Dos", "Ella"))
        self.assertIn("16 bit", i.sound)
        picture("folder.jpg")
        self.assertIsNotNone(tags.cover(i), "the picture beside it")

    def test_what_is_no_media(self):
        path = os.path.join(WORK, "no.mp3")
        with open(path, "wb") as f:
            f.write(b"nada" * 100)
        i = tags.probe(path)
        self.assertFalse(i.audio or i.video)
        self.assertEqual(i.title, "no")
        self.assertEqual(tags.probe(WORK + "/none.mp3").title, "none")

    def test_strange_names(self):
        for name in (b"-v.mp3", b"mal\xff.mp3", b"a:b #1%20.mp3"):
            f = make(os.fsdecode(name))
            i = tags.probe(f)
            self.assertTrue(i.audio, name)
            i.title.encode(), i.file[-1][1].encode()        # can be shown

    def test_hostile_tags(self):
        i = tags.Info("/x.mp3", {"format": {"duration": "nan", "tags": {"title": "a\x00\x07b" + "c" * 9 ** 6, "comment": "z" * 9 ** 6}},
                                 "streams": [{"codec_type": "audio"}, 3]})
        self.assertLessEqual(len(i.title), 300)
        self.assertLessEqual(max(len(v) for _n, v in i.tags), tags.LONG)
        self.assertEqual(i.duration, 0)
        tags.Info("/x", {"format": [], "streams": None})

    def test_lyrics(self):
        self.assertEqual(tags.synced("[ar:X]\n[00:10.50][01:00]b\n[00:02.00]<00:02.1>a"), [(2.0, "a"), (10.5, "b"), (60.0, "b")])
        self.assertEqual(tags.synced("\n\n"), [])
        self.assertEqual(tags.synced("[Coro]\nuno"), [(None, "[Coro]"), (None, "uno")])

    def test_colours(self):
        a, b = tags.colours([(200, 30, 30)] * 60 + [(30, 60, 220)] * 40)
        self.assertGreater(a[0], a[2])
        self.assertGreater(b[2], b[0])
        self.assertIsNone(tags.colours([(90, 90, 90)] * 50))
        self.assertIsNone(tags.colours([]))
        self.assertEqual(len(tags.colours([(20, 200, 60)] * 50)), 2)


class Queues(unittest.TestCase):
    def test_folder(self):
        d = tempfile.mkdtemp(dir=WORK)
        for n in ("t10.mp3", "t2.mp3", "x.txt", ".h.mp3", "v.MKV"):
            open(os.path.join(d, n), "w").close()
        os.symlink(d, d + "/loop")
        self.assertEqual([os.path.basename(f) for f in q.expand([d])], ["t2.mp3", "t10.mp3", "v.MKV"])
        self.assertEqual(q.expand([d + "/x.txt", d + "/none"]), [d + "/x.txt"])

    def test_playlist(self):
        d = tempfile.mkdtemp(dir=WORK)
        names = [d + "/" + os.fsdecode(n) for n in (b"a.mp3", b"#b.mp3", b"c:x.mp3", b"mal\xff.mp3", "ñ%41.mp3".encode())]
        for n in names:
            open(n, "w").close()
        q.write_list(d + "/l.m3u8", names)
        self.assertEqual(q.read_list(d + "/l.m3u8"), names)
        with open(d + "/evil.m3u", "w") as f:
            f.write("http://x/a.mp3\nevil.m3u\nl.m3u8\n/dev/zero\nfile://otra/a.mp3\na.mp3\n")
        self.assertEqual(q.read_list(d + "/evil.m3u"), [names[0]])
        with open(d + "/p.pls", "w") as f:
            f.write("[playlist]\nFile1=a.mp3\nTitle1=x\n")
        self.assertEqual(q.expand([d + "/p.pls"]), [names[0]])

    def test_order(self):
        z = q.Queue("abcd", 0)
        self.assertEqual((z.step(1), z.step(-1)), (1, None))
        z.at = 3
        self.assertIsNone(z.step(1))
        z.repeat = "all"
        self.assertEqual(z.step(1), 0)
        z.move(3, 0)
        self.assertEqual((z.files, z.at), (list("dabc"), 0))
        self.assertFalse(z.remove(2))
        self.assertTrue(z.remove(0))
        self.assertEqual((z.current, z.files), ("a", ["a", "c"]))
        self.assertTrue(z.remove(0) and z.remove(0))
        self.assertEqual((z.current, z.step(1)), (None, None))

    def test_shuffle_plays_each_once(self):
        z = q.Queue(range(50), 7, shuffle=True)
        z.add(list(range(50, 60)))
        z.move(3, 40)
        z.remove(5)
        seen = [z.at]
        while (n := z.step(1)) is not None:
            z.at = n
            seen.append(n)
        self.assertEqual(sorted(seen), list(range(59)))
        self.assertEqual(sorted(z.order), list(range(59)))

    def test_kept(self):
        path = WORK + "/state/player.json"
        k = q.Kept(path)
        k["files"], k["volume"] = [os.fsdecode(b"/mal\xff.mp3")], 42
        k.save()
        self.assertEqual((q.Kept(path)["files"], q.Kept(path)["volume"]), (k["files"], 42))
        for bad in ("[]", "{", '{"volume": "x", "equalizer": [1], "size": [0, "a"], "files": [3], "position": 2}'):
            with open(path, "w") as f:
                f.write(bad)
            k = q.Kept(path)
            self.assertEqual((k["volume"], k["equalizer"], k["size"], k["files"]), (100, [0] * 10, [900, 560], []))


class Sounds(unittest.TestCase):
    def test_a_tone_is_one_place(self):
        t = np.arange(sound.SIZE) / sound.RATE
        for hz in (100, 1000, 8000):
            l = sound.levels((np.sin(2 * math.pi * hz * t) * .5).astype("f4"))
            want = np.searchsorted(np.geomspace(38, 15000, sound.BANDS + 1), hz) - 1
            self.assertLessEqual(abs(int(l.argmax()) - want), 2, hz)
        self.assertEqual(sound.levels(np.zeros(sound.SIZE, "f4")).max(), 0)

    def test_follows_the_file(self):
        f = make("tono.mp3", seconds=30, tone=1000)
        s = sound.Sound()
        s.open(f)

        def loud(at):
            for _i in range(60):
                if np.abs(s.around(at)).max() > .05:
                    return True
                time.sleep(.05)
        self.assertTrue(loud(1))
        self.assertLess(len(s.data), 12 * sound.RATE, "no more than is needed is kept")
        self.assertTrue(loud(25), "far ahead")
        self.assertTrue(loud(2), "and back")
        self.assertTrue(s.step(2, .016))
        for _i in range(300):
            seen = s.step(None, .03)
        self.assertFalse(seen, "it goes down to nothing")
        process = s.process
        s.close()
        time.sleep(.3)
        self.assertTrue(process is None or process.poll() is not None, "ffmpeg ends")


class Player(unittest.TestCase):
    def test_plays_to_the_next_without_a_gap(self):
        locale.setlocale(locale.LC_NUMERIC, "C")
        a, b = make(os.fsdecode(b"-uno\xff.mp3"), seconds=1), make("dos.mp3", seconds=1)
        jobs, seen = queue.Queue(), []
        m = mpv.Mpv({"vo": "null", "ao": "null", "idle": "yes", "config": "no", "audio-display": "no"},
                    ["playlist-pos", "idle-active", "track-list"], jobs.put, lambda n, v: seen.append((n, v)),
                    lambda: seen.append("loaded"), lambda r, e: seen.append(("ended", r, e)))
        self.addCleanup(m.close)

        def until(f):
            end = time.time() + 8
            while time.time() < end and not f():
                try:
                    jobs.get(timeout=.1)()
                except queue.Empty:
                    pass
            self.assertTrue(f(), seen)
        m.command("loadfile", a, "replace")
        m.command("loadfile", b, "append")
        until(lambda: seen.count("loaded") == 2 and ("ended", 0, "") in seen)
        self.assertIn(("playlist-pos", 1), seen)
        self.assertEqual(next(v for n, v in (s for s in seen if len(s) == 2) if n == "track-list" and v)[0]["type"], "audio")
        self.assertEqual(m.get("path"), b)
        m.command("loadfile", WORK + "/nada.mp3", "replace")
        until(lambda: any(s[0] == "ended" and s[1] == mpv.ENDED_ERROR and s[2] for s in seen if s != "loaded"))
        self.assertIsNone(m.get("nothing-such"))


if __name__ == "__main__":
    unittest.main()
