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
