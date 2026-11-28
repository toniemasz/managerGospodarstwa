"""Sprawdzenie konfiguracji produkcyjnej poza automatycznym trybem pytest."""

import os
from pathlib import Path
import subprocess
import sys

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROBE = r'''
import re
import sys
from unittest.mock import patch

import django
django.setup()

from django.conf import settings
from django.core.management import call_command
from django.db.backends.postgresql.base import DatabaseWrapper
from django.test import Client, override_settings
from sows.auth_views import SecureLoginView

assert settings.DEBUG is False
assert settings.TESTING is False
assert settings.STORAGES['staticfiles']['BACKEND'] == (
    'whitenoise.storage.CompressedManifestStaticFilesStorage'
)

with override_settings(STATIC_ROOT=sys.argv[1]):
    call_command('collectstatic', interactive=False, verbosity=0)
    with patch.object(DatabaseWrapper, 'get_new_connection',
                      side_effect=AssertionError('Unexpected database access')):
        client = Client(raise_request_exception=False)
        if sys.argv[2] == 'error':
            with patch.object(SecureLoginView, 'get',
                              side_effect=RuntimeError('production-log-probe')):
                response = client.get('/login/', secure=True)
            assert response.status_code == 500
            assert b'production-log-probe' not in response.content
            assert b'Traceback' not in response.content
        else:
            response = client.get('/login/', secure=True)
            assert response.status_code == 200, response.exc_info
            html = response.content.decode()
            assert 'csrfmiddlewaretoken' in html
            assert 'name="username"' in html
            assert 'name="password"' in html
            urls = re.findall(r'(?:src|href)="(/static/[^"?]+)', html)
            assert any('/images/favicon.' in url for url in urls)
            for url in urls:
                asset = client.get(url, secure=True)
                assert asset.status_code == 200, url
                asset.close()
            redirect = client.get('/login/')
            assert redirect.status_code in (301, 302)
            assert redirect['Location'] == 'https://testserver/login/'
'''


@pytest.mark.parametrize('mode', ['render', 'error'])
def test_login_with_production_settings_and_collected_assets(tmp_path, mode):
    environment = {
        **os.environ,
        'DJANGO_SETTINGS_MODULE': 'managerGospodarstwa.settings',
        'DEBUG': 'False',
        'SECRET_KEY': 'production-login-test-only',
        'ALLOWED_HOSTS': 'testserver',
        'DATABASE_URL': 'postgresql://postgres@127.0.0.1:1/unused',
        'TEST_DATABASE_URL': 'postgresql://postgres@127.0.0.1:1/unused',
        'CACHE_URL': '',
        'SECURE_SSL_REDIRECT': 'True',
        'RENDER_EXTERNAL_HOSTNAME': '',
    }
    result = subprocess.run(
        [sys.executable, '-c', PROBE, str(tmp_path / 'static'), mode],
        cwd=PROJECT_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    if mode == 'error':
        assert 'Internal Server Error: /login/' in result.stderr
        assert 'RuntimeError: production-log-probe' in result.stderr
        assert 'Traceback' in result.stderr
