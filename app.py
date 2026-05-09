from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max file size

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'admin_login'

# Allowed file extensions for uploads
ALLOWED_EXTENSIONS = {'exe', 'zip', 'rar', '7z', 'dmg', 'pkg', 'deb', 'rpm'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Database Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)

class News(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Version(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    version_number = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=False)
    release_date = db.Column(db.DateTime, default=datetime.utcnow)
    filename = db.Column(db.String(200), nullable=False)
    file_size = db.Column(db.String(50))

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Routes
@app.route('/')
def index():
    latest_news = News.query.order_by(News.created_at.desc()).limit(3).all()
    latest_version = Version.query.order_by(Version.release_date.desc()).first()
    return render_template('index.html', news=latest_news, version=latest_version)

@app.route('/news')
def news_page():
    all_news = News.query.order_by(News.created_at.desc()).all()
    return render_template('news.html', news=all_news)

@app.route('/versions')
def versions_page():
    all_versions = Version.query.order_by(Version.release_date.desc()).all()
    return render_template('versions.html', versions=all_versions)

@app.route('/download/<int:version_id>')
def download_version(version_id):
    version = Version.query.get_or_404(version_id)
    return send_from_directory(app.config['UPLOAD_FOLDER'], version.filename, as_attachment=True)

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if current_user.is_authenticated:
        return redirect(url_for('admin_dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('admin_dashboard'))
        flash('Неверное имя пользователя или пароль', 'error')
    
    return render_template('admin_login.html')

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    news_items = News.query.order_by(News.created_at.desc()).all()
    versions = Version.query.order_by(Version.release_date.desc()).all()
    return render_template('admin_dashboard.html', news=news_items, versions=versions)

@app.route('/admin/add_news', methods=['POST'])
@login_required
def add_news():
    title = request.form.get('title')
    content = request.form.get('content')
    
    if title and content:
        news = News(title=title, content=content)
        db.session.add(news)
        db.session.commit()
        flash('Новость успешно добавлена!', 'success')
    else:
        flash('Заполните все поля', 'error')
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete_news/<int:news_id>')
@login_required
def delete_news(news_id):
    news = News.query.get_or_404(news_id)
    db.session.delete(news)
    db.session.commit()
    flash('Новость удалена', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/add_version', methods=['POST'])
@login_required
def add_version():
    version_number = request.form.get('version_number')
    description = request.form.get('description')
    
    if 'file' not in request.files:
        flash('Файл не загружен', 'error')
        return redirect(url_for('admin_dashboard'))
    
    file = request.files['file']
    
    if file.filename == '':
        flash('Файл не выбран', 'error')
        return redirect(url_for('admin_dashboard'))
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        # Add timestamp to avoid overwriting
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
        filename = timestamp + filename
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(file_path)
        
        file_size = os.path.getsize(file_path)
        file_size_mb = round(file_size / (1024 * 1024), 2)
        
        version = Version(
            version_number=version_number,
            description=description,
            filename=filename,
            file_size=f"{file_size_mb} MB"
        )
        db.session.add(version)
        db.session.commit()
        flash('Версия успешно добавлена!', 'success')
    else:
        flash('Недопустимый тип файла', 'error')
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete_version/<int:version_id>')
@login_required
def delete_version(version_id):
    version = Version.query.get_or_404(version_id)
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], version.filename)
    
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
    except Exception as e:
        print(f"Error deleting file: {e}")
    
    db.session.delete(version)
    db.session.commit()
    flash('Версия удалена', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/logout')
@login_required
def admin_logout():
    logout_user()
    return redirect(url_for('index'))

# Initialize database and create admin user
def init_db():
    with app.app_context():
        db.create_all()
        # Create default admin user if not exists
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                password_hash=generate_password_hash('admin123')
            )
            db.session.add(admin)
            db.session.commit()
            print("Admin user created: username='admin', password='admin123'")

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
