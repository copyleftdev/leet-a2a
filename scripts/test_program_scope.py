"""The scope matcher must refuse anything a program has not allowed. No test uses the network."""
import ipaddress
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from program_scope import MAX_RATE, MAX_TARGETS, ScopeError, load  # noqa: E402

PUBLIC = "93.184.216.34"
DNS = {
    "app.example.com": [PUBLIC],
    "a.b.example.com": [PUBLIC],
    "example.com": [PUBLIC],
    "admin.example.com": [PUBLIC],
    "evilexample.com": [PUBLIC],
    "example.com.evil.net": [PUBLIC],
    "internal.example.com": ["10.0.0.5"],
    "lab.example.com": ["192.0.2.9"],
    "loop.example.com": ["127.0.0.1"],
    "moved.example.com": ["203.0.113.9"],
    "split.example.com": [PUBLIC, "10.0.0.5"],
    "empty.example.com": [],
}


def resolver(name):
    if name not in DNS:
        raise ScopeError(f"{name} does not resolve")
    return [ipaddress.IPv4Address(a) for a in DNS[name]]


def scope(**changes):
    base = {"authorized": True, "in_scope": ["*.example.com"], "targets": ["app.example.com"]}
    base.update(changes)
    return base


def plan(**changes):
    return load(scope(**changes), resolver)


def refused(test, **changes):
    with test.assertRaises(ScopeError):
        plan(**changes)


class MatchingTest(unittest.TestCase):
    def test_wildcard_covers_subdomains_at_any_depth_but_not_the_apex(self):
        result = plan(targets=["app.example.com", "a.b.example.com"])
        self.assertEqual([t["target"] for t in result["targets"]], ["app.example.com", "a.b.example.com"])
        self.assertEqual(result["targets"][0]["allowed_by"], "*.example.com")
        refused(self, targets=["example.com"])

    def test_wildcard_does_not_match_lookalike_names(self):
        for target in ("evilexample.com", "example.com.evil.net"):
            with self.subTest(target=target):
                refused(self, targets=[target])

    def test_exact_rule_matches_only_that_host(self):
        self.assertEqual(plan(in_scope=["example.com"], targets=["EXAMPLE.com."])["targets"][0]["target"], "example.com")
        refused(self, in_scope=["example.com"], targets=["app.example.com"])

    def test_out_of_scope_wins(self):
        refused(self, targets=["admin.example.com"], out_of_scope=["admin.example.com"])
        refused(self, targets=["a.b.example.com"], out_of_scope=["*.b.example.com"])
        self.assertTrue(plan(targets=["app.example.com"], out_of_scope=["admin.example.com"]))

    def test_ip_rules_and_blocks(self):
        result = plan(in_scope=["203.0.113.0/28"], targets=["203.0.113.5"])
        self.assertEqual(result["targets"][0]["kind"], "ip")
        refused(self, in_scope=["203.0.113.0/28"], targets=["203.0.113.16"])
        refused(self, in_scope=["203.0.113.0/28"], targets=["203.0.113.5"], out_of_scope=["203.0.113.5"])
        refused(self, in_scope=["*.example.com"], targets=["203.0.113.5"])  # host rules never cover IPs

    def test_one_bad_target_rejects_the_whole_scope(self):
        refused(self, targets=["app.example.com", "evilexample.com"])

    def test_duplicates_collapse(self):
        self.assertEqual(len(plan(targets=["app.example.com", "APP.example.com"])["targets"]), 1)


class ResolutionTest(unittest.TestCase):
    def test_refuses_names_that_resolve_to_private_space(self):
        for target in ("internal.example.com", "loop.example.com", "split.example.com"):
            with self.subTest(target=target):
                refused(self, targets=[target])

    def test_private_resolution_allowed_only_when_an_ip_rule_names_it(self):
        result = plan(in_scope=["*.example.com", "10.0.0.0/24"], targets=["internal.example.com"])
        self.assertEqual(result["targets"][0]["resolved"], ["10.0.0.5"])
        refused(self, in_scope=["*.example.com", "10.1.0.0/24"], targets=["internal.example.com"])

    def test_documentation_addresses_need_an_explicit_rule(self):
        refused(self, targets=["lab.example.com"])
        self.assertTrue(plan(in_scope=["*.example.com", "192.0.2.0/24"], targets=["lab.example.com"]))

    def test_resolved_address_in_an_excluded_block_is_refused(self):
        refused(self, targets=["moved.example.com"], out_of_scope=["203.0.113.0/24"])
        refused(self, targets=["app.example.com"], out_of_scope=[PUBLIC])

    def test_unresolvable_or_empty_resolution_is_refused(self):
        refused(self, in_scope=["*.example.com"], targets=["nope.example.com"])
        refused(self, targets=["empty.example.com"])

    def test_ip_targets_are_not_resolved(self):
        def boom(name):
            raise AssertionError("resolver must not run for IP targets")
        self.assertTrue(load(scope(in_scope=["203.0.113.0/28"], targets=["203.0.113.5"]), boom))


class RuleSyntaxTest(unittest.TestCase):
    def test_refuses_over_broad_or_malformed_rules(self):
        for bad in ("*", "*.com", "*.", "*.*.example.com", "ex*.example.com", "0.0.0.0/0", "10.0.0.0/8",
                    "203.0.113.1/28", "2001:db8::/32", "https://example.com", "example.com/path",
                    "app.example.com:443", "bücher.example", "", " example.com", 5, None):
            with self.subTest(rule=bad):
                refused(self, in_scope=[bad])

    def test_refuses_malformed_targets(self):
        for bad in ("https://app.example.com", "app.example.com:443", "app.example.com/", "*.example.com",
                    "203.0.113.0/28", "::1", "app example.com", "", 5, None):
            with self.subTest(target=bad):
                refused(self, targets=[bad])

    def test_requires_rules_and_targets_within_bounds(self):
        refused(self, in_scope=[])
        refused(self, targets=[])
        refused(self, targets=[f"h{i}.example.com" for i in range(MAX_TARGETS + 1)])
        refused(self, in_scope=["*.example.com"] * 65)


class AttestationAndLimitsTest(unittest.TestCase):
    def test_requires_authorization(self):
        for bad in (False, "yes", 1, None):
            with self.subTest(bad=bad):
                refused(self, authorized=bad)
        with self.assertRaises(ScopeError):
            load({"in_scope": ["*.example.com"], "targets": ["app.example.com"]}, resolver)

    def test_defaults_are_gentle(self):
        result = plan()
        self.assertEqual((result["ports"], result["rate"], result["portscan"]), ([80, 443], 5, False))
        self.assertIn(8009, plan(portscan=True)["ports"])

    def test_port_and_rate_bounds(self):
        refused(self, ports=[80, 443, 8080, 8443, 9000])  # more than 4 without portscan
        self.assertTrue(plan(portscan=True, ports=list(range(1, 33))))
        refused(self, portscan=True, ports=list(range(1, 34)))
        for ports in ([], [0], [65536], [True], ["80"]):
            with self.subTest(ports=ports):
                refused(self, ports=ports)
        for rate in (0, MAX_RATE + 1, True, "5", None):
            with self.subTest(rate=rate):
                refused(self, rate=rate)
        refused(self, portscan="yes")

    def test_headers(self):
        self.assertEqual(plan(headers={"X-Bug-Bounty": "handle"})["headers"], {"X-Bug-Bounty": "handle"})
        for bad in ({"X Bad": "v"}, {"X-A": "line\r\nInjected: 1"}, {"X-A": ""}, {"X-A": 5}, ["X-A"],
                    {f"X-{i}": "v" for i in range(5)}):
            with self.subTest(headers=bad):
                refused(self, headers=bad)

    def test_unknown_keys_and_shapes(self):
        refused(self, nuclei=True)
        refused(self, program=5)
        with self.assertRaises(ScopeError):
            load(["app.example.com"], resolver)


if __name__ == "__main__":
    unittest.main()
