// Main JavaScript for Legal Compliance SaaS

class LegalSaaS {
    constructor() {
        this.apiBaseUrl = '/api';
        this.init();
    }

    init() {
        this.setupAjaxHeaders();
        this.setupEventListeners();
        this.checkAuth();
    }

    setupAjaxHeaders() {
        // Set JWT token for all AJAX requests
        $.ajaxSetup({
            beforeSend: function(xhr) {
                const token = localStorage.getItem('access_token');
                if (token) {
                    xhr.setRequestHeader('Authorization', 'Bearer ' + token);
                }
            }
        });
    }

    setupEventListeners() {
        // Logout button
        $(document).on('click', '.logout-btn', (e) => {
            e.preventDefault();
            this.logout();
        });

        // Form submissions
        $(document).on('submit', '.ajax-form', (e) => {
            e.preventDefault();
            this.submitForm($(e.target));
        });

        // File upload
        $(document).on('change', '.file-upload', (e) => {
            this.handleFileUpload(e.target);
        });
    }

    checkAuth() {
        const token = localStorage.getItem('access_token');
        const currentPath = window.location.pathname;
        const publicPaths = ['/login', '/register', '/forgot-password', '/reset-password'];

        if (!token && !publicPaths.includes(currentPath)) {
            window.location.href = '/login';
        }

        if (token && publicPaths.includes(currentPath)) {
            window.location.href = '/dashboard';
        }
    }

    async login(email, password) {
        try {
            const response = await $.ajax({
                url: this.apiBaseUrl + '/auth/login',
                method: 'POST',
                contentType: 'application/json',
                data: JSON.stringify({ email, password })
            });

            if (response.success) {
                const { tokens, user } = response.data;
                localStorage.setItem('access_token', tokens.access_token);
                localStorage.setItem('refresh_token', tokens.refresh_token);
                localStorage.setItem('user', JSON.stringify(user));
                
                this.showToast('Login successful', 'success');
                window.location.href = '/dashboard';
            } else {
                this.showToast(response.message, 'error');
            }
        } catch (error) {
            this.showToast('Login failed. Please try again.', 'error');
        }
    }

    async logout() {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        localStorage.removeItem('user');
        window.location.href = '/login';
    }

    async refreshToken() {
        try {
            const refreshToken = localStorage.getItem('refresh_token');
            if (!refreshToken) {
                this.logout();
                return null;
            }

            const response = await $.ajax({
                url: this.apiBaseUrl + '/auth/refresh',
                method: 'POST',
                contentType: 'application/json',
                data: JSON.stringify({ refresh_token: refreshToken })
            });

            if (response.success) {
                localStorage.setItem('access_token', response.data.access_token);
                return response.data.access_token;
            } else {
                this.logout();
                return null;
            }
        } catch (error) {
            this.logout();
            return null;
        }
    }

    async apiRequest(url, method = 'GET', data = null) {
        try {
            const config = {
                url: this.apiBaseUrl + url,
                method: method,
                contentType: 'application/json'
            };

            if (data) {
                config.data = JSON.stringify(data);
            }

            const response = await $.ajax(config);
            return response;
        } catch (error) {
            if (error.status === 401) {
                // Token expired, try to refresh
                const newToken = await this.refreshToken();
                if (newToken) {
                    // Retry with new token
                    return this.apiRequest(url, method, data);
                }
            }
            throw error;
        }
    }

    async loadComplianceData() {
        try {
            const response = await this.apiRequest('/compliance/summary');
            if (response.success) {
                this.updateDashboard(response.data);
            }
        } catch (error) {
            this.showToast('Failed to load compliance data', 'error');
        }
    }

    async loadUpcomingCompliance(days = 30) {
        try {
            const response = await this.apiRequest(`/compliance/upcoming?days=${days}`);
            if (response.success) {
                return response.data;
            }
            return { upcoming: [], overdue: [] };
        } catch (error) {
            this.showToast('Failed to load upcoming compliance', 'error');
            return { upcoming: [], overdue: [] };
        }
    }

    async submitCompliance(recordId, data) {
        try {
            const response = await this.apiRequest(`/compliance/${recordId}/submit`, 'POST', data);
            if (response.success) {
                this.showToast('Compliance submitted successfully', 'success');
                return response.data;
            } else {
                this.showToast(response.message, 'error');
                return null;
            }
        } catch (error) {
            this.showToast('Failed to submit compliance', 'error');
            return null;
        }
    }

    async uploadDocument(file, metadata = {}) {
        try {
            const formData = new FormData();
            formData.append('file', file);
            formData.append('metadata', JSON.stringify(metadata));

            const response = await $.ajax({
                url: this.apiBaseUrl + '/document/upload',
                method: 'POST',
                data: formData,
                processData: false,
                contentType: false
            });

            if (response.success) {
                this.showToast('Document uploaded successfully', 'success');
                return response.data;
            } else {
                this.showToast(response.message, 'error');
                return null;
            }
        } catch (error) {
            this.showToast('Failed to upload document', 'error');
            return null;
        }
    }

    handleFileUpload(input) {
        const file = input.files[0];
        if (!file) return;

        // Validate file size (50MB limit)
        if (file.size > 50 * 1024 * 1024) {
            this.showToast('File size exceeds 50MB limit', 'error');
            input.value = '';
            return;
        }

        // Validate file type
        const allowedTypes = ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'jpg', 'jpeg', 'png'];
        const fileExt = file.name.split('.').pop().toLowerCase();
        
        if (!allowedTypes.includes(fileExt)) {
            this.showToast('Invalid file type', 'error');
            input.value = '';
            return;
        }

        // Show file info
        this.showFileInfo(file);
    }

    showFileInfo(file) {
        const size = this.formatFileSize(file.size);
        const info = `
            <div class="alert alert-info">
                <i class="fas fa-file"></i> ${file.name}<br>
                <small>Size: ${size} | Type: ${file.type}</small>
            </div>
        `;
        $(`[data-target="${file.name}"]`).html(info);
    }

    formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    formatDate(dateString) {
        const date = new Date(dateString);
        return date.toLocaleDateString('en-IN', {
            day: '2-digit',
            month: 'short',
            year: 'numeric'
        });
    }

    formatCurrency(amount) {
        return new Intl.NumberFormat('en-IN', {
            style: 'currency',
            currency: 'INR'
        }).format(amount);
    }

    showToast(message, type = 'info') {
        // Remove existing toasts
        $('.toast-container').remove();

        // Create toast container
        const container = $('<div class="toast-container position-fixed top-0 end-0 p-3"></div>');
        
        // Create toast
        const toast = $(`
            <div class="toast align-items-center text-white bg-${type} border-0" role="alert">
                <div class="d-flex">
                    <div class="toast-body">
                        ${message}
                    </div>
                    <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
                </div>
            </div>
        `);

        container.append(toast);
        $('body').append(container);

        // Show toast
        const bsToast = new bootstrap.Toast(toast[0]);
        bsToast.show();

        // Remove after 5 seconds
        setTimeout(() => {
            bsToast.hide();
        }, 5000);
    }

    showLoading(selector = 'body') {
        const loading = $(`
            <div class="loading-overlay">
                <div class="loading-spinner"></div>
            </div>
        `);
        $(selector).append(loading);
    }

    hideLoading() {
        $('.loading-overlay').remove();
    }

    submitForm(form) {
        const formData = {};
        form.serializeArray().forEach(item => {
            formData[item.name] = item.value;
        });

        const url = form.attr('action');
        const method = form.attr('method') || 'POST';

        this.showLoading();
        
        this.apiRequest(url, method, formData)
            .then(response => {
                this.hideLoading();
                if (response.success) {
                    this.showToast(response.message, 'success');
                    if (response.redirect) {
                        window.location.href = response.redirect;
                    }
                } else {
                    this.showToast(response.message, 'error');
                }
            })
            .catch(error => {
                this.hideLoading();
                this.showToast('Request failed. Please try again.', 'error');
            });
    }

    updateDashboard(data) {
        // Update overall stats
        $('#total-compliance').text(data.overall.total);
        $('#completed-compliance').text(data.overall.completed);
        $('#pending-compliance').text(data.overall.pending);
        $('#overdue-compliance').text(data.overall.overdue);

        // Update completion rate
        const completionRate = data.overall.completion_rate;
        $('.completion-progress').css('width', completionRate + '%');
        $('.completion-percentage').text(completionRate.toFixed(1) + '%');

        // Update risk assessment
        $('#high-risk-count').text(data.risk_assessment.high_risk_count);
        $('#next-7-days').text(data.risk_assessment.next_7_days);

        // Update by type
        const byTypeList = $('#by-type-list');
        byTypeList.empty();
        
        for (const [type, count] of Object.entries(data.by_type)) {
            const item = $(`
                <li class="list-group-item d-flex justify-content-between">
                    <span>${type.toUpperCase()}</span>
                    <span class="badge bg-primary rounded-pill">${count}</span>
                </li>
            `);
            byTypeList.append(item);
        }
    }
}

// Initialize when document is ready
$(document).ready(function() {
    window.saasApp = new LegalSaaS();
});