import unittest

from staging_restart_test import validate_identity, LABEL, NETWORK, NAME


def fixture():
    label = "123456abcdef"
    container = {
        "Name": "/" + NAME, "State": {"Running": True},
        "Config": {"Labels": {LABEL: label}},
        "NetworkSettings": {"Networks": {NETWORK: {"IPAddress": "172.30.0.2"}}},
        "HostConfig": {"PortBindings": {}, "RestartPolicy": {"Name": "unless-stopped"}},
    }
    network = {"Name": NETWORK, "Internal": True, "Driver": "bridge",
               "Labels": {LABEL: label}, "Containers": {"id": {}}}
    return container, network


class RestartGuards(unittest.TestCase):
    def test_expected_identity(self):
        self.assertTrue(validate_identity(*fixture()))

    def test_refuse_other_network_or_port(self):
        container, network = fixture()
        container["HostConfig"]["PortBindings"] = {"18443/tcp": [{"HostPort":"18443"}]}
        self.assertFalse(validate_identity(container, network))
        container, network = fixture()
        network["Containers"]["n8n"] = {}
        self.assertFalse(validate_identity(container, network))

    def test_refuse_wrong_label(self):
        container, network = fixture()
        network["Labels"][LABEL] = "different123"
        self.assertFalse(validate_identity(container, network))


if __name__ == "__main__":
    unittest.main()
