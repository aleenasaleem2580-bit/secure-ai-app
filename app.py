import os
import sys
import joblib
from datetime import datetime

from flask import (Flask, render_template, redirect, url_for,
                   request, flash, abort, session)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (LoginManager, UserMixin, login_user,
                         logout_user, login_required, current_user)
from werkzeug.security import generate_password_hash, check_password_hash

from config import config
from utils.logger import setup_logger, log_event
from utils.security import (admin_required, validate_username,
                             validate_password, sanitize_input,
                             validate_prediction_input)

# ── App factory ──────────────────────────────────────────────────────────────
app = Flask(__name__)
app.config.from_object(config['default'])

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to continue.'
login_manager.login_message_category = 'warning'

logger = setup_logger(app.config['LOG_FILE'])


# ── Models ────────────────────────────────────────────────────────────────────
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(10), nullable=False, default='user')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    predictions = db.relationship('Prediction', backref='user', lazy=True)

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class Prediction(db.Model):
    __tablename__ = 'predictions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    age = db.Column(db.Float)
    income = db.Column(db.Float)
    loan_amount = db.Column(db.Float)
    credit_score = db.Column(db.Float)
    employment_years = db.Column(db.Float)
    result = db.Column(db.String(20))
    confidence = db.Column(db.Float)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    id = db.Column(db.Integer, primary_key=True)
    event_type = db.Column(db.String(50))
    username = db.Column(db.String(50))
    details = db.Column(db.String(500))
    ip_address = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ── ML model loader ───────────────────────────────────────────────────────────
model_bundle = None
shap_explainer = None

def load_model():
    global model_bundle, shap_explainer
    model_path = app.config['MODEL_PATH']
    if os.path.exists(model_path):
        try:
            model_bundle = joblib.load(model_path)
            from explainability.shap_explainer import SHAPExplainer
            shap_explainer = SHAPExplainer(model_bundle)
            app.logger.info("Model loaded successfully.")
        except Exception as e:
            app.logger.error(f"Failed to load model: {e}")
    else:
        app.logger.warning("model.pkl not found. Run: python models/train_model.py")


def _db_log(event_type: str, username: str, details: str):
    try:
        entry = AuditLog(
            event_type=event_type,
            username=username,
            details=details,
            ip_address=request.remote_addr
        )
        db.session.add(entry)
        db.session.commit()
        log_event(logger, event_type, username, details)
    except Exception:
        db.session.rollback()


# ── Auth routes ───────────────────────────────────────────────────────────────
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = sanitize_input(request.form.get('username', ''))
        password = request.form.get('password', '')
        confirm  = request.form.get('confirm_password', '')

        valid_u, msg_u = validate_username(username)
        if not valid_u:
            flash(msg_u, 'danger')
            return render_template('register.html')

        valid_p, msg_p = validate_password(password)
        if not valid_p:
            flash(msg_p, 'danger')
            return render_template('register.html')

        if password != confirm:
            flash('Passwords do not match.', 'danger')
            return render_template('register.html')

        if User.query.filter_by(username=username).first():
            flash('Username already taken.', 'danger')
            return render_template('register.html')

        try:
            user = User(username=username, role='user')
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            _db_log('REGISTER', username, 'New user registered')
            flash('Account created! Please log in.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            db.session.rollback()
            flash('Registration failed. Try again.', 'danger')

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = sanitize_input(request.form.get('username', ''))
        password = request.form.get('password', '')
        remember = bool(request.form.get('remember'))

        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user, remember=remember)
            _db_log('LOGIN_SUCCESS', username, f'IP={request.remote_addr}')
            flash(f'Welcome back, {username}!', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard'))
        else:
            _db_log('LOGIN_FAIL', username, f'IP={request.remote_addr}')
            flash('Invalid credentials.', 'danger')

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    _db_log('LOGOUT', current_user.username, 'User logged out')
    logout_user()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('login'))


# ── Dashboard ─────────────────────────────────────────────────────────────────
@app.route('/dashboard')
@login_required
def dashboard():
    total_users = User.query.count()
    total_predictions = Prediction.query.count()
    my_predictions = Prediction.query.filter_by(user_id=current_user.id).count()
    recent_logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(8).all()
    accuracy = model_bundle['accuracy'] if model_bundle else 'N/A'

    approved = Prediction.query.filter_by(result='Approved').count()
    denied   = Prediction.query.filter_by(result='Denied').count()

    return render_template('dashboard.html',
                           total_users=total_users,
                           total_predictions=total_predictions,
                           my_predictions=my_predictions,
                           recent_logs=recent_logs,
                           accuracy=accuracy,
                           approved=approved,
                           denied=denied)


# ── Predict ───────────────────────────────────────────────────────────────────
@app.route('/predict', methods=['GET', 'POST'])
@login_required
def predict():
    if model_bundle is None:
        flash('Model not loaded. Please train the model first.', 'warning')
        return render_template('predict.html', result=None)

    result = None
    explanation = None

    if request.method == 'POST':
        form_data = {
            'age':              request.form.get('age', ''),
            'income':           request.form.get('income', ''),
            'loan_amount':      request.form.get('loan_amount', ''),
            'credit_score':     request.form.get('credit_score', ''),
            'employment_years': request.form.get('employment_years', '')
        }

        valid, msg = validate_prediction_input(form_data)
        if not valid:
            flash(msg, 'danger')
            return render_template('predict.html', result=None)

        try:
            input_dict = {k: float(v) for k, v in form_data.items()}
            import pandas as pd
            df = pd.DataFrame([input_dict], columns=model_bundle['feature_names'])
            pipeline = model_bundle['pipeline']
            pred = pipeline.predict(df)[0]
            proba = pipeline.predict_proba(df)[0]
            confidence = round(float(max(proba)) * 100, 2)
            label = 'Approved' if pred == 1 else 'Denied'

            # Save to DB
            p = Prediction(
                user_id=current_user.id,
                age=input_dict['age'],
                income=input_dict['income'],
                loan_amount=input_dict['loan_amount'],
                credit_score=input_dict['credit_score'],
                employment_years=input_dict['employment_years'],
                result=label,
                confidence=confidence
            )
            db.session.add(p)
            db.session.commit()

            # SHAP explanation
            if shap_explainer:
                explanation = shap_explainer.explain(input_dict)

            _db_log('PREDICTION', current_user.username,
                    f'result={label} confidence={confidence}%')

            result = {'label': label, 'confidence': confidence, 'input': input_dict}
        except Exception as e:
            db.session.rollback()
            flash(f'Prediction error: {str(e)}', 'danger')

    return render_template('predict.html', result=result, explanation=explanation)


# ── Admin ─────────────────────────────────────────────────────────────────────
@app.route('/admin')
@login_required
@admin_required
def admin():
    users = User.query.order_by(User.created_at.desc()).all()
    logs  = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(50).all()
    preds = Prediction.query.order_by(Prediction.created_at.desc()).limit(50).all()
    _db_log('ADMIN_ACCESS', current_user.username, 'Admin panel accessed')
    return render_template('admin.html', users=users, logs=logs, predictions=preds)


@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash('Cannot delete yourself.', 'danger')
        return redirect(url_for('admin'))
    try:
        Prediction.query.filter_by(user_id=user.id).delete()
        db.session.delete(user)
        db.session.commit()
        _db_log('ADMIN_DELETE_USER', current_user.username, f'Deleted user={user.username}')
        flash(f'User {user.username} deleted.', 'success')
    except Exception:
        db.session.rollback()
        flash('Delete failed.', 'danger')
    return redirect(url_for('admin'))


# ── Error handlers ────────────────────────────────────────────────────────────
@app.errorhandler(403)
def forbidden(e):
    return render_template('error.html', code=403,
                           message='Access Forbidden',
                           description='You do not have permission to view this page.'), 403


@app.errorhandler(404)
def not_found(e):
    return render_template('error.html', code=404,
                           message='Page Not Found',
                           description='The page you requested could not be found.'), 404


@app.errorhandler(500)
def server_error(e):
    return render_template('error.html', code=500,
                           message='Internal Server Error',
                           description='Something went wrong on our end. Please try again.'), 500


# ── Startup ───────────────────────────────────────────────────────────────────
def create_app():
    with app.app_context():
        db.create_all()
        # Seed admin if not present
        if not User.query.filter_by(username='admin').first():
            admin_user = User(username='admin', role='admin')
            admin_user.set_password('Admin@1234')
            db.session.add(admin_user)
            db.session.commit()
            print("[+] Default admin created: admin / Admin@1234")
    load_model()


if __name__ == '__main__':
    create_app()
    app.run(debug=True, host='0.0.0.0', port=5000)
