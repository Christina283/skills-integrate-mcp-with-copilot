# Mergington High School Activities API

A super simple FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- Sign in with student, faculty, or administrator access
- Sign up for activities as a student or manage registrations as staff

## Getting Started

1. From the repository root, install the dependencies:

   ```
   pip install -r requirements.txt
   ```

2. Configure authentication before signing in. The application reads users from
   the `SCHOOL_USERS_JSON` environment variable and signs access tokens with
   `JWT_SECRET_KEY`. Generate a password hash for each account with:

   ```
   python -m src.auth
   ```

   Set `SCHOOL_USERS_JSON` to a JSON array containing `username`,
   `password_hash`, and `role` (`student`, `faculty`, or `administrator`).
   Student usernames should be their school email addresses. For example:

   ```json
   [
     {
       "username": "student@mergington.edu",
       "password_hash": "pbkdf2_sha256$310000$<salt>$<digest>",
       "role": "student"
     },
     {
       "username": "teacher@mergington.edu",
       "password_hash": "pbkdf2_sha256$310000$<salt>$<digest>",
       "role": "faculty"
     }
   ]
   ```

   Set `JWT_SECRET_KEY` to a private random value of at least 32 bytes. Keep
   both settings in your environment or secret manager; do not commit them.
   The application returns an error rather than accepting logins if
   authentication is not configured.

3. Run the application from the repository root:

   ```
   uvicorn src.app:app --reload
   ```

4. Open your browser and go to:
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

## API Endpoints

| Method | Endpoint                                                          | Description                                                         |
| ------ | ----------------------------------------------------------------- | ------------------------------------------------------------------- |
| GET    | `/activities`                                                     | Get all activities with their details and current participant count |
| POST   | `/auth/login`                                                      | Exchange a username and password for a bearer token                 |
| GET    | `/auth/me`                                                         | Get the authenticated user's username and role                      |
| GET    | `/dashboard`                                                       | Get role-specific dashboard details                                 |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Sign up (requires authentication; students can sign up themselves)  |
| DELETE | `/activities/{activity_name}/unregister?email=student@mergington.edu` | Unregister (faculty or administrator only)                       |

Access tokens expire after one hour. Students can only register their own
account. Faculty and administrators can register students; only faculty and
administrators can unregister participants.

## Data Model

The application uses a simple data model with meaningful identifiers:

1. **Activities** - Uses activity name as identifier:

   - Description
   - Schedule
   - Maximum number of participants allowed
   - List of student emails who are signed up

2. **Students** - Uses email as identifier:
   - Name
   - Grade level

All data is stored in memory, which means data will be reset when the server restarts.
