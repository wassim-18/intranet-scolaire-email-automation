from flask import Blueprint, render_template, request, redirect, session

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET','POST'])
def login():

    if request.method == 'POST':

        if request.form['user'] == 'admin' and request.form['pass'] == 'admin':

            session['user'] = 'admin'
            return redirect('/dashboard')

    return render_template('login.html')
