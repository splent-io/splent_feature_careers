from flask_wtf import FlaskForm
from wtforms import SubmitField


class SplentFeatureCareersForm(FlaskForm):
    submit = SubmitField("Save splent_feature_careers")
