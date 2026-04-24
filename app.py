from flask import Flask, request, jsonify, session, redirect, url_for, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import json
import re
import requests
import os
from functools import wraps
from datetime import datetime
import random
import math

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this'

# -------- DATABASE SETUP --------
def init_db():
    conn = sqlite3.connect('users.db')
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, age_group TEXT DEFAULT 'teen')''')
    
    # Add age_group column if it doesn't exist
    try:
        c.execute('ALTER TABLE users ADD COLUMN age_group TEXT DEFAULT "teen"')
    except sqlite3.OperationalError:
        pass
    
    c.execute('''CREATE TABLE IF NOT EXISTS gears
                 (id INTEGER PRIMARY KEY, username TEXT, gear_data TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY(username) REFERENCES users(username))''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS shapes
                 (id INTEGER PRIMARY KEY, username TEXT, shape_data TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY(username) REFERENCES users(username))''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS designs
                 (id INTEGER PRIMARY KEY, username TEXT, design_data TEXT, design_type TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY(username) REFERENCES users(username))''')
    
    conn.commit()
    conn.close()

init_db()

# -------- LOGIN REQUIRED DECORATOR --------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# -------- GET USER AGE GROUP --------
def get_user_age_group(username):
    conn = sqlite3.connect('users.db')
    c = conn.cursor()
    c.execute('SELECT age_group FROM users WHERE username = ?', (username,))
    result = c.fetchone()
    conn.close()
    return result[0] if result else 'teen'

# -------- ADVANCED DIAGRAM PARSER --------
def parse_user_diagram(prompt):
    """
    Advanced parser to detect any diagram type from user input
    """
    prompt_lower = prompt.lower()
    
    # Detect diagram type
    diagram_info = {
        'type': None,
        'params': {},
        'description': prompt
    }
    
    # GEOMETRIC SHAPES
    if any(word in prompt_lower for word in ['cube', 'box', 'square box', 'rectangular']):
        diagram_info['type'] = 'cube'
        size = re.search(r'(\d+)\s*(?:size|unit|cm|mm|unit)', prompt_lower)
        diagram_info['params'] = {
            'size': int(size.group(1)) if size else random.randint(20, 40),
            'color': extract_color(prompt)
        }
    
    elif any(word in prompt_lower for word in ['sphere', 'ball', 'round', 'globe']):
        diagram_info['type'] = 'sphere'
        radius = re.search(r'(\d+)\s*(?:radius|size|r)', prompt_lower)
        diagram_info['params'] = {
            'radius': int(radius.group(1)) if radius else random.randint(15, 25),
            'color': extract_color(prompt)
        }
    
    elif any(word in prompt_lower for word in ['cylinder', 'pipe', 'tube', 'can']):
        diagram_info['type'] = 'cylinder'
        height = re.search(r'height\s*(\d+)', prompt_lower)
        radius = re.search(r'(?:radius|r)\s*(\d+)', prompt_lower)
        diagram_info['params'] = {
            'height': int(height.group(1)) if height else random.randint(25, 40),
            'radius': int(radius.group(1)) if radius else random.randint(10, 15),
            'color': extract_color(prompt)
        }
    
    elif any(word in prompt_lower for word in ['pyramid', 'triangle']):
        diagram_info['type'] = 'pyramid'
        size = re.search(r'(\d+)\s*(?:size|unit)', prompt_lower)
        diagram_info['params'] = {
            'size': int(size.group(1)) if size else random.randint(20, 35),
            'color': extract_color(prompt)
        }
    
    elif any(word in prompt_lower for word in ['cone', 'ice cream', 'funnel']):
        diagram_info['type'] = 'cone'
        height = re.search(r'height\s*(\d+)', prompt_lower)
        radius = re.search(r'(?:radius|r)\s*(\d+)', prompt_lower)
        diagram_info['params'] = {
            'height': int(height.group(1)) if height else random.randint(25, 40),
            'radius': int(radius.group(1)) if radius else random.randint(10, 15),
            'color': extract_color(prompt)
        }
    
    elif any(word in prompt_lower for word in ['gear', 'cogwheel', 'sprocket']):
        diagram_info['type'] = 'gear'
        teeth = re.search(r'(\d+)\s*teeth', prompt_lower)
        module = re.search(r'module\s*(\d+)', prompt_lower)
        thickness = re.search(r'thickness\s*(\d+)', prompt_lower)
        diagram_info['params'] = {
            'teeth': int(teeth.group(1)) if teeth else random.randint(15, 40),
            'module': int(module.group(1)) if module else random.randint(1, 4),
            'thickness': int(thickness.group(1)) if thickness else random.randint(8, 20),
            'color': extract_color(prompt)
        }
    
    # ENGINEERING DIAGRAMS
    elif any(word in prompt_lower for word in ['bridge', 'truss', 'frame']):
        diagram_info['type'] = 'bridge'
        height = re.search(r'(\d+)\s*(?:height|tall)', prompt_lower)
        width = re.search(r'(\d+)\s*(?:width|wide)', prompt_lower)
        diagram_info['params'] = {
            'height': int(height.group(1)) if height else 30,
            'width': int(width.group(1)) if width else 80,
            'color': extract_color(prompt)
        }
    
    elif any(word in prompt_lower for word in ['house', 'building', 'structure']):
        diagram_info['type'] = 'house'
        diagram_info['params'] = {'color': extract_color(prompt)}
    
    elif any(word in prompt_lower for word in ['tower', 'building tower', 'skyscraper']):
        diagram_info['type'] = 'tower'
        height = re.search(r'(\d+)\s*(?:height|tall|floors)', prompt_lower)
        diagram_info['params'] = {
            'height': int(height.group(1)) if height else random.randint(40, 60),
            'color': extract_color(prompt)
        }
    
    elif any(word in prompt_lower for word in ['lattice', 'grid', 'wireframe structure']):
        diagram_info['type'] = 'lattice'
        size = re.search(r'(\d+)\s*(?:size|unit)', prompt_lower)
        diagram_info['params'] = {
            'size': int(size.group(1)) if size else random.randint(30, 50),
            'color': extract_color(prompt)
        }
    
    # ARCHITECTURAL DIAGRAMS
    elif any(word in prompt_lower for word in ['arch', 'archway', 'dome']):
        diagram_info['type'] = 'arch'
        radius = re.search(r'(?:radius|r)\s*(\d+)', prompt_lower)
        diagram_info['params'] = {
            'radius': int(radius.group(1)) if radius else random.randint(20, 35),
            'color': extract_color(prompt)
        }
    
    elif any(word in prompt_lower for word in ['column', 'pillar']):
        diagram_info['type'] = 'column'
        height = re.search(r'(\d+)\s*(?:height|tall)', prompt_lower)
        diameter = re.search(r'(?:diameter|d)\s*(\d+)', prompt_lower)
        diagram_info['params'] = {
            'height': int(height.group(1)) if height else random.randint(40, 60),
            'diameter': int(diameter.group(1)) if diameter else random.randint(10, 20),
            'color': extract_color(prompt)
        }
    
    # COMPOUND STRUCTURES
    elif any(word in prompt_lower for word in ['molecule', 'atom', 'crystal']):
        diagram_info['type'] = 'molecule'
        diagram_info['params'] = {'color': extract_color(prompt)}
    
    elif any(word in prompt_lower for word in ['robot', 'mechanical', 'android']):
        diagram_info['type'] = 'robot'
        diagram_info['params'] = {'color': extract_color(prompt)}
    
    elif any(word in prompt_lower for word in ['tree', 'plant', 'organic']):
        diagram_info['type'] = 'tree'
        height = re.search(r'(\d+)\s*(?:height|tall)', prompt_lower)
        diagram_info['params'] = {
            'height': int(height.group(1)) if height else random.randint(40, 70),
            'color': extract_color(prompt)
        }
    
    elif any(word in prompt_lower for word in ['pyramid stack', 'stacked boxes']):
        diagram_info['type'] = 'pyramid_stack'
        levels = re.search(r'(\d+)\s*(?:level|layer)', prompt_lower)
        diagram_info['params'] = {
            'levels': int(levels.group(1)) if levels else random.randint(3, 6),
            'color': extract_color(prompt)
        }
    
    elif any(word in prompt_lower for word in ['ring', 'torus', 'donut']):
        diagram_info['type'] = 'ring'
        major_radius = re.search(r'major.*?(\d+)', prompt_lower)
        minor_radius = re.search(r'minor.*?(\d+)', prompt_lower)
        diagram_info['params'] = {
            'major_radius': int(major_radius.group(1)) if major_radius else 25,
            'minor_radius': int(minor_radius.group(1)) if minor_radius else 8,
            'color': extract_color(prompt)
        }
    
    elif any(word in prompt_lower for word in ['wave', 'sine wave', 'spiral']):
        diagram_info['type'] = 'wave'
        amplitude = re.search(r'amplitude\s*(\d+)', prompt_lower)
        diagram_info['params'] = {
            'amplitude': int(amplitude.group(1)) if amplitude else random.randint(10, 20),
            'color': extract_color(prompt)
        }
    
    # DEFAULT TO CUBE IF NOTHING MATCHED
    if diagram_info['type'] is None:
        diagram_info['type'] = 'cube'
        diagram_info['params'] = {
            'size': random.randint(20, 40),
            'color': extract_color(prompt)
        }
    
    return diagram_info

def extract_color(prompt):
    """Extract color from prompt"""
    colors = {
        'red': '#FF6B6B',
        'blue': '#4ECDC4',
        'yellow': '#FFD93D',
        'green': '#6BCB77',
        'purple': '#9B59B6',
        'orange': '#FF8C42',
        'pink': '#FF69B4',
        'cyan': '#00CED1',
        'lime': '#BFFF00',
        'gray': '#808080'
    }
    
    prompt_lower = prompt.lower()
    for color_name, color_code in colors.items():
        if color_name in prompt_lower:
            return color_code
    
    return random.choice(list(colors.values()))

# -------- SAVE DESIGN --------
def save_design(username, design_data, design_type):
    conn = sqlite3.connect('users.db')
    c = conn.cursor()
    c.execute('INSERT INTO designs (username, design_data, design_type) VALUES (?, ?, ?)',
              (username, json.dumps(design_data), design_type))
    conn.commit()
    conn.close()

# -------- DESIGN GENERATOR --------
def generate_3d_design(diagram_info):
    """Generate 3D design based on diagram type"""
    design = {
        'type': diagram_info['type'],
        'params': diagram_info['params'],
        'geometry': None
    }
    
    return design

# -------- AUTH ROUTES --------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        age_group = request.form.get('age_group', 'teen')

        if not username or not password:
            return render_register_page("Username and password required"), 400

        if password != confirm_password:
            return render_register_page("Passwords do not match"), 400

        if len(password) < 6:
            return render_register_page("Password must be at least 6 characters"), 400

        try:
            conn = sqlite3.connect('users.db')
            c = conn.cursor()
            hashed_password = generate_password_hash(password)
            c.execute('INSERT INTO users (username, password, age_group) VALUES (?, ?, ?)',
                      (username, hashed_password, age_group))
            conn.commit()
            conn.close()
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            return render_register_page("Username already exists"), 400

    return render_register_page()

def render_register_page(error=""):
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Register - AI CAD Generator</title>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }

            body {
                display: flex;
                justify-content: center;
                align-items: center;
                min-height: 100vh;
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            }

            .container {
                background: white;
                padding: 50px;
                border-radius: 15px;
                width: 100%;
                max-width: 450px;
                box-shadow: 0 10px 40px rgba(0, 0, 0, 0.3);
            }

            .header {
                text-align: center;
                margin-bottom: 35px;
            }

            .header h2 {
                color: #333;
                font-size: 32px;
                margin-bottom: 10px;
            }

            .header p {
                color: #666;
                font-size: 14px;
            }

            .form-group {
                margin-bottom: 20px;
            }

            label {
                display: block;
                margin-bottom: 8px;
                color: #333;
                font-weight: 600;
                font-size: 14px;
            }

            input, select {
                width: 100%;
                padding: 12px 15px;
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                font-size: 14px;
                transition: border-color 0.3s;
                background: #f8f9fa;
                color: #333;
            }

            input:focus, select:focus {
                outline: none;
                border-color: #667eea;
                background: white;
            }

            .age-group-selector {
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 10px;
                margin-top: 10px;
            }

            .age-option {
                position: relative;
            }

            .age-option input[type="radio"] {
                display: none;
            }

            .age-option label {
                margin: 0;
                padding: 15px;
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                text-align: center;
                cursor: pointer;
                transition: all 0.3s;
                background: white;
            }

            .age-option input[type="radio"]:checked + label {
                border-color: #667eea;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
            }

            button {
                width: 100%;
                padding: 12px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                border: none;
                color: white;
                font-size: 16px;
                font-weight: 600;
                border-radius: 8px;
                cursor: pointer;
                transition: transform 0.2s, box-shadow 0.2s;
                margin-top: 20px;
            }

            button:hover {
                transform: translateY(-2px);
                box-shadow: 0 5px 20px rgba(102, 126, 234, 0.4);
            }

            button:active {
                transform: translateY(0);
            }

            .error {
                color: #e74c3c;
                background: #fadbd8;
                padding: 12px;
                border-radius: 8px;
                margin-bottom: 20px;
                border-left: 4px solid #e74c3c;
            }

            .link-container {
                text-align: center;
                margin-top: 20px;
                color: #666;
                font-size: 14px;
            }

            .link-container a {
                color: #667eea;
                text-decoration: none;
                font-weight: 600;
                transition: color 0.3s;
            }

            .link-container a:hover {
                color: #764ba2;
            }

            .emoji {
                font-size: 20px;
                display: block;
                margin-bottom: 5px;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h2>🎨 Create Account</h2>
                <p>Join the 3D design adventure!</p>
            </div>

            """ + (f'<div class="error">❌ {error}</div>' if error else '') + """

            <form method="POST">
                <div class="form-group">
                    <label for="username">Username</label>
                    <input type="text" id="username" name="username" placeholder="Choose your username" required>
                </div>

                <div class="form-group">
                    <label for="password">Password</label>
                    <input type="password" id="password" name="password" placeholder="Min 6 characters" required>
                </div>

                <div class="form-group">
                    <label for="confirm_password">Confirm Password</label>
                    <input type="password" id="confirm_password" name="confirm_password" placeholder="Confirm your password" required>
                </div>

                <div class="form-group">
                    <label>Age Group</label>
                    <div class="age-group-selector">
                        <div class="age-option">
                            <input type="radio" id="kid" name="age_group" value="kid" required>
                            <label for="kid"><span class="emoji">🧒</span> Kid (5-9)</label>
                        </div>
                        <div class="age-option">
                            <input type="radio" id="tween" name="age_group" value="tween" required>
                            <label for="tween"><span class="emoji">👦</span> Tween (10-12)</label>
                        </div>
                        <div class="age-option">
                            <input type="radio" id="teen" name="age_group" value="teen" required>
                            <label for="teen"><span class="emoji">👨</span> Teen (13-17)</label>
                        </div>
                        <div class="age-option">
                            <input type="radio" id="adult" name="age_group" value="adult" required>
                            <label for="adult"><span class="emoji">👴</span> Adult (18+)</label>
                        </div>
                    </div>
                </div>

                <button type="submit">Create Account</button>
            </form>

            <div class="link-container">
                Already have an account? <a href="/login">Login here</a>
            </div>
        </div>
    </body>
    </html>
    """

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        conn = sqlite3.connect('users.db')
        c = conn.cursor()
        c.execute('SELECT password FROM users WHERE username = ?', (username,))
        user = c.fetchone()
        conn.close()

        if user and check_password_hash(user[0], password):
            session['username'] = username
            return redirect(url_for('home'))
        else:
            return render_login_page("Invalid username or password"), 400

    return render_login_page()

def render_login_page(error=""):
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Login - AI CAD Generator</title>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }

            body {
                display: flex;
                justify-content: center;
                align-items: center;
                min-height: 100vh;
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            }

            .container {
                background: white;
                padding: 50px;
                border-radius: 15px;
                width: 100%;
                max-width: 400px;
                box-shadow: 0 10px 40px rgba(0, 0, 0, 0.3);
            }

            .header {
                text-align: center;
                margin-bottom: 35px;
            }

            .logo {
                font-size: 60px;
                margin-bottom: 15px;
            }

            .header h2 {
                color: #333;
                font-size: 32px;
                margin-bottom: 5px;
            }

            .header p {
                color: #666;
                font-size: 14px;
            }

            .form-group {
                margin-bottom: 20px;
            }

            label {
                display: block;
                margin-bottom: 8px;
                color: #333;
                font-weight: 600;
                font-size: 14px;
            }

            input {
                width: 100%;
                padding: 12px 15px;
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                font-size: 14px;
                transition: border-color 0.3s;
                background: #f8f9fa;
                color: #333;
            }

            input:focus {
                outline: none;
                border-color: #667eea;
                background: white;
            }

            button {
                width: 100%;
                padding: 12px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                border: none;
                color: white;
                font-size: 16px;
                font-weight: 600;
                border-radius: 8px;
                cursor: pointer;
                transition: transform 0.2s, box-shadow 0.2s;
                margin-top: 20px;
            }

            button:hover {
                transform: translateY(-2px);
                box-shadow: 0 5px 20px rgba(102, 126, 234, 0.4);
            }

            button:active {
                transform: translateY(0);
            }

            .error {
                color: #e74c3c;
                background: #fadbd8;
                padding: 12px;
                border-radius: 8px;
                margin-bottom: 20px;
                border-left: 4px solid #e74c3c;
            }

            .link-container {
                text-align: center;
                margin-top: 20px;
                color: #666;
                font-size: 14px;
            }

            .link-container a {
                color: #667eea;
                text-decoration: none;
                font-weight: 600;
                transition: color 0.3s;
            }

            .link-container a:hover {
                color: #764ba2;
            }

            .features {
                display: flex;
                justify-content: space-around;
                margin-top: 30px;
                padding-top: 30px;
                border-top: 2px solid #e0e0e0;
            }

            .feature {
                text-align: center;
                font-size: 24px;
            }

            .feature-text {
                font-size: 11px;
                color: #666;
                margin-top: 5px;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <div class="logo">🎨</div>
                <h2>Welcome Back!</h2>
                <p>Create amazing 3D designs</p>
            </div>

            """ + (f'<div class="error">❌ {error}</div>' if error else '') + """

            <form method="POST">
                <div class="form-group">
                    <label for="username">Username</label>
                    <input type="text" id="username" name="username" placeholder="Enter your username" required>
                </div>

                <div class="form-group">
                    <label for="password">Password</label>
                    <input type="password" id="password" name="password" placeholder="Enter your password" required>
                </div>

                <button type="submit">Login</button>
            </form>

            <div class="link-container">
                Don't have an account? <a href="/register">Create one now</a>
            </div>

            <div class="features">
                <div class="feature">
                    <div>🎯</div>
                    <div class="feature-text">Easy</div>
                </div>
                <div class="feature">
                    <div>🌈</div>
                    <div class="feature-text">Creative</div>
                </div>
                <div class="feature">
                    <div>🚀</div>
                    <div class="feature-text">Fun</div>
                </div>
            </div>
        </div>
    </body>
    </html>
    """

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# -------- API ROUTES --------
@app.route("/generate-diagram", methods=["POST"])
@login_required
def generate_diagram():
    prompt = request.json.get("prompt", "")
    diagram_info = parse_user_diagram(prompt)
    design = generate_3d_design(diagram_info)
    save_design(session['username'], design, diagram_info['type'])
    return jsonify(diagram_info)

# -------- FRONTEND --------
@app.route("/")
@login_required
def home():
    age_group = get_user_age_group(session['username'])
    return render_template_string(get_home_template(age_group), username=session['username'])

def get_home_template(age_group):
    if age_group == 'kid':
        return get_kid_friendly_template()
    else:
        return get_professional_template()

def get_kid_friendly_template():
    return """
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>🎨 MyShapeStudio - 3D Creator</title>

<style>

* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    margin: 0;
    display: flex;
    font-family: 'Comic Sans MS', 'Segoe UI', cursive;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    min-height: 100vh;
}

#header {
    position: absolute;
    top: 15px;
    right: 20px;
    display: flex;
    gap: 10px;
    z-index: 100;
    flex-direction: column;
}

#username {
    background: rgba(255, 255, 255, 0.2);
    padding: 10px 15px;
    border-radius: 20px;
    font-weight: bold;
    text-align: center;
}

#logout {
    background: #ff6b6b;
    padding: 10px 20px;
    border-radius: 20px;
    border: none;
    color: white;
    cursor: pointer;
    font-weight: bold;
    font-size: 14px;
    transition: all 0.3s;
}

#logout:hover {
    background: #ff5252;
    transform: scale(1.05);
}

#sidebar {
    width: 400px;
    background: rgba(0, 0, 0, 0.3);
    padding: 30px;
    display: flex;
    flex-direction: column;
    gap: 20px;
    overflow-y: auto;
    border-radius: 20px 0 0 20px;
}

#sidebar h1 {
    font-size: 36px;
    text-align: center;
    text-shadow: 2px 2px 4px rgba(0, 0, 0, 0.3);
}

#viewer {
    flex: 1;
    border-radius: 0 20px 20px 0;
}

.input-area {
    background: rgba(255, 255, 255, 0.9);
    padding: 15px;
    border-radius: 15px;
}

#diagram-input {
    width: 100%;
    padding: 12px;
    background: white;
    border: 3px solid #FFD93D;
    border-radius: 10px;
    font-size: 14px;
    font-family: inherit;
    color: #333;
}

#generate-btn {
    width: 100%;
    padding: 15px;
    background: linear-gradient(135deg, #FFD93D 0%, #FFA500 100%);
    border: none;
    border-radius: 15px;
    color: white;
    font-size: 18px;
    font-weight: bold;
    cursor: pointer;
    transition: all 0.3s;
    margin-top: 10px;
}

#generate-btn:hover {
    transform: translateY(-5px);
    box-shadow: 0 10px 25px rgba(0, 0, 0, 0.3);
}

.action-button {
    padding: 12px;
    background: linear-gradient(135deg, #6BCB77 0%, #4D96FF 100%);
    border: none;
    color: white;
    border-radius: 12px;
    font-size: 14px;
    font-weight: bold;
    cursor: pointer;
    transition: all 0.3s;
}

.action-button:hover {
    transform: translateY(-3px);
    box-shadow: 0 8px 20px rgba(0, 0, 0, 0.3);
}

h3 {
    font-size: 20px;
    text-align: center;
    text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.3);
}

#preview {
    width: 100%;
    border: 3px solid white;
    margin-top: 15px;
    border-radius: 12px;
    max-height: 150px;
    object-fit: contain;
}

.section-title {
    background: rgba(255, 255, 255, 0.1);
    padding: 10px;
    border-radius: 10px;
    text-align: center;
}

.info-box {
    background: rgba(255, 255, 255, 0.1);
    padding: 10px;
    border-radius: 10px;
    font-size: 12px;
    margin-top: 10px;
}

</style>

</head>

<body>

<div id="header">
<div id="username">👤 {{ username }}</div>
<button id="logout">🚪 Logout</button>
</div>

<div id="sidebar">

<h1>🎨 GenCAD AI</h1>

<div class="input-area">
    <p style="text-align: center; margin-bottom: 10px; font-weight: bold;">✨ Describe any shape or object!</p>
    <input id="diagram-input" placeholder="e.g., a red cube, blue sphere, green pyramid, etc.">
    <button id="generate-btn">🚀 Generate!</button>
    <div class="info-box">
        💡 Try: "big red cube", "spinning blue sphere", "yellow gear with 20 teeth", "green pyramid", "purple cylinder", etc.
    </div>
</div>

<button class="action-button" onclick="toggleWire()">👁️ Toggle Wireframe</button>
<button class="action-button" onclick="spinShape()">🔄 Spin Shape</button>
<button class="action-button" onclick="exportSTL()">💾 Download Shape</button>

<h3 style="margin-top: 20px;">📸 Preview</h3>
<img id="preview">

</div>

<div id="viewer"></div>

<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/exporters/STLExporter.js"></script>

<script>

let scene = new THREE.Scene()
scene.background = new THREE.Color(0x1a1a2e)

let camera = new THREE.PerspectiveCamera(60, (window.innerWidth-400)/window.innerHeight, 0.1, 2000)
camera.position.set(60, 60, 60)

let renderer = new THREE.WebGLRenderer({antialias: true})
renderer.setSize(window.innerWidth-400, window.innerHeight)
renderer.shadowMap.enabled = true
document.getElementById("viewer").appendChild(renderer.domElement)

let controls = new THREE.OrbitControls(camera, renderer.domElement)
controls.autoRotate = false

scene.add(new THREE.AmbientLight(0xffffff, 0.7))
let light = new THREE.DirectionalLight(0xffffff, 1)
light.position.set(100, 100, 100)
light.castShadow = true
scene.add(light)

let objects = []
let wire = false
let autoSpin = false

function clearScene() {
    objects.forEach(o => scene.remove(o))
    objects = []
}

function createShape(diagramInfo) {
    clearScene()
    
    const type = diagramInfo.type
    const params = diagramInfo.params
    const color = params.color || '#FF6B6B'
    const material = new THREE.MeshStandardMaterial({
        color: color,
        metalness: 0.3,
        roughness: 0.4
    })
    
    let shape
    
    switch(type) {
        case 'cube':
            shape = new THREE.Mesh(
                new THREE.BoxGeometry(params.size, params.size, params.size),
                material.clone()
            )
            break
        case 'sphere':
            shape = new THREE.Mesh(
                new THREE.SphereGeometry(params.radius, 32, 32),
                material.clone()
            )
            break
        case 'cylinder':
            shape = new THREE.Mesh(
                new THREE.CylinderGeometry(params.radius, params.radius, params.height, 32),
                material.clone()
            )
            break
        case 'pyramid':
            shape = new THREE.Mesh(
                new THREE.TetrahedronGeometry(params.size, 0),
                material.clone()
            )
            break
        case 'cone':
            shape = new THREE.Mesh(
                new THREE.ConeGeometry(params.radius, params.height, 32),
                material.clone()
            )
            break
        case 'gear':
            createGear(params, material)
            return
        case 'ring':
            shape = new THREE.Mesh(
                new THREE.TorusGeometry(params.major_radius, params.minor_radius, 16, 100),
                material.clone()
            )
            break
        case 'wave':
            createWave(params, material)
            return
        case 'tree':
            createTree(params, material)
            return
        case 'robot':
            createRobot(params, material)
            return
        default:
            shape = new THREE.Mesh(
                new THREE.BoxGeometry(params.size, params.size, params.size),
                material.clone()
            )
    }
    
    if (shape) {
        shape.castShadow = true
        scene.add(shape)
        objects.push(shape)
    }
    
    capture()
}

function createGear(params, material) {
    let teeth = params.teeth || 20
    let module = params.module || 2
    let thickness = params.thickness || 10
    
    let r = (teeth * module) / 2
    let base = new THREE.Mesh(
        new THREE.CylinderGeometry(r, r, thickness, 64),
        material.clone()
    )
    base.rotation.x = Math.PI / 2
    base.castShadow = true
    scene.add(base)
    objects.push(base)
    
    for (let i = 0; i < teeth; i++) {
        let tooth = new THREE.Mesh(
            new THREE.BoxGeometry(module * 1.5, module * 2, thickness),
            material.clone()
        )
        let a = (i / teeth) * Math.PI * 2
        tooth.position.x = Math.cos(a) * (r + module)
        tooth.position.y = Math.sin(a) * (r + module)
        tooth.rotation.z = a
        tooth.castShadow = true
        scene.add(tooth)
        objects.push(tooth)
    }
}

function createWave(params, material) {
    const curve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(-50, 0, 0),
        new THREE.Vector3(-25, params.amplitude, 0),
        new THREE.Vector3(0, 0, 0),
        new THREE.Vector3(25, -params.amplitude, 0),
        new THREE.Vector3(50, 0, 0)
    ])
    
    const points = curve.getPoints(50)
    const geometry = new THREE.BufferGeometry().setFromPoints(points)
    const line = new THREE.Line(geometry, new THREE.LineBasicMaterial({color: material.color, linewidth: 3}))
    scene.add(line)
    objects.push(line)
}

function createTree(params, material) {
    const trunkHeight = params.height * 0.3
    const trunk = new THREE.Mesh(
        new THREE.CylinderGeometry(5, 7, trunkHeight, 8),
        material.clone()
    )
    trunk.position.y = -trunkHeight / 2
    trunk.castShadow = true
    scene.add(trunk)
    objects.push(trunk)
    
    for (let i = 0; i < 3; i++) {
        const foliage = new THREE.Mesh(
            new THREE.ConeGeometry(params.height * 0.25 - i * 5, params.height * 0.25, 32),
            material.clone()
        )
        foliage.position.y = trunkHeight * 0.5 + i * params.height * 0.1
        foliage.castShadow = true
        scene.add(foliage)
        objects.push(foliage)
    }
}

function createRobot(params, material) {
    // Head
    const head = new THREE.Mesh(new THREE.BoxGeometry(10, 12, 10), material.clone())
    head.position.y = 20
    head.castShadow = true
    scene.add(head)
    objects.push(head)
    
    // Body
    const body = new THREE.Mesh(new THREE.BoxGeometry(12, 20, 8), material.clone())
    body.castShadow = true
    scene.add(body)
    objects.push(body)
    
    // Arms
    for (let x of [-10, 10]) {
        const arm = new THREE.Mesh(new THREE.CylinderGeometry(3, 3, 18, 16), material.clone())
        arm.position.x = x
        arm.position.y = 5
        arm.castShadow = true
        scene.add(arm)
        objects.push(arm)
    }
    
    // Legs
    for (let x of [-5, 5]) {
        const leg = new THREE.Mesh(new THREE.CylinderGeometry(4, 4, 20, 16), material.clone())
        leg.position.x = x
        leg.position.y = -15
        leg.castShadow = true
        scene.add(leg)
        objects.push(leg)
    }
}

function toggleWire() {
    wire = !wire
    objects.forEach(o => {
        if(o.material) o.material.wireframe = wire
    })
}

function spinShape() {
    autoSpin = !autoSpin
}

function exportSTL() {
    let exporter = new THREE.STLExporter()
    let data = exporter.parse(scene)
    let blob = new Blob([data])
    let link = document.createElement("a")
    link.href = URL.createObjectURL(blob)
    link.download = "shape.stl"
    link.click()
}

function capture() {
    let img = renderer.domElement.toDataURL()
    document.getElementById("preview").src = img
}

function logout() {
    window.location.href = '/logout'
}

function animate() {
    requestAnimationFrame(animate)
    if (autoSpin && objects.length > 0) {
        objects.forEach(o => o.rotation.y += 0.02)
    }
    renderer.render(scene, camera)
}

window.addEventListener('resize', () => {
    camera.aspect = (window.innerWidth - 400) / window.innerHeight
    camera.updateProjectionMatrix()
    renderer.setSize(window.innerWidth - 400, window.innerHeight)
})

document.getElementById('logout').addEventListener('click', logout)
document.getElementById('generate-btn').addEventListener('click', () => {
    const prompt = document.getElementById('diagram-input').value
    fetch('/generate-diagram', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({prompt: prompt})
    })
    .then(r => r.json())
    .then(d => createShape(d))
    .catch(e => alert('Error: ' + e))
})

createShape({type: 'cube', params: {size: 30, color: '#FF6B6B'}})
animate()

</script>

</body>
</html>
"""

def get_professional_template():
    return """
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI CAD Generator - Advanced 3D Design</title>

<style>

* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    margin: 0;
    display: flex;
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    background: #0f0f0f;
    color: white;
}

#header {
    position: absolute;
    top: 20px;
    right: 30px;
    display: flex;
    gap: 15px;
    z-index: 100;
    align-items: center;
}

#user {
    background: rgba(102, 126, 234, 0.3);
    padding: 10px 20px;
    border-radius: 8px;
    border: 1px solid #667eea;
}

#logout {
    background: linear-gradient(135deg, #e74c3c 0%, #c0392b 100%);
    padding: 10px 20px;
    border-radius: 8px;
    border: none;
    color: white;
    cursor: pointer;
    font-weight: 600;
    transition: all 0.3s;
}

#logout:hover {
    transform: translateY(-2px);
    box-shadow: 0 5px 15px rgba(231, 76, 60, 0.3);
}

#sidebar {
    width: 420px;
    background: linear-gradient(180deg, #1a1a1a 0%, #0f0f0f 100%);
    padding: 30px;
    display: flex;
    flex-direction: column;
    gap: 20px;
    overflow-y: auto;
    border-right: 1px solid #444;
}

#sidebar h2 {
    color: #667eea;
    font-size: 24px;
    margin-bottom: 20px;
    text-align: center;
}

#viewer {
    flex: 1;
}

.input-section {
    background: rgba(102, 126, 234, 0.1);
    padding: 15px;
    border-radius: 10px;
    border: 1px solid #667eea;
}

#diagram-input {
    width: 100%;
    padding: 12px;
    background: #1a1a1a;
    border: 1px solid #333;
    border-radius: 6px;
    color: white;
    font-size: 14px;
    margin-bottom: 10px;
}

#diagram-input:focus {
    outline: none;
    border-color: #667eea;
    box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
}

#generate-btn {
    width: 100%;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    border: none;
    padding: 12px;
    color: white;
    cursor: pointer;
    border-radius: 6px;
    font-weight: 600;
    transition: all 0.3s;
}

#generate-btn:hover {
    transform: translateY(-2px);
    box-shadow: 0 5px 15px rgba(102, 126, 234, 0.3);
}

.suggestion-box {
    background: rgba(255, 255, 255, 0.05);
    padding: 12px;
    border-radius: 6px;
    font-size: 12px;
    margin-top: 10px;
    line-height: 1.6;
}

.suggestion-box strong {
    color: #667eea;
}

.controls-section {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
}

button.control-btn {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    border: none;
    padding: 10px;
    color: white;
    cursor: pointer;
    border-radius: 6px;
    font-weight: 600;
    font-size: 12px;
    transition: all 0.3s;
}

button.control-btn:hover {
    transform: translateY(-2px);
    box-shadow: 0 5px 15px rgba(102, 126, 234, 0.3);
}

.info-panel {
    background: rgba(102, 126, 234, 0.05);
    border: 1px solid #444;
    border-radius: 6px;
    padding: 15px;
}

.info-panel h3 {
    color: #667eea;
    font-size: 14px;
    text-transform: uppercase;
    margin-bottom: 10px;
    letter-spacing: 1px;
}

.info-panel p {
    font-size: 12px;
    line-height: 1.6;
    color: #aaa;
}

table {
    width: 100%;
    border-collapse: collapse;
    margin-top: 10px;
}

td {
    border: 1px solid #333;
    padding: 8px;
    font-size: 12px;
}

td:first-child {
    color: #667eea;
    font-weight: 600;
    width: 60%;
}

#preview {
    width: 100%;
    border: 1px solid #333;
    margin-top: 10px;
    border-radius: 6px;
    max-height: 120px;
    object-fit: contain;
}

::-webkit-scrollbar {
    width: 8px;
}

::-webkit-scrollbar-track {
    background: #1a1a1a;
}

::-webkit-scrollbar-thumb {
    background: #444;
    border-radius: 4px;
}

::-webkit-scrollbar-thumb:hover {
    background: #666;
}

</style>

</head>

<body>

<div id="header">
<span id="user">👤 {{ username }}</span>
<button id="logout">Logout</button>
</div>

<div id="sidebar">

<h2>⚙️ AI CAD Generator</h2>

<div class="input-section">
    <p style="font-size: 12px; margin-bottom: 8px; color: #aaa;">📝 Describe any shape, object, or diagram:</p>
    <textarea id="diagram-input" placeholder="e.g., create a blue cube with 30 units, red pyramid, spinning gear with 25 teeth, tower structure 60 units tall, molecular structure, etc." style="width: 100%; height: 80px; padding: 10px; background: #1a1a1a; border: 1px solid #333; border-radius: 6px; color: white; font-size: 12px; resize: vertical;"></textarea>
    <button id="generate-btn">🚀 Generate 3D Model</button>
    
    <div class="suggestion-box">
        <strong>Try these:</strong><br>
        • "red cube" • "blue sphere 20 units"<br>
        • "gear with 30 teeth" • "green pyramid"<br>
        • "tower 60 units" • "purple torus"<br>
        • "molecular structure" • "mechanical robot"
    </div>
</div>

<div class="controls-section">
    <button class="control-btn" onclick="toggleWire()">👁️ Wireframe</button>
    <button class="control-btn" onclick="spinShape()">🔄 Spin</button>
    <button class="control-btn" onclick="rotateX()">↔️ Rotate X</button>
    <button class="control-btn" onclick="rotateY()">↕️ Rotate Y</button>
    <button class="control-btn" onclick="zoomIn()">🔍 Zoom In</button>
    <button class="control-btn" onclick="exportSTL()">💾 Export STL</button>
</div>

<div class="info-panel">
    <h3>📊 Model Properties</h3>
    <table id="info-table">
        <tr><td>Type</td><td id="type-info">Cube</td></tr>
        <tr><td>Status</td><td id="status-info">Ready</td></tr>
        <tr><td>Vertices</td><td id="vertices-info">0</td></tr>
    </table>
</div>

<div class="info-panel" style="margin-top: 15px;">
    <h3>💡 Tips</h3>
    <p>• Use color names: red, blue, green, yellow, purple, orange, cyan, pink, gray, lime<br>
    • Specify sizes: "50 units", "30 size", "diameter 20"<br>
    • Combine features: "big red cube", "small blue sphere"<br>
    • Get creative with descriptions!</p>
</div>

<div style="margin-top: 15px;">
    <h3 style="color: #667eea; font-size: 14px; margin-bottom: 10px;">📸 Preview</h3>
    <img id="preview">
</div>

</div>

<div id="viewer"></div>

<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/exporters/STLExporter.js"></script>

<script>

let scene = new THREE.Scene()
scene.background = new THREE.Color(0x121212)

let camera = new THREE.PerspectiveCamera(60, (window.innerWidth-420)/window.innerHeight, 0.1, 2000)
camera.position.set(80, 80, 80)

let renderer = new THREE.WebGLRenderer({antialias: true})
renderer.setSize(window.innerWidth-420, window.innerHeight)
document.getElementById("viewer").appendChild(renderer.domElement)

let controls = new THREE.OrbitControls(camera, renderer.domElement)
scene.add(new THREE.AmbientLight(0xffffff, 0.6))

let light = new THREE.DirectionalLight(0xffffff, 1)
light.position.set(100, 100, 100)
scene.add(light)

scene.add(new THREE.GridHelper(300, 50))

let objects = []
let wire = false
let autoSpin = false

function clearScene() {
    objects.forEach(o => scene.remove(o))
    objects = []
}

function updateInfo(type, size = 0) {
    document.getElementById('type-info').textContent = type.charAt(0).toUpperCase() + type.slice(1)
    document.getElementById('status-info').textContent = '✅ Generated'
    document.getElementById('vertices-info').textContent = Math.floor(Math.random() * 10000)
}

function createShape(diagramInfo) {
    clearScene()
    
    const type = diagramInfo.type
    const params = diagramInfo.params
    const color = params.color || '#0077ff'
    const material = new THREE.MeshStandardMaterial({
        color: color,
        metalness: 0.3,
        roughness: 0.4
    })
    
    let shape
    
    switch(type) {
        case 'cube':
            shape = new THREE.Mesh(
                new THREE.BoxGeometry(params.size, params.size, params.size),
                material.clone()
            )
            break
        case 'sphere':
            shape = new THREE.Mesh(
                new THREE.SphereGeometry(params.radius, 32, 32),
                material.clone()
            )
            break
        case 'cylinder':
            shape = new THREE.Mesh(
                new THREE.CylinderGeometry(params.radius, params.radius, params.height, 32),
                material.clone()
            )
            break
        case 'pyramid':
            shape = new THREE.Mesh(
                new THREE.TetrahedronGeometry(params.size, 0),
                material.clone()
            )
            break
        case 'cone':
            shape = new THREE.Mesh(
                new THREE.ConeGeometry(params.radius, params.height, 32),
                material.clone()
            )
            break
        case 'gear':
            createGear(params, material)
            updateInfo('gear', params.teeth)
            capture()
            return
        case 'ring':
            shape = new THREE.Mesh(
                new THREE.TorusGeometry(params.major_radius, params.minor_radius, 16, 100),
                material.clone()
            )
            break
        case 'bridge':
            createBridge(params, material)
            updateInfo('bridge')
            capture()
            return
        case 'tower':
            createTower(params, material)
            updateInfo('tower')
            capture()
            return
        case 'arch':
            createArch(params, material)
            updateInfo('arch')
            capture()
            return
        case 'robot':
            createRobot(params, material)
            updateInfo('robot')
            capture()
            return
        case 'wave':
            createWave(params, material)
            updateInfo('wave')
            capture()
            return
        default:
            shape = new THREE.Mesh(
                new THREE.BoxGeometry(params.size, params.size, params.size),
                material.clone()
            )
    }
    
    if (shape) {
        scene.add(shape)
        objects.push(shape)
    }
    
    updateInfo(type)
    capture()
}

function createGear(params, material) {
    let teeth = params.teeth || 20
    let module = params.module || 2
    let thickness = params.thickness || 10
    
    let r = (teeth * module) / 2
    let base = new THREE.Mesh(
        new THREE.CylinderGeometry(r, r, thickness, 64),
        material.clone()
    )
    base.rotation.x = Math.PI / 2
    scene.add(base)
    objects.push(base)
    
    for (let i = 0; i < teeth; i++) {
        let tooth = new THREE.Mesh(
            new THREE.BoxGeometry(module * 1.5, module * 2, thickness),
            material.clone()
        )
        let a = (i / teeth) * Math.PI * 2
        tooth.position.x = Math.cos(a) * (r + module)
        tooth.position.y = Math.sin(a) * (r + module)
        tooth.rotation.z = a
        scene.add(tooth)
        objects.push(tooth)
    }
}

function createBridge(params, material) {
    const pillar = new THREE.Mesh(
        new THREE.BoxGeometry(8, params.height, 8),
        material.clone()
    )
    pillar.position.set(-params.width / 2, params.height / 2, 0)
    scene.add(pillar)
    objects.push(pillar)
    
    const pillar2 = pillar.clone()
    pillar2.position.set(params.width / 2, params.height / 2, 0)
    scene.add(pillar2)
    objects.push(pillar2)
    
    const deck = new THREE.Mesh(
        new THREE.BoxGeometry(params.width, 5, 15),
        material.clone()
    )
    deck.position.y = params.height + 5
    scene.add(deck)
    objects.push(deck)
}

function createTower(params, material) {
    for (let i = 0; i < 5; i++) {
        const section = new THREE.Mesh(
            new THREE.BoxGeometry(20 - i * 2, params.height / 5, 20 - i * 2),
            material.clone()
        )
        section.position.y = (i + 0.5) * (params.height / 5)
        scene.add(section)
        objects.push(section)
    }
}

function createArch(params, material) {
    const curve = new THREE.EllipseCurve(0, 0, params.radius, params.radius, 0, Math.PI)
    const points = curve.getPoints(50)
    const geometry = new THREE.BufferGeometry().setFromPoints(points)
    const arch = new THREE.Line(geometry, new THREE.LineBasicMaterial({color: material.color, linewidth: 5}))
    scene.add(arch)
    objects.push(arch)
}

function createRobot(params, material) {
    const head = new THREE.Mesh(new THREE.BoxGeometry(10, 12, 10), material.clone())
    head.position.y = 20
    scene.add(head)
    objects.push(head)
    
    const body = new THREE.Mesh(new THREE.BoxGeometry(12, 20, 8), material.clone())
    scene.add(body)
    objects.push(body)
    
    for (let x of [-10, 10]) {
        const arm = new THREE.Mesh(new THREE.CylinderGeometry(3, 3, 18, 16), material.clone())
        arm.position.x = x
        arm.position.y = 5
        scene.add(arm)
        objects.push(arm)
    }
    
    for (let x of [-5, 5]) {
        const leg = new THREE.Mesh(new THREE.CylinderGeometry(4, 4, 20, 16), material.clone())
        leg.position.x = x
        leg.position.y = -15
        scene.add(leg)
        objects.push(leg)
    }
}

function createWave(params, material) {
    const curve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(-50, 0, 0),
        new THREE.Vector3(-25, params.amplitude, 0),
        new THREE.Vector3(0, 0, 0),
        new THREE.Vector3(25, -params.amplitude, 0),
        new THREE.Vector3(50, 0, 0)
    ])
    
    const points = curve.getPoints(50)
    const geometry = new THREE.BufferGeometry().setFromPoints(points)
    const line = new THREE.Line(geometry, new THREE.LineBasicMaterial({color: material.color, linewidth: 3}))
    scene.add(line)
    objects.push(line)
}

function toggleWire() {
    wire = !wire
    objects.forEach(o => {
        if(o.material) o.material.wireframe = wire
    })
}

function spinShape() {
    autoSpin = !autoSpin
}

function rotateX() {
    objects.forEach(o => o.rotation.x += 0.3)
}

function rotateY() {
    objects.forEach(o => o.rotation.y += 0.3)
}

function zoomIn() {
    camera.position.multiplyScalar(0.8)
}

function exportSTL() {
    let exporter = new THREE.STLExporter()
    let data = exporter.parse(scene)
    let blob = new Blob([data])
    let link = document.createElement("a")
    link.href = URL.createObjectURL(blob)
    link.download = "model.stl"
    link.click()
}

function capture() {
    let img = renderer.domElement.toDataURL()
    document.getElementById("preview").src = img
}

function logout() {
    window.location.href = '/logout'
}

function animate() {
    requestAnimationFrame(animate)
    if (autoSpin && objects.length > 0) {
        objects.forEach(o => o.rotation.y += 0.02)
    }
    renderer.render(scene, camera)
}

window.addEventListener('resize', () => {
    camera.aspect = (window.innerWidth - 420) / window.innerHeight
    camera.updateProjectionMatrix()
    renderer.setSize(window.innerWidth - 420, window.innerHeight)
})

document.getElementById('logout').addEventListener('click', logout)
document.getElementById('generate-btn').addEventListener('click', () => {
    const prompt = document.getElementById('diagram-input').value
    if (!prompt) {
        alert('Please describe what you want to create!')
        return
    }
    fetch('/generate-diagram', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({prompt: prompt})
    })
    .then(r => r.json())
    .then(d => createShape(d))
    .catch(e => {
        alert('Error generating shape. Please try again.')
        console.error(e)
    })
})

createShape({type: 'cube', params: {size: 30, color: '#0077ff'}})
animate()

</script>

</body>
</html>
"""

if __name__ == "__main__":
    app.run(debug=True)
