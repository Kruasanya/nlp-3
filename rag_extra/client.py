"""Minimal sequential GigaChat REST client. Credentials/tokens are never persisted."""
import json
import os
import ssl
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPSHandler, HTTPRedirectHandler, Request, build_opener

VERSION_ROOT = Path(__file__).resolve().parents[1] / 'version_2'
PROJECT_ROOT = VERSION_ROOT.parent
AUTH_URL = 'https://ngw.devices.sberbank.ru:9443/api/v2/oauth'
API_URL = 'https://api.giga.chat/v1'


class ApiError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ApiError('Unexpected API redirect; request was not forwarded.')


def settings(env_path=None):
    values = {}
    path = Path(env_path) if env_path else PROJECT_ROOT / '.env'
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                values[key.strip()] = value.strip().strip('\"\'')
    for key in ('GIGACHAT_CREDENTIALS', 'GIGACHAT_SCOPE', 'GIGACHAT_CA_BUNDLE'):
        if key in os.environ:
            values[key] = os.environ[key]
    return values


class Client:
    def __init__(self, values=None):
        values = settings() if values is None else values
        self._credential = values.get('GIGACHAT_CREDENTIALS', '').strip()
        if self._credential.lower().startswith('basic '):
            self._credential = self._credential[6:].strip()
        if not self._credential or any(ch.isspace() for ch in self._credential):
            raise ApiError('Fill GIGACHAT_CREDENTIALS in the project .env with a single Authorization Key.')
        self.scope = values.get('GIGACHAT_SCOPE', 'GIGACHAT_API_PERS')
        if self.scope not in {'GIGACHAT_API_PERS', 'GIGACHAT_API_B2B', 'GIGACHAT_API_CORP'}:
            raise ApiError('Unsupported GigaChat scope.')
        self.context = ssl.create_default_context()
        ca_path = values.get('GIGACHAT_CA_BUNDLE')
        if ca_path:
            self.context.load_verify_locations(cafile=str(PROJECT_ROOT / ca_path))
        elif (VERSION_ROOT / 'certs/russian_trusted_root_ca_pem.crt').exists():
            self.context.load_verify_locations(cafile=str(VERSION_ROOT / 'certs/russian_trusted_root_ca_pem.crt'))
        self.opener = build_opener(HTTPSHandler(context=self.context), NoRedirect())
        self._token = None
        self._expires = 0

    def _send(self, url, payload=None, auth=False):
        headers = {'Accept': 'application/json'}
        if auth:
            headers.update({'Content-Type': 'application/x-www-form-urlencoded',
                            'Authorization': 'Basic ' + self._credential, 'RqUID': str(uuid.uuid4())})
            data = urlencode({'scope': self.scope}).encode()
        else:
            headers['Authorization'] = 'Bearer ' + self.token()
            headers['Content-Type'] = 'application/json'
            data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
        request = Request(url, data=data, headers=headers)
        try:
            with self.opener.open(request, timeout=60) as response:
                result = json.load(response)
        except HTTPError as exc:
            # Do not echo provider bodies, request headers, keys or tokens to logs.
            raise ApiError('GigaChat HTTP ' + str(exc.code) + '; check credentials, access and quota.') from None
        except (URLError, TimeoutError, OSError) as exc:
            reason = getattr(exc, 'reason', exc)
            if isinstance(reason, ssl.SSLError):
                raise ApiError('TLS certificate verification failed; configure GIGACHAT_CA_BUNDLE. Verification remains enabled.') from None
            raise ApiError('GigaChat connection failed or timed out; no automatic retry.') from None
        except (ValueError, UnicodeError):
            raise ApiError('GigaChat returned invalid JSON.') from None
        if not isinstance(result, dict):
            raise ApiError('Unexpected API response type.')
        return result

    def token(self):
        if not self._token or time.time() >= self._expires - 60:
            response = self._send(AUTH_URL, auth=True)
            if not isinstance(response.get('access_token'), str) or not response['access_token']:
                raise ApiError('OAuth response is missing an access token.')
            self._token = response['access_token']
            expiry = float(response['expires_at'])
            self._expires = expiry / 1000 if expiry > 100_000_000_000 else expiry
        return self._token

    def models(self):
        response = self._send(API_URL + '/models')
        models = response.get('data')
        if not isinstance(models, list):
            raise ApiError('API returned no model list.')
        return models

    def chat(self, model, messages, max_tokens=64, response_format=None):
        payload = {'model': model, 'messages': messages, 'temperature': 0,
                   'max_tokens': max_tokens, 'stream': False}
        if response_format is not None:
            payload['response_format'] = response_format
        return self._send(API_URL + '/chat/completions', payload)

    def embeddings(self, model, texts):
        return self._send(API_URL + '/embeddings', {'model': model, 'input': texts})
