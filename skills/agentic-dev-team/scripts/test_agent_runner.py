"""Exercise the native process protocol with a controllable local executable."""
from __future__ import annotations
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("agent_runner.py")


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.binary = self.root / "fake-codex"
        self.binary.write_text(
            "#!" + sys.executable + "\n"
            "import json,os,pathlib,sys,time\n"
            "args=sys.argv[1:]\n"
            "mode=os.environ.get('ADT_TEST_MODE','ok')\n"
            "pathlib.Path(os.environ['ADT_TEST_CAPTURE']).write_text(json.dumps({'args':args,'prompt':sys.stdin.read(),'home':os.environ.get('HOME')}))\n"
            "if mode=='timeout': time.sleep(10)\n"
            "if mode=='large': print('x'*100000);sys.exit(0)\n"
            "print(json.dumps({'type':'thread.started','thread_id':'actual-test-session'}))\n"
            "if mode=='fail': print(json.dumps({'type':'turn.failed','error':{'message':'real failure'}}));sys.exit(0)\n"
            "if mode=='missing': print(json.dumps({'type':'turn.completed','usage':{'input_tokens':4,'output_tokens':1}}));sys.exit(0)\n"
            "text='{\"ok\":true}' if mode!='bad-json' else 'invalid structured output'\n"
            "pathlib.Path(args[args.index('--output-last-message')+1]).write_text(text)\n"
            "print(json.dumps({'type':'item.completed','item':{'id':'i1','type':'agent_message','text':text}}))\n"
            "print(json.dumps({'type':'turn.completed','usage':{'input_tokens':4,'cached_input_tokens':2,'output_tokens':1}}))\n"
        )
        self.binary.chmod(0o755)
        self.capture = self.root / "capture.json"

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, *flags, mode="ok", text=None):
        command = [sys.executable, "-B", str(SCRIPT), "run", "--repo", str(self.root),
                   "--codex-bin", str(self.binary), "--log-dir", str(self.root / "logs"),
                   "--output-format", "json", *flags]
        env = {**os.environ, "ADT_TEST_MODE": mode, "ADT_TEST_CAPTURE": str(self.capture)}
        return subprocess.run(command, input=text, capture_output=True, text=True, env=env, timeout=15)

    def test_actual_session_usage_and_configuration_are_preserved(self):
        run = self.invoke("--prompt", "Read the fixture", "--sandbox", "read-only")
        self.assertEqual(run.returncode, 0, run.stderr)
        value = json.loads(run.stdout)
        self.assertEqual(value["session_id"], "actual-test-session")
        self.assertEqual(value["usage"]["input_tokens"], 4)
        self.assertIsNone(value["total_cost_usd"])
        captured = json.loads(self.capture.read_text())
        self.assertEqual(captured["home"], os.environ.get("HOME"))
        self.assertIn("--sandbox", captured["args"])
        self.assertNotIn("--approve-for-me", captured["args"])
        self.assertFalse(any("bypass" in a or "ignore" in a for a in captured["args"]))
        records = [json.loads(x) for x in (Path(value["log_directory"]) / "records.jsonl").read_text().splitlines()]
        self.assertTrue(all(x["type"] == "adt.record.v1" and x["cwd"] == str(self.root) for x in records))
        self.assertEqual(records[-1]["data"]["type"], "turn.completed")

    def test_failed_turn_is_failure_even_with_zero_exit(self):
        result = self.invoke("--prompt", "Review", mode="fail")
        self.assertEqual(result.returncode, 1)
        self.assertTrue(json.loads(result.stdout)["is_error"])

    def test_missing_final_response_is_not_success(self):
        result = self.invoke("--prompt", "Review", mode="missing")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["result"], "")

    def test_timeout_records_interruption(self):
        result = self.invoke("--prompt", "Review", "--timeout", "0.1", mode="timeout")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["status"], "interrupted")

    def test_output_bound_rejects_truncated_result(self):
        result = self.invoke("--prompt", "Review", "--max-output-bytes", "1024", mode="large")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["status"], "interrupted")

    def test_legacy_print_prompt_from_stdin(self):
        result = self.invoke("--print", text="Review the example")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Review the example", json.loads(self.capture.read_text())["prompt"])

    def test_unsupported_provider_alias_is_rejected(self):
        result = self.invoke("--prompt", "Review", "--model", "sonnet")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.capture.exists())

    def test_bypass_flag_is_rejected(self):
        result = self.invoke("--prompt", "Review", "--dangerously-skip-permissions")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.capture.exists())

    def test_explicit_resume_and_schema(self):
        schema = self.root / "schema.json"
        schema.write_text('{"type":"object"}')
        result = self.invoke("--prompt", "Continue", "--resume", "chosen-session", "--output-schema", str(schema))
        self.assertEqual(result.returncode, 0, result.stderr)
        args = json.loads(self.capture.read_text())["args"]
        self.assertEqual(args[:3], ["exec", "resume", "chosen-session"])
        self.assertNotIn("--last", args)
        self.assertEqual(json.loads(result.stdout)["structured_output"], {"ok": True})

    def test_bad_structured_output_is_failure(self):
        schema = self.root / "schema.json"
        schema.write_text('{"type":"object"}')
        result = self.invoke("--prompt", "Report", "--output-schema", str(schema), mode="bad-json")
        self.assertEqual(result.returncode, 1)
        self.assertTrue(json.loads(result.stdout)["is_error"])


if __name__ == "__main__":
    unittest.main()
