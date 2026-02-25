# gateway/error_handlers.py
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
import traceback
import logging
from typing import Union, Dict, Any
from datetime import datetime

# Setup logging
logger = logging.getLogger("error")

class DetailedHTTPException(HTTPException):
    """Custom HTTP exception with additional details"""
    def __init__(
        self, 
        status_code: int, 
        detail: str = None, 
        error_code: str = None,
        service: str = None,
        headers: Dict[str, Any] = None
    ):
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.error_code = error_code or f"ERR_{status_code}"
        self.service = service
        self.timestamp = datetime.utcnow().isoformat()

class ServiceUnavailableError(DetailedHTTPException):
    """Service unavailable error"""
    def __init__(self, service: str, detail: str = None):
        super().__init__(
            status_code=503,
            detail=detail or f"Service '{service}' is currently unavailable",
            error_code="SERVICE_UNAVAILABLE",
            service=service
        )

class ValidationError(DetailedHTTPException):
    """Validation error"""
    def __init__(self, detail: str, field: str = None):
        super().__init__(
            status_code=422,
            detail=detail,
            error_code="VALIDATION_ERROR"
        )
        self.field = field

class AuthenticationError(DetailedHTTPException):
    """Authentication error"""
    def __init__(self, detail: str = "Authentication failed"):
        super().__init__(
            status_code=401,
            detail=detail,
            error_code="AUTHENTICATION_ERROR"
        )

class AuthorizationError(DetailedHTTPException):
    """Authorization error"""
    def __init__(self, detail: str = "Insufficient permissions"):
        super().__init__(
            status_code=403,
            detail=detail,
            error_code="AUTHORIZATION_ERROR"
        )

class NotFoundError(DetailedHTTPException):
    """Resource not found error"""
    def __init__(self, resource: str, resource_id: Union[str, int] = None):
        detail = f"{resource} not found"
        if resource_id:
            detail = f"{resource} with ID '{resource_id}' not found"
        super().__init__(
            status_code=404,
            detail=detail,
            error_code="RESOURCE_NOT_FOUND"
        )

async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with detailed response"""
    error_response = {
        "error": {
            "code": getattr(exc, "error_code", f"HTTP_{exc.status_code}"),
            "message": exc.detail,
            "status_code": exc.status_code,
            "timestamp": datetime.utcnow().isoformat(),
            "path": str(request.url.path),
            "method": request.method
        }
    }
    
    # Add optional fields if they exist
    if hasattr(exc, "service") and exc.service:
        error_response["error"]["service"] = exc.service
    if hasattr(exc, "field") and exc.field:
        error_response["error"]["field"] = exc.field
    
    # Log the error
    logger.error(
        f"HTTP Exception: {exc.status_code} - {exc.detail} - "
        f"Path: {request.url.path} - Method: {request.method}"
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response,
        headers=getattr(exc, "headers", None)
    )

async def validation_exception_handler(request: Request, exc):
    """Handle validation errors from Pydantic"""
    errors = []
    if hasattr(exc, "errors"):
        for error in exc.errors():
            errors.append({
                "field": ".".join(str(loc) for loc in error["loc"]),
                "message": error["msg"],
                "type": error["type"]
            })
    
    error_response = {
        "error": {
            "code": "VALIDATION_ERROR",
            "message": "Request validation failed",
            "status_code": 422,
            "timestamp": datetime.utcnow().isoformat(),
            "path": str(request.url.path),
            "method": request.method,
            "validation_errors": errors
        }
    }
    
    logger.error(f"Validation Error: {errors} - Path: {request.url.path}")
    
    return JSONResponse(status_code=422, content=error_response)

async def generic_exception_handler(request: Request, exc: Exception):
    """Handle any unhandled exceptions"""
    # Log full traceback for debugging
    logger.error(
        f"Unhandled Exception: {str(exc)}\n"
        f"Traceback: {traceback.format_exc()}\n"
        f"Path: {request.url.path} - Method: {request.method}"
    )
    
    error_response = {
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected error occurred",
            "status_code": 500,
            "timestamp": datetime.utcnow().isoformat(),
            "path": str(request.url.path),
            "method": request.method
        }
    }
    
    # In development, you might want to include the error details
    # Remove this in production!
    error_response["error"]["debug"] = str(exc)
    
    return JSONResponse(status_code=500, content=error_response)

async def starlette_http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle Starlette HTTP exceptions"""
    return await http_exception_handler(request, exc)