"""
CodeCraftHub - A simple REST API for tracking courses you want to learn.

Data is stored in a JSON file (courses.json), so no database is needed.
Run with:  python app.py
Then visit: http://127.0.0.1:5000/api/courses
"""

import json
import os
from datetime import datetime

from flask import Flask, jsonify, request

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Store the JSON file next to this script, no matter where you run it from
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "courses.json")

# The only status values we accept
VALID_STATUSES = ["Not Started", "In Progress", "Completed"]

# Fields the client must send when creating a course
REQUIRED_FIELDS = ["name", "description", "target_date", "status"]


# ---------------------------------------------------------------------------
# Custom exception for storage problems
# ---------------------------------------------------------------------------

class StorageError(Exception):
    """Raised when we can't read from or write to the JSON file."""
    pass


# ---------------------------------------------------------------------------
# File storage helpers
# ---------------------------------------------------------------------------

def initialize_data_file():
    """Create an empty courses.json file if it doesn't exist yet."""
    if not os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "w") as f:
                json.dump([], f)  # Start with an empty list of courses
        except OSError as e:
            raise StorageError(f"Could not create data file: {e}")


def load_courses():
    """
    Read all courses from the JSON file.
    Returns a list of course dictionaries.
    """
    # Make sure the file exists (handles the file being deleted while running)
    initialize_data_file()

    try:
        with open(DATA_FILE, "r") as f:
            content = f.read().strip()
            if not content:  # Empty file -> no courses yet
                return []
            return json.loads(content)
    except json.JSONDecodeError:
        raise StorageError("courses.json contains invalid JSON.")
    except OSError as e:
        raise StorageError(f"Could not read data file: {e}")


def save_courses(courses):
    """Write the full list of courses back to the JSON file."""
    try:
        with open(DATA_FILE, "w") as f:
            json.dump(courses, f, indent=2)  # indent=2 makes the file readable
    except OSError as e:
        raise StorageError(f"Could not write data file: {e}")


def get_next_id(courses):
    """
    Generate the next course ID.
    IDs start at 1. We use max()+1 instead of len()+1 so that IDs are never
    reused after a course is deleted.
    """
    if not courses:
        return 1
    return max(course["id"] for course in courses) + 1


def validate_course_payload(data, require_all_fields=False):
    """Return a validation error, or None when the payload is valid."""
    if not isinstance(data, dict):
        return "Request body must be a JSON object."

    unknown_fields = set(data) - set(REQUIRED_FIELDS)
    if unknown_fields:
        return f"Unknown field(s): {', '.join(sorted(unknown_fields))}."

    if require_all_fields:
        missing_fields = [field for field in REQUIRED_FIELDS if field not in data]
        if missing_fields:
            return f"Missing required field(s): {', '.join(missing_fields)}."
    elif not data:
        return "At least one course field must be provided."

    for field in ("name", "description"):
        if field in data and (
            not isinstance(data[field], str) or not data[field].strip()
        ):
            return f"'{field}' must be a non-empty string."

    if "target_date" in data:
        if not isinstance(data["target_date"], str):
            return "'target_date' must use the YYYY-MM-DD format."
        try:
            parsed_date = datetime.strptime(data["target_date"], "%Y-%m-%d")
        except ValueError:
            return "'target_date' must use the YYYY-MM-DD format."
        if parsed_date.strftime("%Y-%m-%d") != data["target_date"]:
            return "'target_date' must use the YYYY-MM-DD format."

    if "status" in data and data["status"] not in VALID_STATUSES:
        return f"'status' must be one of: {', '.join(VALID_STATUSES)}."

    return None


@app.errorhandler(StorageError)
def handle_storage_error(error):
    return jsonify({"error": str(error)}), 500


@app.route("/api/courses", methods=["POST"])
def add_course():
    data = request.get_json(silent=True)
    error = validate_course_payload(data, require_all_fields=True)
    if error:
        return jsonify({"error": error}), 400

    courses = load_courses()
    course = {"id": get_next_id(courses), **data}
    courses.append(course)
    save_courses(courses)
    return jsonify(course), 201


@app.route("/api/courses", methods=["GET"])
def get_courses():
    return jsonify(load_courses())


@app.route("/api/courses/stats", methods=["GET"])
def get_course_stats():
    courses = load_courses()
    courses_by_status = {status: 0 for status in VALID_STATUSES}
    for course in courses:
        status = course.get("status")
        if status in courses_by_status:
            courses_by_status[status] += 1

    return jsonify({
        "total_courses": len(courses),
        "courses_by_status": courses_by_status,
    })


@app.route("/api/courses/<int:course_id>", methods=["GET"])
def get_course(course_id):
    courses = load_courses()
    course = next((item for item in courses if item.get("id") == course_id), None)
    if course is None:
        return jsonify({"error": "Course not found."}), 404
    return jsonify(course)


@app.route("/api/courses/<int:course_id>", methods=["PUT"])
def update_course(course_id):
    data = request.get_json(silent=True)
    error = validate_course_payload(data)
    if error:
        return jsonify({"error": error}), 400

    courses = load_courses()
    course = next((item for item in courses if item.get("id") == course_id), None)
    if course is None:
        return jsonify({"error": "Course not found."}), 404

    course.update(data)
    save_courses(courses)
    return jsonify(course)


@app.route("/api/courses/<int:course_id>", methods=["DELETE"])
def delete_course(course_id):
    courses = load_courses()
    course = next((item for item in courses if item.get("id") == course_id), None)
    if course is None:
        return jsonify({"error": "Course not found."}), 404

    courses.remove(course)
    save_courses(courses)
    return jsonify({"message": "Course deleted successfully."})


if __name__ == "__main__":
    print("CodeCraftHub API is starting...")
    print(f"Data will be stored in: {DATA_FILE}")
    print("API will be available at: http://localhost:5000")
    app.run(host="127.0.0.1", port=5000)


# ---------------------------------------------------------------------------