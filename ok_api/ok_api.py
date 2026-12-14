import re
import warnings
from hashlib import md5

import requests

from ._parameters import normalize_params
from .ok_exceptions import ApiError


def _parse_response(response, method, *, expect_json=True):
    """Check HTTP and OK errors even if only one of the header and body is present."""
    data = None
    invalid_json = False
    if response.content:
        try:
            data = response.json()
        except ValueError:
            invalid_json = True

    fields = data if isinstance(data, dict) else {}
    code = fields.get('error_code') or response.headers.get('invocation-error')
    if isinstance(code, str) and code.isdecimal():
        code = int(code)
    if code:
        # Error descriptions can echo signed URLs or request parameters. Keep
        # only the symbolic OK error name in the printable exception.
        name = re.match(r'^([A-Z][A-Z0-9_]+)(?:\s*:|$)', str(fields.get('error_msg', '')))
        message = name.group(1) if name else 'OK API error'
        raise ApiError(
            message,
            code=code,
            method=method,
            data=fields.get('error_data'),
            status_code=response.status_code,
        )
    if not response.ok:
        raise ApiError(f'HTTP {response.status_code}', method=method, status_code=response.status_code)
    if expect_json and invalid_json:
        raise ApiError('Invalid JSON response', method=method, status_code=response.status_code)
    return data


class _Method:
    def __init__(self, client, name):
        self._client = client
        self._name = name

    def __getattr__(self, item):
        if item.startswith('_'):
            raise AttributeError(item)
        return _Method(self._client, f'{self._name}.{item}')

    def __call__(self, *args, **kwargs):
        if args:
            warnings.warn(
                'Positional arguments are ignored. Use keyword arguments.',
                DeprecationWarning,
                stacklevel=2,
            )
        return self._client._request(self._name, kwargs)


class OkApi:
    """Клиент REST API ОК. Переданная извне сессия остаётся у вызывающего кода."""

    _API_URL = 'https://api.ok.ru/fb.do'
    _RETRYABLE_READS = {'friends.get', 'users.getInfo', 'users.getCurrentUser'}

    def __init__(
        self,
        access_token,
        application_key,
        application_secret_key=None,
        *,
        session_secret_key=None,
        raise_on_api_error=False,
        session=None,
        timeout=30,
        upload_timeout=300,
        retry_reads=False,
    ):
        if not application_key:
            raise ValueError('application_key is required')
        if access_token is not None and not access_token:
            raise ValueError('Use access_token=None for a sessionless call')
        if session_secret_key is not None:
            if not session_secret_key or access_token is None or application_secret_key is not None:
                raise ValueError(
                    'session_secret_key requires access_token without application_secret_key'
                )
            self._signing_key = session_secret_key
        elif not application_secret_key:
            raise ValueError('application_secret_key is required without session_secret_key')
        elif access_token is None:
            self._signing_key = application_secret_key
        else:
            self._signing_key = md5((access_token + application_secret_key).encode()).hexdigest()

        self._access_token = access_token
        self._application_key = application_key
        self._raise_on_api_error = raise_on_api_error
        self._retry_reads = retry_reads
        self.timeout = timeout
        self.upload_timeout = upload_timeout
        self._owns_session = session is None
        self.http = requests.Session() if session is None else session

    def close(self):
        if self._owns_session:
            self.http.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def __getattr__(self, item):
        if item.startswith('_'):
            raise AttributeError(item)
        return _Method(self, item)

    def _signature(self, params):
        values = ''.join(f'{name}={params[name]}' for name in sorted(params))
        return md5((values + self._signing_key).encode()).hexdigest()

    def _request(self, method, kwargs, *, return_json=False):
        params = normalize_params(method, kwargs)
        params.update(application_key=self._application_key, method=method)
        params['sig'] = self._signature(params)
        if self._access_token is not None:
            params['access_token'] = self._access_token
        try:
            req = self.http.post(self._API_URL, data=params, timeout=self.timeout)
        except (requests.Timeout, requests.ConnectionError):
            if not self._retry_reads or method not in self._RETRYABLE_READS:
                raise
            req = self.http.post(self._API_URL, data=params, timeout=self.timeout)
        if return_json or self._raise_on_api_error or not req.ok:
            data = _parse_response(req, method)
            if return_json:
                return data
        return req
