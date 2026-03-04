from flask_login import LoginManager
from flask import abort

login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'warning'


def init_login_manager(app):
    login_manager.init_app(app)

    from app import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
