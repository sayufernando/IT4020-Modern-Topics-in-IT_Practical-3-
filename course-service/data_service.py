from models import Course

class CourseMockDataService:
    def __init__(self):
        self.courses = [
            Course(
                id=1, 
                name="Python Programming", 
                code="CS101", 
                credits=3, 
                instructor="Dr. Smith",
                department="Computer Science"
            ),
            Course(
                id=2, 
                name="Database Systems", 
                code="CS201", 
                credits=4, 
                instructor="Prof. Johnson",
                department="Information Technology"
            ),
            Course(
                id=3, 
                name="Web Development", 
                code="CS301", 
                credits=3, 
                instructor="Dr. Williams",
                department="Software Engineering"
            ),
            Course(
                id=4, 
                name="Data Structures", 
                code="CS202", 
                credits=4, 
                instructor="Dr. Brown",
                department="Computer Science"
            ),
            Course(
                id=5, 
                name="Network Security", 
                code="CS401", 
                credits=3, 
                instructor="Prof. Davis",
                department="Cybersecurity"
            ),
        ]
        self.next_id = 6

    def get_all_courses(self):
        """Return all courses"""
        return self.courses

    def get_course_by_id(self, course_id: int):
        """Find course by ID"""
        return next((c for c in self.courses if c.id == course_id), None)

    def add_course(self, course_data):
        """Add a new course"""
        new_course = Course(id=self.next_id, **course_data.dict())
        self.courses.append(new_course)
        self.next_id += 1
        return new_course

    def update_course(self, course_id: int, course_data):
        """Update an existing course"""
        course = self.get_course_by_id(course_id)
        if course:
            update_data = course_data.dict(exclude_unset=True)
            for key, value in update_data.items():
                setattr(course, key, value)
            return course
        return None

    def delete_course(self, course_id: int):
        """Delete a course"""
        course = self.get_course_by_id(course_id)
        if course:
            self.courses.remove(course)
            return True
        return False
        
    def get_courses_by_department(self, department: str):
        """Get courses filtered by department"""
        return [c for c in self.courses if c.department.lower() == department.lower()]
    
    def get_courses_by_instructor(self, instructor: str):
        """Get courses filtered by instructor"""
        return [c for c in self.courses if instructor.lower() in c.instructor.lower()]