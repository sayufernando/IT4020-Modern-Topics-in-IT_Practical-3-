from fastapi import FastAPI, HTTPException, status, Query
from models import Course, CourseCreate, CourseUpdate
from service import CourseService
from typing import List, Optional

app = FastAPI(
    title="Course Microservice", 
    version="1.0.0",
    description="Microservice for managing course information"
)

# Initialize service
course_service = CourseService()

@app.get("/")
def read_root():
    return {
        "message": "Course Microservice is running",
        "endpoints": {
            "GET /api/courses": "Get all courses",
            "GET /api/courses/{id}": "Get course by ID",
            "GET /api/courses/filter": "Filter courses by department or instructor",
            "POST /api/courses": "Create new course",
            "PUT /api/courses/{id}": "Update course",
            "DELETE /api/courses/{id}": "Delete course"
        }
    }

@app.get("/api/courses", response_model=List[Course])
def get_all_courses():
    """Get all courses"""
    return course_service.get_all()

@app.get("/api/courses/{course_id}", response_model=Course)
def get_course(course_id: int):
    """Get a course by ID"""
    course = course_service.get_by_id(course_id)
    if not course:
        raise HTTPException(
            status_code=404, 
            detail=f"Course with ID {course_id} not found"
        )
    return course

@app.get("/api/courses/filter/", response_model=List[Course])
def filter_courses(
    department: Optional[str] = Query(None, description="Filter by department"),
    instructor: Optional[str] = Query(None, description="Filter by instructor")
):
    """Filter courses by department or instructor"""
    if department:
        return course_service.get_by_department(department)
    elif instructor:
        return course_service.get_by_instructor(instructor)
    else:
        return course_service.get_all()

@app.post("/api/courses", response_model=Course, status_code=status.HTTP_201_CREATED)
def create_course(course: CourseCreate):
    """Create a new course"""
    return course_service.create(course)

@app.put("/api/courses/{course_id}", response_model=Course)
def update_course(course_id: int, course: CourseUpdate):
    """Update a course"""
    updated_course = course_service.update(course_id, course)
    if not updated_course:
        raise HTTPException(
            status_code=404, 
            detail=f"Course with ID {course_id} not found"
        )
    return updated_course

@app.delete("/api/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(course_id: int):
    """Delete a course"""
    success = course_service.delete(course_id)
    if not success:
        raise HTTPException(
            status_code=404, 
            detail=f"Course with ID {course_id} not found"
        )
    return None