# gateway/main.py
from fastapi import FastAPI, HTTPException, Request, Depends, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
import httpx
from typing import Any, Optional
from pydantic import BaseModel
from datetime import timedelta, datetime
import logging

# Import middleware
from middleware import RequestLoggingMiddleware, MetricsMiddleware, ErrorTrackingMiddleware

# Import error handlers
from error_handlers import (
    http_exception_handler,
    validation_exception_handler,
    generic_exception_handler,
    starlette_http_exception_handler,
    DetailedHTTPException,
    ServiceUnavailableError,
    ValidationError,
    AuthenticationError,
    AuthorizationError,
    NotFoundError
)

# Import auth module
from auth import (
    verify_token, create_access_token, authenticate_user,
    get_current_user, require_role, TokenData,
    ACCESS_TOKEN_EXPIRE_MINUTES
)

# Setup logging
logger = logging.getLogger(__name__)

app = FastAPI(
    title="API Gateway with Authentication, Logging, and Error Handling", 
    version="1.0.0",
    description="Gateway for Student and Course Microservices"
)

# Add exception handlers
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(StarletteHTTPException, starlette_http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

# Add middleware (simplified - just add them, don't try to store instances)
app.add_middleware(ErrorTrackingMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(MetricsMiddleware)

# Service URLs
SERVICES = {
    "student": "http://localhost:8001",
    "course": "http://localhost:8002"
}

# ============ REQUEST MODELS ============

# Auth Models
class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int
    user_role: str

class UserResponse(BaseModel):
    username: str
    full_name: str
    email: str
    role: str

# Student Models
class StudentCreate(BaseModel):
    name: str
    age: int
    email: str
    course: str

class StudentUpdate(BaseModel):
    name: Optional[str] = None
    age: Optional[int] = None
    email: Optional[str] = None
    course: Optional[str] = None

# Course Models
class CourseCreate(BaseModel):
    name: str
    code: str
    credits: int
    instructor: str
    department: str

class CourseUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    credits: Optional[int] = None
    instructor: Optional[str] = None
    department: Optional[str] = None

# Error Test Model
class ErrorTestRequest(BaseModel):
    trigger: str  # "validation", "auth", "not_found", "service", "server"

# ============ HELPER FUNCTIONS ============

async def forward_request(service: str, path: str, method: str, **kwargs) -> Any:
    """Forward request to the appropriate microservice"""
    if service not in SERVICES:
        raise NotFoundError("Service", service)
    
    url = f"{SERVICES[service]}{path}"
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            if method == "GET":
                response = await client.get(url, **kwargs)
            elif method == "POST":
                response = await client.post(url, **kwargs)
            elif method == "PUT":
                response = await client.put(url, **kwargs)
            elif method == "DELETE":
                response = await client.delete(url, **kwargs)
            else:
                raise HTTPException(status_code=405, detail="Method not allowed")
            
            if response.status_code >= 400:
                try:
                    error_detail = response.json()
                except:
                    error_detail = response.text
                
                if response.status_code == 404:
                    raise NotFoundError("Resource")
                elif response.status_code == 422:
                    raise ValidationError(str(error_detail))
                elif response.status_code == 401:
                    raise AuthenticationError()
                elif response.status_code == 403:
                    raise AuthorizationError()
                else:
                    raise DetailedHTTPException(
                        status_code=response.status_code,
                        detail=str(error_detail) if error_detail else f"Service returned {response.status_code}",
                        service=service
                    )
            
            if response.status_code == 204:
                return JSONResponse(content=None, status_code=204)
            
            try:
                content = response.json()
            except:
                content = response.text
            
            return JSONResponse(
                content=content,
                status_code=response.status_code
            )
            
    except httpx.RequestError as e:
        raise ServiceUnavailableError(
            service=service,
            detail=f"Failed to connect to {service} service: {str(e)}"
        )

# ============ SIMPLE METRICS ENDPOINT ============

@app.get("/gateway/metrics")
async def get_metrics(token_data: TokenData = Depends(verify_token)):
    """Simple metrics endpoint"""
    return {
        "message": "Metrics are being tracked in logs",
        "note": "Check the terminal for request logs"
    }

@app.get("/gateway/health")
async def health_check():
    """Health check endpoint"""
    services_status = {}
    
    async with httpx.AsyncClient() as client:
        for service_name, service_url in SERVICES.items():
            try:
                response = await client.get(f"{service_url}/", timeout=5.0)
                services_status[service_name] = {
                    "status": "healthy" if response.status_code == 200 else "unhealthy",
                    "status_code": response.status_code
                }
            except:
                services_status[service_name] = {
                    "status": "unhealthy",
                    "error": "Connection failed"
                }
    
    return {
        "gateway": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "services": services_status
    }

# ============ ERROR TESTING ENDPOINTS ============

@app.post("/gateway/test-error")
async def test_error_handling(test_data: ErrorTestRequest):
    """Test different error scenarios"""
    trigger = test_data.trigger
    
    if trigger == "validation":
        raise ValidationError("Invalid input data", field="test_field")
    elif trigger == "auth":
        raise AuthenticationError("Custom authentication failed")
    elif trigger == "not_found":
        raise NotFoundError("TestResource", "123")
    elif trigger == "service":
        raise ServiceUnavailableError("test-service", "Test service is down")
    elif trigger == "server":
        raise DetailedHTTPException(
            status_code=500,
            detail="Test internal server error",
            error_code="TEST_ERROR"
        )
    else:
        return {"message": f"Unknown test type: {trigger}"}

# ============ AUTHENTICATION ENDPOINTS ============

@app.post("/gateway/login", response_model=LoginResponse)
async def login(login_data: LoginRequest):
    """Login and get JWT token"""
    user = authenticate_user(login_data.username, login_data.password)
    
    if not user:
        raise AuthenticationError("Incorrect username or password")
    
    if user.get("disabled"):
        raise AuthorizationError("User account is disabled")
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["username"], "role": user["role"]},
        expires_delta=access_token_expires
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user_role": user["role"]
    }

@app.get("/gateway/users/me", response_model=UserResponse)
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    """Get current user information"""
    if not current_user:
        raise NotFoundError("User")
    return current_user

@app.post("/gateway/logout")
async def logout(
    credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())
):
    """Logout"""
    return {"message": "Successfully logged out"}

@app.get("/gateway/protected")
async def protected_route(token_data: TokenData = Depends(verify_token)):
    """Example protected route"""
    return {
        "message": "This is a protected endpoint",
        "user": token_data.username,
        "role": token_data.role
    }

@app.get("/gateway/admin-only")
async def admin_only_route(
    token_data: TokenData = Depends(require_role("admin"))
):
    """Admin only route"""
    return {
        "message": "This is an admin-only endpoint",
        "user": token_data.username,
        "role": token_data.role
    }

# ============ ROOT ENDPOINT ============

@app.get("/")
def read_root(request: Request):
    return {
        "message": "API Gateway with Enhanced Error Handling",
        "request_id": getattr(request.state, "request_id", None),
        "available_services": list(SERVICES.keys()),
        "documentation": "/docs",
        "endpoints": {
            "auth": {
                "POST /gateway/login": "Login",
                "GET /gateway/users/me": "Current user",
                "POST /gateway/logout": "Logout"
            },
            "monitoring": {
                "GET /gateway/health": "Health check",
                "GET /gateway/metrics": "Metrics"
            },
            "testing": {
                "POST /gateway/test-error": "Test errors"
            },
            "students": {
                "GET /gateway/students": "List students",
                "GET /gateway/students/{id}": "Get student",
                "POST /gateway/students": "Create student",
                "PUT /gateway/students/{id}": "Update student",
                "DELETE /gateway/students/{id}": "Delete student"
            },
            "courses": {
                "GET /gateway/courses": "List courses",
                "GET /gateway/courses/{id}": "Get course",
                "POST /gateway/courses": "Create course",
                "PUT /gateway/courses/{id}": "Update course",
                "DELETE /gateway/courses/{id}": "Delete course"
            }
        }
    }

# ============ STUDENT SERVICE ROUTES ============

@app.get("/gateway/students")
async def get_all_students(token_data: TokenData = Depends(verify_token)):
    """Get all students through gateway"""
    return await forward_request("student", "/api/students", "GET")

@app.get("/gateway/students/{student_id}")
async def get_student(
    student_id: int, 
    token_data: TokenData = Depends(verify_token)
):
    """Get a student by ID"""
    try:
        return await forward_request("student", f"/api/students/{student_id}", "GET")
    except NotFoundError:
        raise NotFoundError("Student", student_id)

@app.post("/gateway/students")
async def create_student(
    student: StudentCreate,
    token_data: TokenData = Depends(verify_token)
):
    """Create a new student"""
    if not student.name or len(student.name.strip()) == 0:
        raise ValidationError("Student name cannot be empty", "name")
    if student.age < 0 or student.age > 150:
        raise ValidationError("Invalid age", "age")
    if "@" not in student.email:
        raise ValidationError("Invalid email format", "email")
    
    return await forward_request("student", "/api/students", "POST", json=student.dict())

@app.put("/gateway/students/{student_id}")
async def update_student(
    student_id: int, 
    student: StudentUpdate,
    token_data: TokenData = Depends(verify_token)
):
    """Update a student"""
    update_data = {k: v for k, v in student.dict().items() if v is not None}
    return await forward_request("student", f"/api/students/{student_id}", "PUT", json=update_data)

@app.delete("/gateway/students/{student_id}")
async def delete_student(
    student_id: int,
    token_data: TokenData = Depends(verify_token)
):
    """Delete a student"""
    if token_data.role != "admin":
        raise AuthorizationError("Admin access required for delete operations")
    return await forward_request("student", f"/api/students/{student_id}", "DELETE")

# ============ COURSE SERVICE ROUTES ============

@app.get("/gateway/courses")
async def get_all_courses(token_data: TokenData = Depends(verify_token)):
    """Get all courses through gateway"""
    return await forward_request("course", "/api/courses", "GET")

@app.get("/gateway/courses/{course_id}")
async def get_course(
    course_id: int,
    token_data: TokenData = Depends(verify_token)
):
    """Get a course by ID"""
    try:
        return await forward_request("course", f"/api/courses/{course_id}", "GET")
    except NotFoundError:
        raise NotFoundError("Course", course_id)

@app.get("/gateway/courses/filter/")
async def filter_courses(
    department: Optional[str] = None,
    instructor: Optional[str] = None,
    token_data: TokenData = Depends(verify_token)
):
    """Filter courses"""
    query_params = []
    if department:
        query_params.append(f"department={department}")
    if instructor:
        query_params.append(f"instructor={instructor}")
    
    path = "/api/courses/filter/"
    if query_params:
        path += "?" + "&".join(query_params)
    
    return await forward_request("course", path, "GET")

@app.post("/gateway/courses")
async def create_course(
    course: CourseCreate,
    token_data: TokenData = Depends(verify_token)
):
    """Create a new course"""
    if not course.name or len(course.name.strip()) == 0:
        raise ValidationError("Course name cannot be empty", "name")
    if course.credits < 1 or course.credits > 6:
        raise ValidationError("Credits must be between 1 and 6", "credits")
    
    return await forward_request("course", "/api/courses", "POST", json=course.dict())

@app.put("/gateway/courses/{course_id}")
async def update_course(
    course_id: int, 
    course: CourseUpdate,
    token_data: TokenData = Depends(verify_token)
):
    """Update a course"""
    update_data = {k: v for k, v in course.dict().items() if v is not None}
    return await forward_request("course", f"/api/courses/{course_id}", "PUT", json=update_data)

@app.delete("/gateway/courses/{course_id}")
async def delete_course(
    course_id: int,
    token_data: TokenData = Depends(verify_token)
):
    """Delete a course"""
    if token_data.role != "admin":
        raise AuthorizationError("Admin access required for delete operations")
    return await forward_request("course", f"/api/courses/{course_id}", "DELETE")