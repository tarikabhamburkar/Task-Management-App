
# TaskFlow - Task Management Application

TaskFlow is a web-based Task Management Application developed using Python and Flask. It helps users organize, manage, and track their daily tasks efficiently.

## Features

- User Registration and Login
- Secure Password Hashing
- Add New Tasks
- Edit and Delete Tasks
- Mark Tasks as Completed
- Set Task Priorities (Low, Medium, High)
- Set Due Dates
- Search Tasks
- Filter Tasks by Status
- Sort Tasks
- Dashboard with Task Statistics
- Task Completion Progress
- Task Analytics Chart
- Upcoming and Overdue Task Alerts
- SQLite Database Integration

## Technologies Used

**Frontend:**
- HTML
- CSS

**Backend:**
- Python
- Flask

**Database:**
- SQLite

## Project Structure

```text
Task-Management-App/
│
├── app.py
├── tasks.db
├── README.md
│
├── static/
│   └── style.css
│
├── templates/
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   └── edit_task.html
│
└── venv/
```

## How to Run the Project

1. Clone or download this repository.
2. Open the project folder in VS Code.
3. Create and activate a virtual environment.
4. Install Flask:

```bash
pip install flask
```

5. Run the application:

```bash
python3 app.py
```

6. Open your browser and visit:

```text
http://127.0.0.1:5000/
```

## Database

The application uses SQLite to store user accounts and task information.

## Developed By

**Tarika Bhamburkar**

Engineering Student | Python Developer
