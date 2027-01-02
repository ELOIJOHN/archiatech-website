import json
from pathlib import Path
import unittest

from staging_n8n_test import adapt_workflow, STAGING_URL


def fixture():
    return json.loads((Path(__file__).resolve().parent.parent / "n8n_workflow.json").read_text())


class WorkflowAdaptationTests(unittest.TestCase):
    def test_only_fixed_destination_changed(self):
        workflow = fixture()
        result = adapt_workflow(json.dumps(workflow))
        self.assertFalse(result["active"])
        for original, node in zip(workflow["nodes"][1:], result["nodes"][1:]):
            self.assertEqual(node["parameters"]["url"], STAGING_URL)
            original["parameters"]["url"] = STAGING_URL
            self.assertEqual(node, original)
        self.assertEqual(result["connections"], workflow["connections"])

    def test_reject_active_workflow(self):
        workflow = fixture()
        workflow["active"] = True
        with self.assertRaises(RuntimeError):
            adapt_workflow(json.dumps(workflow))

    def test_reject_wrong_destination_or_disabled_tls(self):
        workflow = fixture()
        workflow["nodes"][1]["parameters"]["url"] = "https://example.com"
        with self.assertRaises(RuntimeError):
            adapt_workflow(json.dumps(workflow))
        workflow = fixture()
        workflow["nodes"][1]["parameters"]["options"]["allowUnauthorizedCerts"] = True
        with self.assertRaises(RuntimeError):
            adapt_workflow(json.dumps(workflow))


if __name__ == "__main__":
    unittest.main()
