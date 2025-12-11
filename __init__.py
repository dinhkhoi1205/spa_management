from os import name
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from urllib.parse import quote

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:%s@localhost:3306/spadb' % quote('Admin@123')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = True
app.config['PAGE_SIZE'] = 3
app.config['SECRET_KEY'] = 'thisisasecretkey'
db = SQLAlchemy(app)

# Admin will be initialized in admin.py with custom index view