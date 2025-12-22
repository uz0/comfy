/**
 * uz0/comfy Settings Extension
 *
 * Provides ComfyUI Settings panel integration for API key management
 */

import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

app.registerExtension({
    name: "uz0.settings",

    async setup() {
        const providers = ["openai", "gemini", "zhipuai"];

        // Add settings for each provider
        for (const provider of providers) {
            const displayName = this._getProviderDisplayName(provider);

            app.ui.settings.addSetting({
                id: `uz0.${provider}_api_key`,
                name: `${displayName} API Key`,
                type: "text",
                defaultValue: "",
                attrs: {
                    type: "password",
                    placeholder: `Enter your ${displayName} API key...`
                },
                tooltip: `API key for ${displayName}. You can also set the ${this._getEnvVarName(provider)} environment variable.`,
                onChange: (value) => this._saveSettings({ [`${provider}_api_key`]: value })
            });

            // Add API base URL setting for each provider
            app.ui.settings.addSetting({
                id: `uz0.${provider}_api_base`,
                name: `${displayName} API Base URL`,
                type: "text",
                defaultValue: this._getDefaultAPIBase(provider),
                attrs: {
                    placeholder: "Custom API endpoint (optional)"
                },
                tooltip: `Custom API endpoint for ${displayName}. Leave empty to use the default.`,
                onChange: (value) => this._saveSettings({ [`${provider}_api_base`]: value })
            });
        }

        // Add global settings
        app.ui.settings.addSetting({
            id: "uz0.default_currency",
            name: "Default Currency",
            type: "combo",
            options: ["USD", "EUR", "CNY", "RUB", "GBP"],
            defaultValue: "USD",
            tooltip: "Default currency for cost estimation displays.",
            onChange: (value) => this._saveSettings({ default_currency: value })
        });

        app.ui.settings.addSetting({
            id: "uz0.enable_cost_tracking",
            name: "Enable Cost Tracking",
            type: "boolean",
            defaultValue: true,
            tooltip: "Show cost estimates for API calls in node outputs.",
            onChange: (value) => this._saveSettings({ enable_cost_tracking: value })
        });

        app.ui.settings.addSetting({
            id: "uz0.max_retry_attempts",
            name: "Max Retry Attempts",
            type: "number",
            defaultValue: 3,
            min: 0,
            max: 10,
            step: 1,
            tooltip: "Maximum number of retry attempts for failed API calls.",
            onChange: (value) => this._saveSettings({ max_retry_attempts: parseInt(value) })
        });

        // Load existing settings
        await this._loadSettings();

        // Add custom section
        this.addCustomSection();
    },

    async _loadSettings() {
        try {
            const response = await api.fetchApi("/uz0/settings");
            if (response.ok) {
                const settings = await response.json();
                this._applySettings(settings);
                return settings;
            }
        } catch (e) {
            console.error("[uz0] Settings load failed:", e);
        }
        return null;
    },

    async _saveSettings(updates) {
        try {
            // Get current settings first
            const currentSettings = await this._loadSettings() || {};
            const newSettings = { ...currentSettings, ...updates };

            const response = await api.fetchApi("/uz0/settings", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(newSettings)
            });

            if (response.ok) {
                console.log("[uz0] Settings saved successfully");
            }
        } catch (e) {
            console.error("[uz0] Settings save failed:", e);
        }
    },

    _applySettings(settings) {
        // Apply settings to the UI
        for (const [key, value] of Object.entries(settings)) {
            // Normalize keys to the UI setting id by prepending "uz0." when missing
            const settingId = key.startsWith("uz0.") ? key : `uz0.${key}`;
            try {
                app.ui.settings.setSettingValue(settingId, value);
            } catch (e) {
                console.warn(`[uz0] Failed to apply setting ${key} (${settingId}):`, e);
            }
        }
    },

    _getProviderDisplayName(provider) {
        const names = {
            "openai": "OpenAI",
            "gemini": "Google Gemini",
            "zhipuai": "ZhipuAI",
        };
        return names[provider] || provider;
    },

    _getEnvVarName(provider) {
        const envVars = {
            "openai": "OPENAI_API_KEY",
            "gemini": "GEMINI_API_KEY",
            "zhipuai": "ZHIPUAI_API_KEY",
        };
        return envVars[provider] || `${provider.toUpperCase()}_API_KEY`;
    },

    _getDefaultAPIBase(provider) {
        const bases = {
            "openai": "https://api.openai.com/v1",
            "gemini": "https://generativelanguage.googleapis.com/v1beta",
            "zhipuai": "https://open.bigmodel.cn/api/paas/v4",
        };
        return bases[provider] || "";
    },

    // Add a custom settings panel section
    async addCustomSection() {
        const settingsPanel = document.querySelector('.comfyui-settings-tabs');
        if (!settingsPanel) return;

        // Create uz0 settings section
        const uz0Section = document.createElement('div');
        uz0Section.className = 'uz0-settings-section';
        uz0Section.innerHTML = `
            <h3>🟣 uz0/comfy Settings</h3>
            <div class="uz0-settings-content">
                <div class="uz0-status-panel">
                    <h4>API Status</h4>
                    <div id="uz0-provider-status" class="provider-status">
                        <!-- Provider status will be populated here -->
                    </div>
                </div>
                <div class="uz0-actions">
                    <button id="uz0-test-connections" class="comfyui-button">
                        Test API Connections
                    </button>
                    <button id="uz0-export-settings" class="comfyui-button">
                        Export Settings
                    </button>
                    <button id="uz0-import-settings" class="comfyui-button">
                        Import Settings
                    </button>
                </div>
            </div>
        `;

        settingsPanel.appendChild(uz0Section);

        // Add event listeners
        document.getElementById('uz0-test-connections')?.addEventListener('click', () => {
            this._testConnections();
        });

        document.getElementById('uz0-export-settings')?.addEventListener('click', () => {
            this._exportSettings();
        });

        document.getElementById('uz0-import-settings')?.addEventListener('click', () => {
            this._importSettings();
        });

        // Update provider status
        this._updateProviderStatus();
    },

    async _updateProviderStatus() {
        try {
            const response = await api.fetchApi("/uz0/providers");
            if (response.ok) {
                const providers = await response.json();
                const statusDiv = document.getElementById('uz0-provider-status');

                if (statusDiv) {
                    statusDiv.innerHTML = Object.entries(providers)
                        .map(([provider, hasKey]) => {
                            const displayName = this._getProviderDisplayName(provider);
                            const status = hasKey ? '✅' : '❌';
                            const statusClass = hasKey ? 'connected' : 'disconnected';
                            return `
                                <div class="provider-item ${statusClass}">
                                    <span class="status-icon">${status}</span>
                                    <span class="provider-name">${displayName}</span>
                                    <span class="provider-status-text">${hasKey ? 'Connected' : 'No API Key'}</span>
                                </div>
                            `;
                        })
                        .join('');
                }
            }
        } catch (e) {
            console.error("[uz0] Failed to update provider status:", e);
        }
    },

    async _testConnections() {
        const statusDiv = document.getElementById('uz0-provider-status');
        if (statusDiv) {
            statusDiv.innerHTML += '<div class="testing">Testing connections...</div>';
        }

        try {
            const response = await api.fetchApi("/uz0/test-connections", { method: "POST" });
            const results = await response.json();

            // Update status with test results
            this._updateProviderStatus();

            // Show results
            const message = Object.entries(results)
                .map(([provider, result]) => {
                    const displayName = this._getProviderDisplayName(provider);
                    const status = result.success ? '✅' : '❌';
                    return `${status} ${displayName}: ${result.message}`;
                })
                .join('\n');

            alert(`Connection Test Results:\n\n${message}`);
        } catch (e) {
            console.error("[uz0] Connection test failed:", e);
            alert("Failed to test connections. Check console for details.");
        }
    },

    async _exportSettings() {
        try {
            const settings = await this._loadSettings();
            const dataStr = JSON.stringify(settings, null, 2);
            const dataBlob = new Blob([dataStr], { type: "application/json" });

            const link = document.createElement('a');
            const blobUrl = URL.createObjectURL(dataBlob);
            link.href = blobUrl;
            link.download = "uz0-comfy-settings.json";

            // Append to DOM for better compatibility
            document.body.appendChild(link);
            link.click();

            // Clean up: revoke blob URL and remove link element
            setTimeout(() => {
                URL.revokeObjectURL(blobUrl);
                document.body.removeChild(link);
            }, 100);
        } catch (e) {
            console.error("[uz0] Export failed:", e);
            alert("Failed to export settings.");
        }
    },

    async _importSettings() {
        const input = document.createElement('input');
        input.type = "file";
        input.accept = ".json";

        input.onchange = async (e) => {
            const file = e.target.files[0];
            if (!file) return;

            try {
                const text = await file.text();
                const settings = JSON.parse(text);
                await this._saveSettings(settings);
                this._applySettings(settings);
                alert("Settings imported successfully!");
            } catch (e) {
                console.error("[uz0] Import failed:", e);
                alert("Failed to import settings. Please check the file format.");
            }
        };

        input.click();
    }
});

// Add custom CSS for settings
const style = document.createElement('style');
style.textContent = `
    .uz0-settings-section {
        margin: 20px 0;
        padding: 15px;
        border: 1px solid #9B59B6;
        border-radius: 8px;
        background: rgba(155, 89, 182, 0.1);
    }

    .uz0-settings-section h3 {
        margin-top: 0;
        color: #9B59B6;
    }

    .provider-status {
        margin: 10px 0;
    }

    .provider-item {
        display: flex;
        align-items: center;
        padding: 5px 0;
        gap: 8px;
    }

    .provider-item.connected {
        color: #27ae60;
    }

    .provider-item.disconnected {
        color: #e74c3c;
    }

    .provider-name {
        font-weight: bold;
        min-width: 120px;
    }

    .uz0-actions {
        margin-top: 15px;
        display: flex;
        gap: 10px;
    }

    .testing {
        margin-top: 10px;
        color: #f39c12;
        font-style: italic;
    }
`;

if (document.head) {
    document.head.appendChild(style);
}