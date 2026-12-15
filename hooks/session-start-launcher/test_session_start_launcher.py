"""Tests for session_start_launcher.py using fake child scripts in a temp dir."""
import json, os, subprocess, sys, tempfile, time, unittest

LAUNCHER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "session_start_launcher.py")


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.trace = os.path.join(self.d, "trace.txt")

    def fake(self, name, out="", err="", rc=0, sleep=0):
        p = os.path.join(self.d, name + ".py")
        with open(p, "w") as f:
            f.write(f"""import sys,time,json
raw=sys.stdin.read()
open({self.trace!r},'a').write({name!r}+' '+json.loads(raw).get('source','?')+'\\n')
time.sleep({sleep})
sys.stdout.write({out!r}); sys.stderr.write({err!r}); sys.exit({rc})
""")
        return p

    def run_l(self, source, junction, colocate, raw=None):
        env = {**os.environ, "SESSION_START_LAUNCHER_JUNCTION": junction,
               "SESSION_START_LAUNCHER_COLOCATE": colocate}
        inp = raw if raw is not None else json.dumps({"source": source, "session_id": "s"})
        t = time.perf_counter()
        r = subprocess.run([sys.executable, LAUNCHER], input=inp.encode(), capture_output=True, env=env)
        self.ms = (time.perf_counter() - t) * 1000
        return r

    def order(self):
        return open(self.trace).read().split("\n")[:-1] if os.path.exists(self.trace) else []

    def test_startup_order_and_stdin(self):
        r = self.run_l("startup", self.fake("junction"), self.fake("colocate"))
        self.assertEqual(self.order(), ["junction startup", "colocate startup"])
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""))

    def test_resume_skips_junction(self):
        self.run_l("resume", self.fake("junction"), self.fake("colocate"))
        self.assertEqual(self.order(), ["colocate resume"])

    def test_sequential_not_parallel(self):
        self.run_l("startup", self.fake("junction", sleep=1), self.fake("colocate"))
        self.assertEqual(self.order(), ["junction startup", "colocate startup"])
        self.assertGreaterEqual(self.ms, 1000)

    def test_exit_code_and_stderr_and_both_run(self):
        r = self.run_l("startup", self.fake("junction", err="J\n", rc=2), self.fake("colocate", err="C\n"))
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stderr.replace(b"\r\n", b"\n"), b"J\nC\n")
        self.assertEqual(len(self.order()), 2)

    def test_single_stdout_passthrough(self):
        r = self.run_l("startup", self.fake("junction"), self.fake("colocate", out='{"systemMessage":"x"}'))
        self.assertEqual(r.stdout, b'{"systemMessage":"x"}')

    def test_json_merge(self):
        a = json.dumps({"systemMessage": "a", "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "A"}})
        b = json.dumps({"systemMessage": "b", "hookSpecificOutput": {"additionalContext": "B"}})
        r = self.run_l("startup", self.fake("junction", out=a), self.fake("colocate", out=b))
        o = json.loads(r.stdout)
        self.assertEqual(o["systemMessage"], "a\nb")
        self.assertEqual(o["hookSpecificOutput"]["additionalContext"], "A\nB")
        self.assertEqual(o["hookSpecificOutput"]["hookEventName"], "SessionStart")

    def test_text_concat(self):
        r = self.run_l("startup", self.fake("junction", out="one"), self.fake("colocate", out="two"))
        self.assertEqual(r.stdout, b"one\ntwo\n")

    def test_missing_child_is_exit2(self):
        r = self.run_l("resume", "nope.py", os.path.join(self.d, "missing.py"))
        self.assertEqual(r.returncode, 2)

    def test_bad_stdin_skips_junction(self):
        r = self.run_l(None, self.fake("junction"), self.fake("colocate"), raw="not json")
        self.assertNotIn("junction", " ".join(self.order()))


if __name__ == "__main__":
    unittest.main()
