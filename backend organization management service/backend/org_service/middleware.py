import time
import json
import logging

logger = logging.getLogger(__name__)

class RequestLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start_time = time.time()
        
        response = self.get_response(request)
        
        duration = time.time() - start_time
        
        # Admin ID if available
        admin_id = getattr(request, 'admin_id', None)
        
        log_data = {
            'path': request.path,
            'method': request.method,
            'status_code': response.status_code,
            'duration_seconds': round(duration, 4),
            'admin_id': admin_id
        }
        
        # Structured log to stdout (using print for simplicity as requested, or logging)
        # Requirement: "Write logs to stdout in structured JSON-format-ready strings"
        print(json.dumps(log_data))
        
        return response
