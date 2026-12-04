import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from trimline_app_updates import AppUpdates, published_version, version_parts, RELEASE_API


class AppUpdateTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.enterContext(patch.dict(os.environ,APPDATA=temporary.name,LOCALAPPDATA=temporary.name))
        self.service=AppUpdates()

    def response(self,version='3.0.0',id=117307):
        return io.BytesIO(json.dumps({'data':[{'id':id,'version':version}]}).encode())

    def test_status_makes_no_network_request(self):
        with patch('trimline_app_updates.urlopen') as network:
            self.assertEqual(self.service.status()['status'],'not_checked')
            network.assert_not_called()

    def test_current_newer_and_ahead_versions(self):
        self.enterContext(patch('trimline_app_updates.sim.VERSION','3.0.0'))
        for latest,expected in [('3.0.0','current'),('3.1','available'),('3.0.1','available'),('2.9.0','ahead')]:
            with self.subTest(latest=latest), patch('trimline_app_updates.urlopen',return_value=self.response(latest)) as network:
                result=self.service.check()
                self.assertEqual(result['status'],expected)
                self.assertEqual(AppUpdates().status()['latest_version'],latest)
                self.assertEqual(network.call_args.args[0].full_url,RELEASE_API)

    def test_wrong_listing_malformed_and_oversized_response_are_not_current(self):
        for body in (self.response(id=123),io.BytesIO(b'not json'),io.BytesIO(b'x'*262145),self.response('3.1-beta')):
            with patch('trimline_app_updates.urlopen',return_value=body):
                self.assertEqual(self.service.check()['status'],'unavailable')
        with self.assertRaises(ValueError): published_version({'data':[{'id':117307,'version':'3.1'},{'id':117307,'version':'3.2'}]})

    def test_offline_is_reported_without_claiming_up_to_date(self):
        with patch('trimline_app_updates.urlopen',side_effect=OSError('offline')):
            result=self.service.check()
        self.assertEqual(result['status'],'unavailable')
        self.assertNotIn('offline',result['message'])
        self.assertTrue(result['checked_at'])

    def test_versions_compare_numerically(self):
        self.assertGreater(version_parts('3.10'),version_parts('3.9.9'))
        self.assertEqual(version_parts('v3'),version_parts('3.0.0'))
        for bad in ('3.1.0.1','latest','9999.0',None,3):
            with self.assertRaises(ValueError): version_parts(bad)

    def test_upgrade_recomputes_cached_status_without_network(self):
        with patch('trimline_app_updates.sim.VERSION','3.0.0'),patch('trimline_app_updates.urlopen',return_value=self.response('3.1.0')):
            self.assertEqual(self.service.check()['status'],'available')
        with patch('trimline_app_updates.sim.VERSION','3.1.0'),patch('trimline_app_updates.urlopen') as network:
            self.assertEqual(AppUpdates().status()['status'],'current')
            network.assert_not_called()


if __name__=='__main__':unittest.main()
