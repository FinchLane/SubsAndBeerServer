from flask import Flask

from config import Config
from extensions import db, jwt
from routes import main as main_blueprint

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
jwt.init_app(app)

with app.app_context():
    db.create_all()

app.register_blueprint(main_blueprint)

if __name__ == '__main__':
    app.run(debug=False, host='192.168.1.142', port=8080)