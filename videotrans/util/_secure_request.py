# Resolve TLS verification in one place.

import logging

import requests

logger = logging.getLogger('VideoTrans')


def _settings():
    # Lazy import avoids a circular import at module load.
    from videotrans.configure.config import settings
    return settings


def _insecure_endpoints(value):
    if not value:
        return set()
    if isinstance(value, (list, tuple, set)):
        return {str(item).strip() for item in value if str(item).strip()}
    return {item.strip() for item in str(value).split(',') if item.strip()}


def secure_request(method, endpoint, url, **kwargs):
    settings = _settings()
    ca_bundle = getattr(settings, 'tls_ca_bundle', '') or ''
    insecure = _insecure_endpoints(getattr(settings, 'allow_insecure_tls', '') or '')
    if endpoint in insecure:
        verify = False
        logger.warning('TLS verification is disabled for endpoint %s', endpoint)
    elif ca_bundle:
        verify = ca_bundle
    else:
        verify = True
    return requests.request(method, url, verify=verify, **kwargs)
