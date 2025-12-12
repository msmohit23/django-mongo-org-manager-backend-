import pytest
import time
from rest_framework import status

def test_health_check_format(auth_client):
    response = auth_client.get('/health/')
    
    assert response.status_code == status.HTTP_200_OK
    data = response.data
    
    assert data['status'] == 'ok'
    assert data['mongodb'] == 'connected'
    assert 'db_latency_ms' in data
    assert isinstance(data['db_latency_ms'], (int, float))
    assert 'version' in data
