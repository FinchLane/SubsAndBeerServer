import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    SQLALCHEMY_DATABASE_URI = 'mysql+mysqlconnector://-'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_SECRET_KEY = 'dfgrregfsdefcxvqrfds'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=720)
    JWT_BLACKLIST_ENABLED = True
    PROFILE_IMG_DIR = os.path.join(BASE_DIR, 'images', 'profile')