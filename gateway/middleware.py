# gateway/middleware.py
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
import time
import logging
import uuid
from typing import Callable

# Setup logging configuration
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# Create loggers
access_logger = logging.getLogger("access")
error_logger = logging.getLogger("error")
audit_logger = logging.getLogger("audit")

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware to log all requests and responses"""
    
    async def dispatch(self, request: Request, call_next: Callable):
        # Generate unique request ID
        request_id = str(uuid.uuid4())[:8]
        request.state.request_id = request_id
        
        # Log request start
        start_time = time.time()
        
        # Get client info
        client_host = request.client.host if request.client else "unknown"
        
        # Log request
        access_logger.info(
            f"Request [{request_id}] {request.method} {request.url.path} from {client_host}"
        )
        
        # Special logging for write operations
        if request.method in ["POST", "PUT", "DELETE"]:
            audit_logger.info(f"AUDIT [{request_id}] {request.method} {request.url.path}")
        
        try:
            # Process request
            response = await call_next(request)
            
            # Calculate processing time
            process_time = time.time() - start_time
            
            # Log response
            access_logger.info(
                f"Response [{request_id}] Status: {response.status_code} Time: {process_time:.3f}s"
            )
            
            # Add custom headers
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Process-Time"] = f"{process_time:.3f}s"
            
            return response
            
        except Exception as e:
            error_logger.error(f"Error [{request_id}] {str(e)}")
            raise


class MetricsMiddleware(BaseHTTPMiddleware):
    """Simplified metrics middleware"""
    
    def __init__(self, app):
        super().__init__(app)
        self.total_requests = 0
        self.methods = {}
        self.status_codes = {}
        self.total_time = 0
    
    async def dispatch(self, request: Request, call_next: Callable):
        self.total_requests += 1
        
        method = request.method
        if method not in self.methods:
            self.methods[method] = 0
        self.methods[method] += 1
        
        start_time = time.time()
        response = await call_next(request)
        process_time = time.time() - start_time
        self.total_time += process_time
        
        status = str(response.status_code)[0] + "xx"
        if status not in self.status_codes:
            self.status_codes[status] = 0
        self.status_codes[status] += 1
        
        return response
    
    def get_metrics(self):
        avg_time = self.total_time / self.total_requests if self.total_requests > 0 else 0
        return {
            "total_requests": self.total_requests,
            "requests_by_method": self.methods,
            "requests_by_status": self.status_codes,
            "avg_response_time": f"{avg_time:.3f}s"
        }


class ErrorTrackingMiddleware(BaseHTTPMiddleware):
    """Simplified error tracking middleware"""
    
    def __init__(self, app):
        super().__init__(app)
        self.error_count = 0
        self.errors_by_status = {}
        self.recent_errors = []
    
    async def dispatch(self, request: Request, call_next: Callable):
        try:
            response = await call_next(request)
            
            if response.status_code >= 400:
                self.error_count += 1
                status = str(response.status_code)
                
                if status not in self.errors_by_status:
                    self.errors_by_status[status] = 0
                self.errors_by_status[status] += 1
                
                self.recent_errors.append({
                    "time": time.time(),
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code
                })
                
                if len(self.recent_errors) > 10:
                    self.recent_errors.pop(0)
            
            return response
            
        except Exception as e:
            self.error_count += 1
            self.recent_errors.append({
                "time": time.time(),
                "method": request.method,
                "path": request.url.path,
                "error": str(e)
            })
            raise
    
    def get_error_stats(self):
        return {
            "total_errors": self.error_count,
            "errors_by_status": self.errors_by_status,
            "recent_errors": self.recent_errors[-5:]  # Last 5 errors
        }