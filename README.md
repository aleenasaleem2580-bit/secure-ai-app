# SecureAI — Mini Secure Responsible and Explainable AI Web Application

A production-style Flask web application featuring role-based authentication, an ML prediction system, SHAP explainability, audit logging, and a modern dark UI.

---

## Tech Stack
- **Backend**: Python 3.10, Flask, Flask-Login, Flask-SQLAlchemy, SQLite
- **AI/ML**: Scikit-learn (RandomForest), SHAP, Joblib
- **Frontend**: Bootstrap 5, Jinja2, Vanilla JS

---

## Quick Start

### 1. Create and activate a virtual environment
```bash
python -m venv venv
source venv/bin/activate        # macOS/Linux
venv\Scripts\activate           # Windows
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Train the ML model
```bash
python models/train_model.py
```

### 4. Run the application
```bash
python app.py
```

Visit: http://localhost:5000

---

## Default Credentials
| Role  | Username | Password    |
|-------|----------|-------------|
| Admin | admin    | Admin@1234  |

Register new user accounts via `/register`.

---

## Features
- User registration and secure login (Werkzeug password hashing)
- Role-based access control (Admin / User)
- AI loan approval prediction (RandomForest)
- SHAP feature importance waterfall chart
- Dashboard with live stats and recent activity
- Admin panel: user management, audit logs, prediction history
- Full audit logging to `logs/audit.log` and SQLite
- Custom 403 / 404 / 500 error pages
- CSRF-safe forms, SQL injection prevention via ORM

---

## Project Structure
```
secure-ai-cloud-app/
├── app.py                  # Main Flask application
├── config.py               # Configuration classes
├── requirements.txt
├── README.md
├── models/
│   ├── train_model.py      # Model training script
│   └── model.pkl           # Trained model (after training)
├── explainability/
│   └── shap_explainer.py   # SHAP wrapper
├── database/
│   └── app.db              # SQLite database (auto-created)
├── templates/              # Jinja2 HTML templates
├── static/                 # CSS, JS, images
├── logs/
│   └── audit.log           # Audit log file
└── utils/
    ├── auth.py
    ├── security.py
    └── logger.py
```
