import io
import ssl
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from gigachat_qa.client import ApiError, Client, NoRedirect


class ClientTests(unittest.TestCase):
    def test_import_and_construction_do_not_connect_and_tls_is_enabled(self):
        client = Client({'GIGACHAT_CREDENTIALS': 'test_key'})
        self.assertEqual(client.context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(client.context.check_hostname)
        self.assertIsNone(client._token)

    def test_token_is_cached_and_seconds_or_milliseconds_are_supported(self):
        for expiry in (2_000_000_000, 2_000_000_000_000):
            client = Client({'GIGACHAT_CREDENTIALS': 'test_key'})
            with patch.object(client, '_send', return_value={'access_token': 'private_token', 'expires_at': expiry}) as send:
                self.assertEqual(client.token(), 'private_token')
                self.assertEqual(client.token(), 'private_token')
                self.assertEqual(send.call_count, 1)
                self.assertEqual(client._expires, 2_000_000_000)

    def test_http_error_does_not_echo_secret_body(self):
        client = Client({'GIGACHAT_CREDENTIALS': 'private_key'})
        error = HTTPError('https://api.giga.chat', 401, 'unauthorized', {}, io.BytesIO(b'private_key private_token'))
        with patch.object(client.opener, 'open', side_effect=error):
            with self.assertRaises(ApiError) as caught:
                client.token()
        self.assertNotIn('private_key', str(caught.exception))
        self.assertNotIn('private_token', str(caught.exception))
        self.assertIn('401', str(caught.exception))

    def test_redirect_is_not_followed_with_credentials(self):
        with self.assertRaises(ApiError):
            NoRedirect().redirect_request(None, None, 302, '', {}, 'https://other.invalid')

    def test_blank_or_multiline_key_is_rejected(self):
        for key in ('', 'one\ntwo'):
            with self.assertRaises(ApiError):
                Client({'GIGACHAT_CREDENTIALS': key})

class RuntimeLockTests(unittest.TestCase):
    def test_second_run_is_rejected_without_waiting(self):
        import tempfile
        from pathlib import Path
        from gigachat_qa import runtime
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(runtime, 'VERSION_ROOT', Path(directory)):
                with runtime.exclusive_run():
                    with self.assertRaises(ValueError):
                        with runtime.exclusive_run():
                            self.fail('Concurrent run acquired lock')
                with runtime.exclusive_run():
                    pass


if __name__ == '__main__':
    unittest.main()
