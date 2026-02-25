from data_service import CourseMockDataService

class CourseService:
    def __init__(self):
        self.data_service = CourseMockDataService()

    def get_all(self):
        """Get all courses"""
        return self.data_service.get_all_courses()

    def get_by_id(self, course_id: int):
        """Get course by ID"""
        return self.data_service.get_course_by_id(course_id)

    def create(self, course_data):
        """Create a new course"""
        return self.data_service.add_course(course_data)

    def update(self, course_id: int, course_data):
        """Update a course"""
        return self.data_service.update_course(course_id, course_data)

    def delete(self, course_id: int):
        """Delete a course"""
        return self.data_service.delete_course(course_id)
    
    def get_by_department(self, department: str):
        """Get courses by department"""
        return self.data_service.get_courses_by_department(department)
    
    def get_by_instructor(self, instructor: str):
        """Get courses by instructor"""
        return self.data_service.get_courses_by_instructor(instructor)