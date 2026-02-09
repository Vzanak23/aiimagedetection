#!/bin/bash

# Object Detection System - Setup Script
# This script will set up the complete system

echo "========================================="
echo "Object Detection System - Setup"
echo "========================================="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check Python version
echo "Checking Python version..."
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python version: $PYTHON_VERSION"

# Create virtual environment
echo ""
echo "${YELLOW}Creating virtual environment...${NC}"
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "${GREEN}✓ Virtual environment created${NC}"
else
    echo "${YELLOW}Virtual environment already exists${NC}"
fi

# Activate virtual environment
echo ""
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo ""
echo "${YELLOW}Installing dependencies...${NC}"
pip install --upgrade pip
pip install -r requirements.txt
echo "${GREEN}✓ Dependencies installed${NC}"

# Create necessary directories
echo ""
echo "${YELLOW}Creating directories...${NC}"
mkdir -p logs
mkdir -p uploads/models
mkdir -p uploads/images
mkdir -p uploads/images/thumbnails
mkdir -p data
mkdir -p static/css
mkdir -p static/js
mkdir -p templates
echo "${GREEN}✓ Directories created${NC}"

# Create CSS file
echo ""
echo "${YELLOW}Creating CSS stylesheet...${NC}"
cat > static/css/style.css << 'EOFCSS'
:root {
    --primary: #2563eb;
    --primary-dark: #1e40af;
    --secondary: #10b981;
    --danger: #ef4444;
    --dark: #1f2937;
    --light: #f9fafb;
    --border: #e5e7eb;
}

* { margin: 0; padding: 0; box-sizing: border-box; }

body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background: var(--light);
    color: var(--dark);
    line-height: 1.6;
}

.navbar {
    background: white;
    box-shadow: 0 1px 3px rgba(0,0,0,0.1);
    position: sticky;
    top: 0;
    z-index: 1000;
}

.nav-container {
    max-width: 1400px;
    margin: 0 auto;
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0 20px;
    height: 64px;
}

.nav-brand {
    font-size: 1.5rem;
    font-weight: 700;
    color: var(--primary);
    text-decoration: none;
}

.nav-menu {
    display: flex;
    gap: 5px;
    list-style: none;
}

.nav-menu a {
    color: var(--dark);
    text-decoration: none;
    padding: 10px 16px;
    border-radius: 6px;
    transition: all 0.2s;
    font-weight: 500;
}

.nav-menu a:hover, .nav-menu a.active {
    background: var(--primary);
    color: white;
}

.container {
    max-width: 1400px;
    margin: 0 auto;
    padding: 24px;
}

.card {
    background: white;
    border-radius: 12px;
    padding: 24px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.1);
    margin-bottom: 24px;
}

.card-title {
    font-size: 1.5rem;
    font-weight: 700;
    margin-bottom: 20px;
    padding-bottom: 16px;
    border-bottom: 2px solid var(--border);
}

.btn {
    padding: 10px 20px;
    border: none;
    border-radius: 8px;
    font-size: 0.95rem;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.2s;
    display: inline-block;
    text-decoration: none;
}

.btn-primary {
    background: var(--primary);
    color: white;
}

.btn-primary:hover {
    background: var(--primary-dark);
}

.video-feed {
    width: 100%;
    border-radius: 8px;
    background: #000;
}

.grid { display: grid; gap: 20px; }
.grid-2 { grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); }
.flex-between { display: flex; justify-content: space-between; align-items: center; }
.text-center { text-align: center; }
EOFCSS

echo "${GREEN}✓ CSS created${NC}"

# Create JavaScript file
echo ""
echo "${YELLOW}Creating JavaScript file...${NC}"
cat > static/js/main.js << 'EOFJS'
// Main JavaScript for Object Detection System

// Utility functions
function showAlert(message, type = 'info') {
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type}`;
    alertDiv.textContent = message;
    document.querySelector('.container').insertBefore(alertDiv, document.querySelector('.container').firstChild);
    setTimeout(() => alertDiv.remove(), 5000);
}

function apiCall(endpoint, method = 'GET', data = null) {
    const options = {
        method: method,
        headers: { 'Content-Type': 'application/json' }
    };
    if (data) options.body = JSON.stringify(data);
    
    return fetch(endpoint, options)
        .then(response => response.json())
        .catch(error => {
            console.error('API Error:', error);
            showAlert('API request failed', 'error');
        });
}

console.log('Object Detection System loaded');
EOFJS

echo "${GREEN}✓ JavaScript created${NC}"

# Create HTML templates
echo ""
echo "${YELLOW}Creating HTML templates...${NC}"

cat > templates/base.html << 'EOFHTML'
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Object Detection System{% endblock %}</title>
    <link rel="stylesheet" href="/static/css/style.css">
</head>
<body>
    <nav class="navbar">
        <div class="nav-container">
            <a href="/" class="nav-brand">🎯 Detection System</a>
            <ul class="nav-menu">
                <li><a href="/">Dashboard</a></li>
                <li><a href="/cameras">Cameras</a></li>
                <li><a href="/models">Models</a></li>
                <li><a href="/labels">Labels</a></li>
                <li><a href="/reports">Reports</a></li>
                <li><a href="/settings">Settings</a></li>
            </ul>
        </div>
    </nav>
    <div class="container">
        {% block content %}{% endblock %}
    </div>
    <script src="/static/js/main.js"></script>
    {% block extra_js %}{% endblock %}
</body>
</html>
EOFHTML

cat > templates/dashboard.html << 'EOFHTML'
{% extends "base.html" %}
{% block title %}Dashboard - Object Detection{% endblock %}
{% block content %}
<div class="card">
    <h2 class="card-title">📹 Live Detection Feed</h2>
    <div class="video-container">
        <img src="/video_feed" class="video-feed" alt="Live Feed">
    </div>
    <div style="margin-top: 20px;">
        <button class="btn btn-primary" onclick="manualCapture()">📸 Manual Capture</button>
        <button class="btn btn-primary" onclick="toggleDetection()">⏯️ Toggle Auto Detection</button>
    </div>
</div>

<div class="grid grid-2">
    <div class="card">
        <h3 class="card-title">System Status</h3>
        <div id="systemStatus">Loading...</div>
    </div>
    <div class="card">
        <h3 class="card-title">Quick Actions</h3>
        <a href="/cameras" class="btn btn-primary" style="display: block; margin-bottom: 10px;">Manage Cameras</a>
        <a href="/models" class="btn btn-primary" style="display: block; margin-bottom: 10px;">Manage Models</a>
        <a href="/reports" class="btn btn-primary" style="display: block;">View Reports</a>
    </div>
</div>

<script>
function loadStatus() {
    fetch('/api/system/status')
        .then(r => r.json())
        .then(data => {
            document.getElementById('systemStatus').innerHTML = `
                <p><strong>Camera:</strong> ${data.camera.name} (${data.camera.running ? 'Running' : 'Stopped'})</p>
                <p><strong>Model:</strong> ${data.model.model_name}</p>
                <p><strong>Detection:</strong> ${data.stats.detection_enabled ? 'Enabled' : 'Disabled'}</p>
            `;
        });
}

function manualCapture() {
    fetch('/api/detect/manual', {method: 'POST'})
        .then(r => r.json())
        .then(data => alert('Capture complete: ' + data.detections.length + ' detections'));
}

function toggleDetection() {
    fetch('/api/detect/toggle', {method: 'POST'})
        .then(r => r.json())
        .then(data => {
            alert('Auto detection ' + (data.detection_enabled ? 'enabled' : 'disabled'));
            loadStatus();
        });
}

loadStatus();
setInterval(loadStatus, 5000);
</script>
{% endblock %}
EOFHTML

# Create simple placeholder templates
for page in cameras models labels reports settings; do
    cat > templates/${page}.html << EOFHTML
{% extends "base.html" %}
{% block title %}${page^} - Object Detection{% endblock %}
{% block content %}
<div class="card">
    <h2 class="card-title">${page^} Management</h2>
    <p>This page is under construction. Please refer to the API documentation.</p>
    <p>Access API endpoints at <code>/api/${page}</code></p>
</div>
{% endblock %}
EOFHTML
done

echo "${GREEN}✓ Templates created${NC}"

# Create .env file
echo ""
echo "${YELLOW}Creating .env file...${NC}"
if [ ! -f ".env" ]; then
    cat > .env << 'EOFENV'
PORT=5000
SECRET_KEY=change-this-secret-key-in-production
EOFENV
    echo "${GREEN}✓ .env file created${NC}"
else
    echo "${YELLOW}.env file already exists${NC}"
fi

# Create run script
echo ""
echo "${YELLOW}Creating run script...${NC}"
cat > run.sh << 'EOFRUN'
#!/bin/bash
source venv/bin/activate
python app.py
EOFRUN
chmod +x run.sh
echo "${GREEN}✓ Run script created${NC}"

# Summary
echo ""
echo "========================================="
echo "${GREEN}Setup Complete!${NC}"
echo "========================================="
echo ""
echo "Next steps:"
echo "  1. Activate virtual environment:"
echo "     ${YELLOW}source venv/bin/activate${NC}"
echo ""
echo "  2. Start the server:"
echo "     ${YELLOW}python app.py${NC}"
echo "     or"
echo "     ${YELLOW}./run.sh${NC}"
echo ""
echo "  3. Open browser to:"
echo "     ${YELLOW}http://localhost:5000${NC}"
echo ""
echo "  4. Configure your first camera and upload a model"
echo ""
echo "For detailed instructions, see README.md"
echo "========================================="